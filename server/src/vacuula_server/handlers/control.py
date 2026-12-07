from __future__ import annotations

import json
from urllib.parse import unquote, urlsplit

from vacuula_server.audio_library import AudioLibrary, MAX_AUDIO_BYTES
from vacuula_server.constants import DATA_DIR
from vacuula_server.generation import get_robot_by_serial
from vacuula_server.gen3.manual_drive import ControlError, manual_drive, open_robot_drive
from vacuula_server.gen3.rave import Rave
from vacuula_server.gen3.speaker import OriginalSpeaker, SpeakerError
from vacuula_server.gen3.speech import speech_voice, synthesize

audio_library = AudioLibrary(DATA_DIR / "audio")
speaker = OriginalSpeaker(DATA_DIR / "robot_audio")
rave = Rave(DATA_DIR / "rave", speaker)


def same_origin(req) -> bool:
    origin = req.headers.get("Origin")
    try:
        allowed = not origin or urlsplit(origin).netloc == req.headers.get("Host")
    except ValueError:
        allowed = False
    if not allowed:
        req.send_error_response(403, "Apri il telecomando dallo stesso indirizzo del server.")
        return False
    return True


def read_control(req) -> dict | None:
    if not same_origin(req):
        return None
    try:
        size = int(req.headers.get("Content-Length", "0"))
        if not 0 < size <= 1024:
            raise ValueError()
        body = json.loads(req.rfile.read(size))
        if not isinstance(body, dict):
            raise ValueError()
        return body
    except (ValueError, UnicodeError):
        req.send_bad_request("Richiesta di controllo non valida.")
        return None


def post_drive_session(req, serial: str) -> None:
    body = read_control(req)
    if body is None:
        return
    if rave.moving(serial):
        req.send_error_response(409, "Ferma il rave prima di aprire la guida.")
        return
    try:
        req.send_ok(open_robot_drive(serial, cleaning_mode=body.get("cleaning_mode")))
    except ControlError as error:
        req.send_error_response(error.status, str(error))
    except (ValueError, TypeError, KeyError):
        req.send_error_response(502, "Risposta del robot non riconosciuta.")


def post_drive_command(req, serial: str) -> None:
    body = read_control(req)
    if body is None:
        return
    try:
        req.send_ok(manual_drive.command(serial, body.get("session"), body.get("combo"), body.get("sequence")))
    except ControlError as error:
        req.send_error_response(error.status, str(error))


def post_drive_stop(req, serial: str) -> None:
    body = read_control(req)
    if body is None:
        return
    if body.get("emergency") is True:
        manual_drive.stop(serial)
    else:
        manual_drive.stop_owned(serial, body.get("session"))
    req.send_ok({"stopped": True})


def get_audio_library(req, serial: str) -> None:
    if not same_origin(req):
        return
    if get_robot_by_serial(serial) is None:
        req.send_not_found("Robot non registrato.")
        return
    voice = speech_voice()
    req.send_response_data({
        "items": audio_library.list(serial),
        "original_speaker": speaker.snapshot(serial),
        "speech": {"available": bool(voice), "reason": voice or "Sul PC manca una voce desktop italiana."},
        "rave": rave.snapshot(serial),
    }, cache_control="no-store")


def post_play_audio(req, serial: str, item_id: str) -> None:
    body = read_control(req)
    if body is None:
        return
    if get_robot_by_serial(serial) is None:
        req.send_not_found("Robot non registrato.")
        return
    try:
        content = audio_library.file(serial, item_id).read_bytes()
    except (ValueError, OSError):
        req.send_not_found("Audio non trovato.")
        return
    try:
        req.send_ok(speaker.play(serial, content, volume=body.get("volume", 90)))
    except SpeakerError as error:
        req.send_error_response(error.status, str(error))


def post_stop_audio(req, serial: str) -> None:
    if read_control(req) is None:
        return
    if get_robot_by_serial(serial) is None:
        req.send_not_found("Robot non registrato.")
        return
    try:
        req.send_ok({"job": speaker.stop(serial)})
    except SpeakerError as error:
        req.send_error_response(error.status, str(error))


def post_speak(req, serial: str) -> None:
    body = read_control(req)
    if body is None:
        return
    if get_robot_by_serial(serial) is None:
        req.send_not_found("Robot non registrato.")
        return
    try:
        req.send_ok(speaker.play(serial, synthesize(body.get("text")), volume=body.get("volume", 90)))
    except SpeakerError as error:
        req.send_error_response(error.status, str(error))


def post_rave_start(req, serial: str) -> None:
    body = read_control(req)
    if body is None:
        return
    robot = get_robot_by_serial(serial)
    if robot is None or robot.type != "neato.gen3":
        req.send_not_found("Neato D3–D7 non registrato.")
        return
    try:
        req.send_ok(rave.start(serial, body.get("volume", 90), body.get("move", True),
                              cleaning_mode=body.get("cleaning_mode", 2)))
    except SpeakerError as error:
        req.send_error_response(error.status, str(error))


def post_rave_stop(req, serial: str) -> None:
    if read_control(req) is None:
        return
    if get_robot_by_serial(serial) is None:
        req.send_not_found("Robot non registrato.")
        return
    req.send_ok({"job": rave.stop(serial)})


def post_audio(req, serial: str) -> None:
    if not same_origin(req):
        return
    if get_robot_by_serial(serial) is None:
        req.send_not_found("Robot non registrato.")
        return
    try:
        size = int(req.headers.get("Content-Length", "0"))
        if not 0 < size <= MAX_AUDIO_BYTES:
            req.send_error_response(413, "Il file deve essere inferiore a 6 MB.")
            return
        content = req.rfile.read(size)
        name = unquote(req.headers.get("X-Audio-Name", "Audio.wav"))
        req.send_created(audio_library.add(serial, name, content))
    except ValueError as error:
        req.send_bad_request(str(error))


def get_audio(req, serial: str, item_id: str) -> None:
    if not same_origin(req):
        return
    try:
        content = audio_library.file(serial, item_id).read_bytes()
    except (ValueError, OSError):
        req.send_not_found("Audio non trovato.")
        return
    req.send_response_data(content, content_type="audio/wav", cache_control="no-store")


def delete_audio(req, serial: str, item_id: str) -> None:
    if not same_origin(req):
        return
    try:
        audio_library.delete(serial, item_id)
        req.send_ok({"deleted": True})
    except ValueError as error:
        req.send_bad_request(str(error))
