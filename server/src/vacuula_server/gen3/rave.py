"""Play a complete local track, optionally with a spoken intro and cleaning."""
from __future__ import annotations

from dataclasses import dataclass, field
from concurrent.futures import ThreadPoolExecutor
import json
import logging
import math
from pathlib import Path
import re
import threading
import time
from typing import Callable

from vacuula_server.robot_commands import execute_robot_command
from .manual_drive import CLEANING_MODE_COMMANDS, ControlError, manual_drive, open_robot_drive
from .speaker import OriginalSpeaker, SpeakerError
from .speech import speech_voice, synthesize

INTRO = "porca troia mo analizzo e poi si balla forza 67 RAK RAK"
logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Track:
    title: str
    duration: float
    parts: tuple[Path, ...]


@dataclass
class RaveJob:
    track: Track
    volume: int
    move: bool
    cleaning_mode: int
    active: bool = True
    message: str = "Preparazione…"
    part: int = 0
    cleaning_requested: bool = False
    cancel: threading.Event = field(default_factory=threading.Event)

    def view(self) -> dict:
        return {"active": self.active, "message": self.message, "part": self.part,
                "total": len(self.track.parts), "move": self.move}


class Cancelled(Exception):
    pass


class Rave:
    def __init__(self, path: Path, speaker: OriginalSpeaker):
        self.path = path
        self.speaker = speaker
        self.jobs: dict[str, RaveJob] = {}
        self.lock = threading.RLock()

    def _track(self) -> Track | None:
        try:
            data = json.loads((self.path / "track.json").read_text(encoding="utf-8"))
            folder, title, duration, names = data["folder"], data["title"], data["duration"], data["parts"]
            if not isinstance(folder, str) or not re.fullmatch(r"[a-f0-9]{32}", folder):
                return None
            if not isinstance(title, str) or not title or type(duration) not in (int, float) or not math.isfinite(duration) or duration <= 0:
                return None
            if not isinstance(names, list) or not names:
                return None
            if names != [f"parte-{index:02d}.wav" for index in range(1, len(names) + 1)]:
                return None
            parts = tuple(self.path / folder / name for name in names)
            if all(part.is_file() for part in parts):
                return Track(title, duration, parts)
        except (OSError, ValueError, KeyError, TypeError):
            pass
        return None

    def snapshot(self, serial: str) -> dict:
        track = self._track()
        with self.lock:
            job = self.jobs.get(serial)
            return {"available": track is not None, "title": track.title if track else None,
                    "duration": track.duration if track else None, "job": job.view() if job else None}

    def moving(self, serial: str) -> bool:
        with self.lock:
            job = self.jobs.get(serial)
            return bool(job and job.active and job.move)

    def start(self, serial: str, volume: object, move: object, *, cleaning_mode: object = 2) -> dict:
        if type(volume) is not int or not 0 <= volume <= 100 or type(move) is not bool:
            raise SpeakerError("Volume o modalità non validi.", 400)
        if type(cleaning_mode) is not int or cleaning_mode not in CLEANING_MODE_COMMANDS:
            raise SpeakerError("Scegli Eco o Turbo per la pulizia.", 400)
        track = self._track()
        if track is None:
            raise SpeakerError("Prepara il brano rave sul PC.")
        if move and not speech_voice():
            raise SpeakerError("Serve una voce desktop italiana sul PC.")
        with self.lock:
            current = self.jobs.get(serial)
            if current and current.active:
                raise SpeakerError("La riproduzione è già in corso.")
            job = RaveJob(track, volume, move, cleaning_mode)
            self.speaker.claim(serial, job)
            self.jobs[serial] = job
            threading.Thread(target=self._run, args=(serial, job), daemon=True, name="d3-rave").start()
            return job.view()

    def stop(self, serial: str) -> dict | None:
        with self.lock:
            job = self.jobs.get(serial)
            if job and job.active:
                job.cancel.set()
                job.message = "Arresto in corso…"
            return job.view() if job else None

    @staticmethod
    def _check_cancel(job: RaveJob) -> None:
        if job.cancel.is_set():
            raise Cancelled()

    @staticmethod
    def _robot(serial: str, cmd: str, **params) -> dict:
        payload = {"cmd": cmd}
        if params:
            payload["params"] = params
        reply, status = execute_robot_command(serial, payload, timeout=5)
        if isinstance(reply, (str, bytes)):
            reply = json.loads(reply)
        if status != 200 or not isinstance(reply, dict) or reply.get("result") != "ok":
            raise ControlError("Il D3 non ha confermato il comando di movimento.", 502)
        return reply

    def _play(self, serial: str, job: RaveJob, audio: bytes, on_playback: Callable[[float], None] | None = None) -> None:
        self._check_cancel(job)
        playing = self.speaker.play(serial, audio, job.volume, owner=job)
        while True:
            self._check_cancel(job)
            current = self.speaker.current_job(serial)
            if not current or current["id"] != playing["id"]:
                raise SpeakerError("La riproduzione del D3 si è interrotta.")
            if current["state"] == "finished":
                return
            if current["state"] != "playing":
                raise SpeakerError(current["message"])
            if current["phase"] == "playback" and on_playback:
                on_playback(current["duration"])
            job.cancel.wait(0.18)

    def _intro(self, serial: str, job: RaveJob) -> None:
        voice = synthesize(INTRO)
        self._check_cancel(job)
        session = open_robot_drive(serial, cleaning_mode=job.cleaning_mode)["session"]
        sequence = 0
        until = None

        def turn(duration: float) -> None:
            nonlocal sequence, until
            now = time.monotonic()
            if until is None:
                until = now + duration + 0.2
            if now < until:
                sequence += 1
                manual_drive.command(serial, session, "pivot-left", sequence)
            else:
                manual_drive.stop_owned(serial, session)

        try:
            with self.lock:
                self._check_cancel(job)
                job.message = "Intro vocale e rotazione…"
            self._play(serial, job, voice, turn)
            if sequence == 0:
                raise ControlError("La rotazione non è iniziata durante l'intro.", 502)
        finally:
            manual_drive.stop_owned(serial, session)
        self._wait_for_idle(serial, job)

    def _wait_for_idle(self, serial: str, job: RaveJob) -> None:
        until = time.monotonic() + 8
        stop_sent = False
        while time.monotonic() < until:
            self._check_cancel(job)
            state = self._robot(serial, "getRobotState")
            if state.get("state") == 1 and not state.get("error"):
                return
            if state.get("action") != 3 or state.get("error"):
                break
            if not stop_sent and (state.get("availableCommands") or {}).get("stop"):
                self._robot(serial, "stopCleaning")
                stop_sent = True
            job.cancel.wait(0.25)
        raise ControlError("Il D3 non è tornato inattivo dopo la rotazione.", 502)

    def _run(self, serial: str, job: RaveJob) -> None:
        def start_cleaning(_duration: float) -> None:
            if not job.cleaning_requested:
                self._check_cancel(job)
                job.cleaning_requested = True
                self._robot(serial, "startCleaning", category=2, mode=job.cleaning_mode, navigationMode=1)

        message = "Brano riprodotto per intero."
        try:
            if job.move:
                self._intro(serial, job)
            for index, file in enumerate(job.track.parts, 1):
                with self.lock:
                    self._check_cancel(job)
                    job.part = index
                    job.message = f"Brano in corso · {index}/{len(job.track.parts)}"
                self._play(serial, job, file.read_bytes(), start_cleaning if job.move and index == 1 else None)
            if job.move and not job.cleaning_requested:
                raise ControlError("Il brano è finito, ma il D3 non ha avviato la pulizia.", 502)
        except Cancelled:
            message = "Rave fermato." if job.move else "Brano fermato."
        except (ControlError, SpeakerError) as error:
            message = str(error)
        except Exception:
            logger.exception("D3 rave failed for %s", serial)
            message = "Riproduzione interrotta sul PC."
        finally:
            try:
                # The audio stop and the cleaning stop use separate connections.
                if job.cleaning_requested:
                    with ThreadPoolExecutor(max_workers=1) as pool:
                        motion = pool.submit(self._finish_cleaning, serial)
                        message += self._stop_audio(serial, job) + motion.result()
                else:
                    message += self._stop_audio(serial, job)
            finally:
                with self.lock:
                    self.speaker.release(serial, job)
                    job.message = message
                    job.active = False

    @classmethod
    def _finish_cleaning(cls, serial: str) -> str:
        try:
            cls._robot(serial, "stopCleaning")
            return ""
        except (ControlError, ValueError):
            try:
                if cls._robot(serial, "getRobotState").get("state") == 1:
                    return ""
            except (ControlError, ValueError):
                pass
        return " Il D3 non ha confermato l'arresto della pulizia."

    def _stop_audio(self, serial: str, job: RaveJob) -> str:
        current = self.speaker.current_job(serial)
        if current and current["state"] == "playing":
            try:
                self.speaker.stop(serial, owner=job)
            except SpeakerError as error:
                return f" {error}"
        return ""
