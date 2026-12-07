import json
from pathlib import Path
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

from vacuula_server.gen3.rave import INTRO, Rave


class Speaker:
    def __init__(self, events):
        self.events = events
        self.started = threading.Event()
        self.hold = False
        self.job = None

    def claim(self, serial, owner):
        self.owner = owner

    def release(self, serial, owner):
        self.owner = None

    def play(self, serial, audio, volume, *, owner):
        assert self.owner is owner
        self.events.append(("play", audio, volume))
        self.job = {"id": len(self.events), "state": "playing", "phase": "playback", "duration": 1}
        self.polls = 0
        self.started.set()
        return self.job

    def current_job(self, serial):
        if self.job and self.job["state"] == "playing" and not self.hold:
            self.polls += 1
            if self.polls > 1:
                self.job["state"] = "finished"
        return self.job

    def stop(self, serial, *, owner):
        assert self.owner is owner
        self.events.append(("stop audio",))
        self.job["state"] = "stopped"


class RaveTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name)
        folder = "f" * 32
        (root / folder).mkdir()
        parts = ["parte-01.wav", "parte-02.wav"]
        for index, name in enumerate(parts, 1):
            (root / folder / name).write_bytes(bytes([index]))
        (root / "track.json").write_text(json.dumps({
            "folder": folder, "title": "Track", "duration": 2, "parts": parts,
        }), encoding="utf-8")
        self.events = []
        self.speaker = Speaker(self.events)
        self.rave = Rave(root, self.speaker)

    def finish(self):
        deadline = time.monotonic() + 3
        while time.monotonic() < deadline:
            job = self.rave.snapshot("d3")["job"]
            if not job["active"]:
                self.assertIsNone(self.speaker.owner)
                return job
            time.sleep(.025)
        self.fail(f"Playback did not finish: {job}")

    @patch("vacuula_server.gen3.rave.open_robot_drive")
    def test_complete_track_without_movement_plays_every_part(self, drive):
        self.rave.start("d3", 90, False)
        self.assertEqual(self.finish()["part"], 2)
        self.assertEqual(self.events, [("play", b"\x01", 90), ("play", b"\x02", 90)])
        drive.assert_not_called()

    def test_stop_during_a_part_prevents_the_next_part(self):
        self.speaker.hold = True
        self.rave.start("d3", 90, False)
        self.assertTrue(self.speaker.started.wait(1))
        self.rave.stop("d3")
        self.assertEqual(self.finish()["message"], "Brano fermato.")
        self.assertEqual(self.events, [("play", b"\x01", 90), ("stop audio",)])

    @patch("vacuula_server.gen3.rave.speech_voice", return_value="Elsa")
    @patch("vacuula_server.gen3.rave.synthesize", return_value=b"intro")
    @patch("vacuula_server.gen3.rave.open_robot_drive", return_value={"session": "drive"})
    @patch("vacuula_server.gen3.rave.manual_drive")
    @patch("vacuula_server.gen3.rave.execute_robot_command")
    def test_intro_turn_then_clean_and_full_track(self, robot, drive, open_drive, say, voice):
        def execute(serial, payload, timeout):
            self.events.append(("robot", payload["cmd"]))
            return {"result": "ok", "state": 1}, 200

        robot.side_effect = execute
        drive.command.side_effect = lambda serial, token, combo, sequence: self.events.append(("drive", combo))
        drive.stop_owned.side_effect = lambda serial, token: self.events.append(("close drive",))
        self.rave.start("d3", 90, True, cleaning_mode=1)
        self.assertEqual(self.finish()["message"], "Brano riprodotto per intero.")
        say.assert_called_once_with(INTRO)
        open_drive.assert_called_once_with("d3", cleaning_mode=1)
        robot.assert_any_call("d3", {"cmd": "startCleaning", "params": {
            "category": 2, "mode": 1, "navigationMode": 1,
        }}, timeout=5)
        self.assertEqual(self.events, [
            ("play", b"intro", 90), ("drive", "pivot-left"), ("close drive",),
            ("robot", "getRobotState"), ("play", b"\x01", 90),
            ("robot", "startCleaning"), ("play", b"\x02", 90), ("robot", "stopCleaning"),
        ])


if __name__ == "__main__":
    unittest.main()
