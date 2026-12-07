"""Prepare one complete local track in WAV parts supported by the D3 receiver."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import uuid
import wave

from vacuula_server.constants import DATA_DIR
from vacuula_server.gen3.speaker import OUTPUT_RATE

PART_SECONDS = 25


def prepare(source: Path, target: Path) -> dict:
    target.mkdir(parents=True, exist_ok=True)
    ffmpeg = shutil.which("ffmpeg")
    if ffmpeg is None:
        raise RuntimeError("FFmpeg non è disponibile.")
    with tempfile.TemporaryDirectory(prefix="prepara-rave-", dir=target) as temp:
        decoded = Path(temp) / "complete.wav"
        subprocess.run(
            [ffmpeg, "-nostdin", "-v", "error", "-i", str(source.resolve()), "-map", "0:a:0",
             "-c:a", "pcm_s16le", "-ac", "1", "-ar", str(OUTPUT_RATE), str(decoded)],
            check=True, timeout=150,
        )
        folder = uuid.uuid4().hex
        parts = Path(temp) / folder
        parts.mkdir()
        names = []
        with wave.open(str(decoded), "rb") as track:
            frame_count = track.getnframes()
            if frame_count == 0:
                raise ValueError("Il brano è vuoto.")
            for offset in range(0, frame_count, PART_SECONDS * OUTPUT_RATE):
                name = f"parte-{len(names) + 1:02d}.wav"
                frames = track.readframes(min(PART_SECONDS * OUTPUT_RATE, frame_count - offset))
                with wave.open(str(parts / name), "wb") as part:
                    part.setparams((1, 2, OUTPUT_RATE, 0, "NONE", "not compressed"))
                    part.writeframes(frames)
                names.append(name)
        manifest = {
            "title": source.stem,
            "duration": round(frame_count / OUTPUT_RATE, 3),
            "folder": folder,
            "parts": names,
        }
        parts.rename(target / folder)
        index = Path(temp) / "track.json"
        index.write_text(json.dumps(manifest, ensure_ascii=False), encoding="utf-8")
        index.replace(target / "track.json")
        return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    args = parser.parse_args()
    result = prepare(args.source, DATA_DIR / "rave")
    print(f"{result['title']}: {result['duration']:.3f}s in {len(result['parts'])} parti.")
