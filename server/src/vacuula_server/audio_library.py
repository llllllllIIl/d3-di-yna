"""Local WAV library with bounded, complete MP3 decoding through FFmpeg."""
from __future__ import annotations

import hashlib
import io
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import uuid
import wave

MAX_AUDIO_BYTES = 6 * 1024 * 1024
MAX_AUDIO_SECONDS = 30
MP3_OUTPUT_RATE = 44100
MP3_CONVERSION_TIMEOUT = 20


def _decode_mp3(content: bytes) -> bytes:
    executable = shutil.which("ffmpeg")
    if executable is None:
        raise ValueError(
            "Per caricare MP3 serve FFmpeg sul server. Installalo, aggiungilo al PATH e riavvia Vacuula."
        )
    try:
        result = subprocess.run(
            [
                executable, "-hide_banner", "-loglevel", "error", "-nostdin", "-xerror",
                "-f", "mp3", "-i", "pipe:0", "-map", "0:a:0", "-vn", "-sn", "-dn",
                # Decode one extra second solely to detect and reject long audio.
                # Every accepted file is decoded to its end, never trimmed to 30s.
                "-t", str(MAX_AUDIO_SECONDS + 1), "-ac", "1", "-ar", str(MP3_OUTPUT_RATE),
                "-c:a", "pcm_s16le", "-f", "s16le", "pipe:1",
            ],
            input=content,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            shell=False,
            timeout=MP3_CONVERSION_TIMEOUT,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0) if sys.platform == "win32" else 0,
        )
    except FileNotFoundError:
        raise ValueError("FFmpeg non è disponibile. Controlla il PATH del server e riavvia Vacuula.") from None
    except subprocess.TimeoutExpired:
        raise ValueError("La conversione MP3 ha superato il tempo disponibile. Prova un altro file.") from None
    except OSError:
        raise ValueError("Impossibile avviare FFmpeg sul server. Controlla l'installazione e i permessi.") from None
    if result.returncode != 0 or not result.stdout or len(result.stdout) % 2:
        raise ValueError("Il file non è un MP3 valido oppure è danneggiato.")
    if len(result.stdout) // 2 > MAX_AUDIO_SECONDS * MP3_OUTPUT_RATE:
        raise ValueError("L'audio deve durare da 0 a 30 secondi. Il file non è stato tagliato né salvato.")

    # A WAV muxed to a nonseekable stdout can have an indefinite RIFF length.
    # Assemble a normal, seekable WAV after the bounded raw PCM decode instead.
    output = io.BytesIO()
    with wave.open(output, "wb") as audio:
        audio.setnchannels(1)
        audio.setsampwidth(2)
        audio.setframerate(MP3_OUTPUT_RATE)
        audio.writeframes(result.stdout)
    return output.getvalue()


class AudioLibrary:
    def __init__(self, root: Path):
        self.root = root

    def directory(self, serial: str) -> Path:
        return self.root / hashlib.sha256(serial.encode()).hexdigest()

    def add(self, serial: str, name: str, content: bytes) -> dict:
        if not content or len(content) > MAX_AUDIO_BYTES:
            raise ValueError("Carica un WAV o MP3 di massimo 6 MB e 30 secondi.")
        if not content.startswith(b"RIFF") and (
            name.lower().endswith(".mp3") or content.startswith(b"ID3")
            or (len(content) > 1 and content[0] == 0xFF and content[1] & 0xE0 == 0xE0)
        ):
            content = _decode_mp3(content)
        try:
            with wave.open(io.BytesIO(content), "rb") as audio:
                frames, rate = audio.getnframes(), audio.getframerate()
                channels, width = audio.getnchannels(), audio.getsampwidth()
                if audio.getcomptype() != "NONE" or channels not in (1, 2) or width != 2 or not 8000 <= rate <= 48000:
                    raise ValueError("Usa un WAV PCM a 16 bit, mono o stereo, da 8 a 48 kHz.")
                duration = frames / rate
                if frames <= 0 or duration > MAX_AUDIO_SECONDS:
                    raise ValueError("L'audio deve durare da 0 a 30 secondi.")
                if len(audio.readframes(frames)) != frames * channels * width:
                    raise ValueError("Il file WAV è incompleto.")
        except (wave.Error, EOFError):
            raise ValueError("Il file non è un WAV PCM valido.")
        directory = self.directory(serial)
        directory.mkdir(parents=True, exist_ok=True)
        if len(list(directory.glob("*.json"))) >= 50:
            raise ValueError("La libreria contiene già 50 audio. Rimuovine uno prima di continuare.")
        item_id = uuid.uuid4().hex
        name = name.replace("\\", "/").rsplit("/", 1)[-1]
        name = "".join(c for c in name if c.isprintable()).strip()[:120] or "Audio.wav"
        item = {"id": item_id, "name": name, "duration": round(duration, 2), "rate": rate, "channels": channels}
        (directory / f"{item_id}.wav").write_bytes(content)
        metadata = directory / f"{item_id}.json"
        temp = metadata.with_suffix(".tmp")
        temp.write_text(json.dumps(item, ensure_ascii=False), encoding="utf-8")
        temp.replace(metadata)
        return item

    def list(self, serial: str) -> list[dict]:
        items = []
        for path in self.directory(serial).glob("*.json"):
            try:
                item = json.loads(path.read_text(encoding="utf-8"))
                if self.file(serial, item["id"]).is_file():
                    items.append(item)
            except (OSError, ValueError, KeyError):
                continue
        return sorted(items, key=lambda item: item["name"].casefold())

    def file(self, serial: str, item_id: str) -> Path:
        if not re.fullmatch(r"[0-9a-f]{32}", item_id):
            raise ValueError("Identificatore audio non valido.")
        return self.directory(serial) / f"{item_id}.wav"

    def delete(self, serial: str, item_id: str) -> None:
        path = self.file(serial, item_id)
        path.unlink(missing_ok=True)
        path.with_suffix(".json").unlink(missing_ok=True)
