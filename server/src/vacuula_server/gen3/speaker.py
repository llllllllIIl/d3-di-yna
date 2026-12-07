"""Original-speaker playback through the D3's key-restricted audio service."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import hashlib
import io
import ipaddress
import json
import logging
import os
from pathlib import Path
import re
import shutil
import subprocess
import threading
from typing import Callable
import uuid
import wave

import numpy as np

OUTPUT_RATE = 44100
MAX_SECONDS = 30
MAX_INPUT_BYTES = 6 * 1024 * 1024
logger = logging.getLogger(__name__)


class SpeakerError(Exception):
    def __init__(self, message: str, status: int = 409):
        super().__init__(message)
        self.status = status


def normalize_wav(content: bytes) -> tuple[bytes, float]:
    """Keep the complete recording, converting PCM16 WAV to mono 44100 Hz."""
    if not isinstance(content, (bytes, bytearray)) or not 0 < len(content) <= MAX_INPUT_BYTES:
        raise SpeakerError("L'audio deve essere un WAV di massimo 6 MB.", 400)
    try:
        with wave.open(io.BytesIO(content), "rb") as source:
            rate, frames = source.getframerate(), source.getnframes()
            channels, width = source.getnchannels(), source.getsampwidth()
            if source.getcomptype() != "NONE" or width != 2 or channels not in (1, 2) or not 8000 <= rate <= 48000:
                raise SpeakerError("Usa un WAV PCM a 16 bit, mono o stereo, da 8 a 48 kHz.", 400)
            duration = frames / rate
            if frames < 1 or duration > MAX_SECONDS:
                raise SpeakerError("L'audio deve durare al massimo 30 secondi; non viene tagliato.", 400)
            pcm = source.readframes(frames)
            if len(pcm) != frames * channels * width:
                raise SpeakerError("Il file WAV è incompleto.", 400)
    except (wave.Error, EOFError) as error:
        raise SpeakerError("Il file non è un WAV PCM valido.", 400) from error

    samples = np.frombuffer(pcm, dtype="<i2").reshape(-1, channels).mean(axis=1)
    if rate != OUTPUT_RATE:
        output_frames = round(frames * OUTPUT_RATE / rate)
        samples = np.interp(np.arange(output_frames) * (rate / OUTPUT_RATE),
                            np.arange(frames), samples)
    result = io.BytesIO()
    with wave.open(result, "wb") as target:
        target.setparams((1, 2, OUTPUT_RATE, 0, "NONE", "not compressed"))
        target.writeframes(np.clip(np.rint(samples), -32768, 32767).astype("<i2").tobytes())
    return result.getvalue(), duration


def _local_ipv4(value: object) -> str:
    try:
        address = ipaddress.IPv4Address(value)
    except (ipaddress.AddressValueError, TypeError) as error:
        raise SpeakerError("L'indirizzo audio del robot non è valido.") from error
    if not address.is_private or address.is_loopback or address.is_unspecified or address.is_multicast or address.is_link_local or address.is_reserved:
        raise SpeakerError("L'audio richiede l'indirizzo IPv4 della rete di casa.")
    return str(address)


@dataclass
class _Job:
    id: str
    state: str
    duration: float
    volume: int
    started_at: str
    message: str
    phase: str = "sending"
    stop_inflight: bool = False
    stop_requested: bool = False
    worker_done: bool = False
    pending: tuple[str, str] | None = None

    def view(self) -> dict:
        phase = "stopping" if self.stop_inflight or self.stop_requested else self.phase
        return {"id": self.id, "state": self.state, "duration": round(self.duration, 3),
                "volume": self.volume, "started_at": self.started_at, "message": self.message,
                "phase": phase if self.state == "playing" else None}


class OriginalSpeaker:
    def __init__(self, root: Path, runner: Callable | None = None):
        self.root = Path(root)
        self.runner = runner
        self.jobs: dict[str, _Job] = {}
        self.stopping: set[str] = set()
        self.owners: dict[str, object] = {}
        self.lock = threading.RLock()

    def directory(self, serial: str) -> Path:
        return self.root / hashlib.sha256(serial.encode()).hexdigest()

    def _configuration(self, serial: str) -> tuple[Path, dict]:
        directory = self.directory(serial)
        try:
            config = json.loads((directory / "config.json").read_text(encoding="utf-8"))
            if not isinstance(config, dict) or config.get("serial") != serial or config.get("installed") is not True or config.get("verified") is not True:
                raise ValueError()
            if type(config.get("port")) is not int or config["port"] != 2222:
                raise ValueError()
            config["host"] = _local_ipv4(config.get("host"))
            config["source_ip"] = _local_ipv4(config.get("source_ip"))
            if not all((directory / name).is_file() for name in ("client_key", "known_hosts")):
                raise ValueError()
        except (OSError, ValueError, TypeError) as error:
            raise SpeakerError("L'audio sull'altoparlante originale non è ancora configurato.") from error
        return directory, config

    def snapshot(self, serial: str) -> dict:
        try:
            self._configuration(serial)
            available, reason = True, "Riproduzione sull'altoparlante originale del D3 tramite Wi-Fi. Il PC deve restare acceso."
        except SpeakerError as error:
            available, reason = False, str(error)
        return {"available": available, "reason": reason, "job": self.current_job(serial)}

    def current_job(self, serial: str) -> dict | None:
        with self.lock:
            job = self.jobs.get(serial)
            return job.view() if job else None

    def _check_available(self, serial: str, owner: object | None) -> None:
        if serial in self.owners and self.owners[serial] is not owner:
            raise SpeakerError("È in corso la riproduzione del brano. Usa il comando di arresto nella barra.")
        current = self.jobs.get(serial)
        if serial in self.stopping or (current and current.state == "playing"):
            raise SpeakerError("Il D3 sta già riproducendo un audio. Attendi oppure premi Ferma audio.")

    def claim(self, serial: str, owner: object) -> None:
        self._configuration(serial)
        with self.lock:
            self._check_available(serial, owner)
            self.owners[serial] = owner

    def release(self, serial: str, owner: object) -> None:
        with self.lock:
            if self.owners.get(serial) is owner:
                del self.owners[serial]

    def _ssh_args(self, directory: Path, config: dict, command: str) -> list[str]:
        if not re.fullmatch(r"status|stop(?: [0-9a-f]{32})?|play (?:0|[1-9][0-9]?|100)(?: [0-9]{1,7} [0-9a-f]{32})?", command):
            raise SpeakerError("Comando audio non valido.", 400)
        null = "NUL" if os.name == "nt" else "/dev/null"
        args = [shutil.which("ssh") or "ssh", "-F", null, "-T", "-b", config["source_ip"],
                "-p", str(config["port"]), "-i", str((directory / "client_key").resolve())]
        options = [f'UserKnownHostsFile="{(directory / "known_hosts").resolve().as_posix()}"',
                   f"GlobalKnownHostsFile={null}", "StrictHostKeyChecking=yes", "IdentitiesOnly=yes",
                   "BatchMode=yes", "ConnectTimeout=3", "HostKeyAlgorithms=ssh-rsa",
                   "PubkeyAcceptedAlgorithms=ssh-rsa", "KexAlgorithms=+diffie-hellman-group14-sha1",
                   "MACs=+hmac-sha1", "ForwardAgent=no", "ClearAllForwardings=yes"]
        for option in options:
            args.extend(("-o", option))
        return [*args, f'root@{config["host"]}', command]

    def _run(self, directory: Path, config: dict, command: str, content=b"", timeout=45):
        run = self.runner or subprocess.run
        return run(self._ssh_args(directory, config, command), input=content,
                   stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout,
                   creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))

    def _send_audio(self, directory: Path, config: dict, command: str,
                    content: bytes, on_received: Callable[[], None]) -> subprocess.CompletedProcess:
        if self.runner is not None:
            return self._run(directory, config, command, content)
        args = self._ssh_args(directory, config, command)
        timeout = 45
        received_marker = f"d3-audio-v1 bytes={len(content)}".encode("ascii")
        with subprocess.Popen(args, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)) as process:
            assert process.stdin is not None and process.stdout is not None
            data_in, data_out = process.stdin, process.stdout
            expired = threading.Event()

            def send() -> None:
                try:
                    with data_in:
                        data_in.write(content)
                except OSError:
                    # Check the receiver's byte count and status in the main thread.
                    pass

            def expire() -> None:
                if process.poll() is None:
                    expired.set()
                    process.kill()

            writer = threading.Thread(target=send, daemon=True, name="d3-audio-upload")
            deadline = threading.Timer(timeout, expire)
            deadline.daemon = True
            writer.start()
            deadline.start()
            output = bytearray()
            try:
                for line in iter(lambda: data_out.readline(4096), b""):
                    if line.strip() == received_marker:
                        on_received()
                    if len(output) < 32768:
                        output.extend(line)
                status = process.wait()
            finally:
                deadline.cancel()
                writer.join(1)
            if expired.is_set():
                raise subprocess.TimeoutExpired(args, timeout)
            return subprocess.CompletedProcess(args, status, bytes(output), None)

    def play(self, serial: str, content: bytes, volume: int = 90, *, owner: object | None = None) -> dict:
        if type(volume) is not int or not 0 <= volume <= 100:
            raise SpeakerError("Il volume deve essere un numero da 0 a 100.", 400)
        directory, config = self._configuration(serial)
        normalized, duration = normalize_wav(content)
        with self.lock:
            self._check_available(serial, owner)
            job = _Job(uuid.uuid4().hex, "playing", duration, volume,
                       datetime.now(timezone.utc).isoformat(), "Il file è in viaggio verso il D3.")
            self.jobs[serial] = job
            result = job.view()
            threading.Thread(target=self._play_worker, args=(serial, job, directory, config, normalized),
                             daemon=True, name="d3-speaker").start()
            return result

    def _play_worker(self, serial: str, job: _Job, directory: Path, config: dict, content: bytes) -> None:
        def received() -> None:
            with self.lock:
                if self.jobs.get(serial) is job and not job.stop_inflight and not job.stop_requested:
                    job.phase = "playback"
                    job.message = "Riproduzione sull'altoparlante del D3…"

        try:
            command = f"play {job.volume}"
            if config.get("transport") == "ssh-audio-v2":
                command += f" {len(content)} {job.id}"
            response = self._send_audio(directory, config, command, content, received)
            size = re.search(rb"d3-audio-v1 bytes=(\d+)", response.stdout)
            if response.returncode == 0 and b"d3-audio-v1 wave_exit=0" in response.stdout and size and int(size[1]) == len(content):
                outcome = ("finished", "Audio riprodotto per intero sul D3.")
            elif response.returncode == 75:
                outcome = ("error", "L'altoparlante del D3 è già impegnato. Attendi e riprova.")
            elif size and int(size[1]) != len(content):
                outcome = ("error", "Il trasferimento dell'audio al D3 è incompleto.")
            else:
                outcome = ("error", "Il D3 non ha completato la riproduzione. Verifica che sia acceso e sulla rete di casa.")
                logger.info("D3 audio receiver returned %s for %s", response.returncode, serial)
        except (OSError, subprocess.SubprocessError):
            outcome = ("error", "Connessione audio interrotta. Verifica che il D3 sia acceso e sulla rete di casa.")
        with self.lock:
            job.worker_done = True
            if self.jobs.get(serial) is job and job.state == "playing":
                if job.stop_inflight:
                    job.pending = outcome
                elif job.stop_requested:
                    job.state, job.message = "stopped", "Audio fermato."
                else:
                    job.state, job.message = outcome

    def stop(self, serial: str, *, owner: object | None = None) -> dict | None:
        directory, config = self._configuration(serial)
        with self.lock:
            if serial in self.owners and self.owners[serial] is not owner:
                raise SpeakerError("Usa il comando di arresto nella barra per fermare il brano.")
            job = self.jobs.get(serial)
            if serial in self.stopping or (job and job.state == "playing" and job.stop_requested):
                return job.view() if job else None
            self.stopping.add(serial)
            if job and job.state == "playing":
                job.stop_inflight = True
                job.message = "Arresto dell'audio in corso…"
        success = False
        try:
            command = "stop"
            if config.get("transport") == "ssh-audio-v2" and job and job.state == "playing":
                command += f" {job.id}"
            response = self._run(directory, config, command, timeout=8)
            success = response.returncode == 0 and b"d3-audio-v1 stopped" in response.stdout
        except (OSError, subprocess.SubprocessError):
            pass
        with self.lock:
            self.stopping.discard(serial)
            if job and self.jobs.get(serial) is job and job.state == "playing":
                job.stop_inflight = False
                if success:
                    job.stop_requested = True
                    if job.worker_done:
                        job.state, job.message = "stopped", "Audio fermato."
                elif job.pending is not None:
                    job.state, job.message = job.pending
                else:
                    job.message = "Arresto non riuscito: il D3 non risponde al comando audio."
            result = job.view() if job else None
        if not success:
            raise SpeakerError("Impossibile fermare l'audio: verifica il collegamento al D3.", 502)
        return result
