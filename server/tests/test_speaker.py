import io
import json
from pathlib import Path
import struct
import subprocess
import tempfile
import threading
import time
import unittest
import wave

from vacuula_server.gen3.speaker import OriginalSpeaker, SpeakerError, normalize_wav


def wav(samples, rate=44100, channels=1):
    content = io.BytesIO()
    with wave.open(content, "wb") as target:
        target.setparams((channels, 2, rate, 0, "NONE", "not compressed"))
        target.writeframes(struct.pack(f"<{len(samples)}h", *samples))
    return content.getvalue()


class SpeakerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="speaker path with spaces ")
        self.speaker = OriginalSpeaker(Path(self.temp.name), runner=self.success)
        self.directory = self.speaker.directory("D3")
        self.directory.mkdir()
        (self.directory / "config.json").write_text(json.dumps({
            "serial": "D3", "host": "192.168.40.10", "source_ip": "192.168.40.2",
            "port": 2222, "installed": True, "verified": True,
        }), encoding="utf-8")
        (self.directory / "client_key").touch()
        (self.directory / "known_hosts").touch()

    def tearDown(self):
        self.temp.cleanup()

    @staticmethod
    def success(args, **kwargs):
        output = b"d3-audio-v1 stopped\n" if args[-1].split()[0] == "stop" else (
            f'd3-audio-v1 bytes={len(kwargs["input"])}\nd3-audio-v1 wave_exit=0\n'.encode())
        return subprocess.CompletedProcess(args, 0, output, b"")

    def wait_state(self, expected, timeout=2):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            job = self.speaker.snapshot("D3")["job"]
            if job["state"] == expected:
                return job
            time.sleep(.005)
        self.fail(f"Job did not reach {expected}: {job}")

    def test_normalization_keeps_complete_stereo_recording_and_sample_range(self):
        frames, rate = 16001, 8000
        samples = [32767, 32767] * frames
        normalized, duration = normalize_wav(wav(samples, rate, 2))
        with wave.open(io.BytesIO(normalized), "rb") as audio:
            self.assertEqual((audio.getnchannels(), audio.getsampwidth(), audio.getframerate()), (1, 2, 44100))
            self.assertEqual(audio.getnframes(), round(frames * 44100 / rate))
            pcm = audio.readframes(audio.getnframes())
            self.assertEqual(struct.unpack_from("<h", pcm)[0], 32767)
            self.assertEqual(struct.unpack_from("<h", pcm, len(pcm) - 2)[0], 32767)
            self.assertLessEqual(abs(audio.getnframes() / 44100 - duration), 1 / 44100)
        self.assertEqual(duration, frames / rate)

    def test_overlong_and_truncated_wav_are_rejected_instead_of_cut(self):
        for data in (wav([0] * (8000 * 30 + 1), 8000), wav([1, 2, 3])[:-2]):
            with self.subTest(length=len(data)):
                with self.assertRaises(SpeakerError):
                    normalize_wav(data)

    def test_arguments_pin_known_host_and_scope_legacy_algorithms(self):
        directory, config = self.speaker._configuration("D3")
        args = self.speaker._ssh_args(directory, config, "play 90")
        self.assertEqual(args[-2:], ["root@192.168.40.10", "play 90"])
        self.assertIn(f'UserKnownHostsFile="{(directory / "known_hosts").resolve().as_posix()}"', args)
        self.assertIn("StrictHostKeyChecking=yes", args)
        self.assertIn("IdentitiesOnly=yes", args)
        self.assertIn("HostKeyAlgorithms=ssh-rsa", args)
        self.assertEqual(args[args.index("-b") + 1], "192.168.40.2")
        with self.assertRaises(SpeakerError):
            self.speaker._ssh_args(directory, config, "play 90; shutdown")

    def test_unverified_or_wrong_robot_cannot_be_used(self):
        config = json.loads((self.directory / "config.json").read_text())
        config["verified"] = False
        (self.directory / "config.json").write_text(json.dumps(config))
        self.assertFalse(self.speaker.snapshot("D3")["available"])
        with self.assertRaises(SpeakerError):
            self.speaker.play("D3", wav([1, 2]))
        self.assertFalse(self.speaker.snapshot("different")["available"])

    def test_play_runs_in_background_and_refuses_concurrent_play(self):
        entered, finish = threading.Event(), threading.Event()
        def runner(args, **kwargs):
            entered.set()
            finish.wait(2)
            return self.success(args, **kwargs)
        self.speaker.runner = runner
        first = self.speaker.play("D3", wav([1, 2]))
        self.assertEqual(first["state"], "playing")
        self.assertTrue(entered.wait(1))
        try:
            with self.assertRaises(SpeakerError):
                self.speaker.play("D3", wav([3, 4]))
        finally:
            finish.set()
        self.assertEqual(self.wait_state("finished")["id"], first["id"])

    def test_next_play_waits_for_the_cancelled_transfer_to_close(self):
        path = self.directory / "config.json"
        path.write_text(json.dumps({**json.loads(path.read_text()), "transport": "ssh-audio-v2"}), encoding="utf-8")
        first_entered, first_finish = threading.Event(), threading.Event()
        second_entered, second_finish = threading.Event(), threading.Event()
        calls = []
        stops = []
        def runner(args, **kwargs):
            if args[-1].split()[0] == "stop":
                stops.append(args[-1])
                return self.success(args, **kwargs)
            calls.append(args[-1])
            entered, finish = ((first_entered, first_finish) if len(calls) == 1
                               else (second_entered, second_finish))
            entered.set()
            finish.wait(2)
            return self.success(args, **kwargs)
        self.speaker.runner = runner
        old = self.speaker.play("D3", wav([1, 2]))
        self.assertTrue(first_entered.wait(1))
        self.assertEqual(self.speaker.stop("D3")["phase"], "stopping")
        self.assertEqual(calls[0], f'play 90 48 {old["id"]}')
        self.assertEqual(stops, [f'stop {old["id"]}'])
        try:
            with self.assertRaises(SpeakerError):
                self.speaker.play("D3", wav([3, 4]))
        finally:
            first_finish.set()
        self.assertEqual(self.wait_state("stopped")["id"], old["id"])
        new = self.speaker.play("D3", wav([3, 4]))
        try:
            self.assertTrue(second_entered.wait(1))
            self.assertEqual(new["phase"], "sending")
        finally:
            second_finish.set()
        self.assertEqual(self.wait_state("finished")["id"], new["id"])

    def test_incomplete_remote_transfer_is_an_error(self):
        self.speaker.runner = lambda args, **kwargs: subprocess.CompletedProcess(
            args, 0, b"d3-audio-v1 bytes=1\nd3-audio-v1 wave_exit=0\n", b"")
        self.speaker.play("D3", wav([1, 2, 3]))
        self.assertIn("incompleto", self.wait_state("error")["message"])

    def test_stop_after_server_restart_still_reaches_the_robot(self):
        commands = []
        def runner(args, **kwargs):
            commands.append(args[-1])
            return self.success(args, **kwargs)
        self.speaker.runner = runner
        self.assertIsNone(self.speaker.stop("D3"))
        self.assertEqual(commands, ["stop"])

    def test_stop_inflight_blocks_new_job_when_worker_finishes(self):
        play_entered, finish_play = threading.Event(), threading.Event()
        stop_entered, finish_stop = threading.Event(), threading.Event()
        def runner(args, **kwargs):
            if args[-1] == "stop":
                stop_entered.set()
                finish_stop.wait(2)
            else:
                play_entered.set()
                finish_play.wait(2)
            return self.success(args, **kwargs)
        self.speaker.runner = runner
        self.speaker.play("D3", wav([1, 2]))
        self.assertTrue(play_entered.wait(1))
        stopper = threading.Thread(target=self.speaker.stop, args=("D3",))
        stopper.start()
        self.assertTrue(stop_entered.wait(1))
        try:
            finish_play.set()
            time.sleep(.02)
            with self.assertRaises(SpeakerError):
                self.speaker.play("D3", wav([3, 4]))
        finally:
            finish_stop.set()
            stopper.join(1)
        self.assertEqual(self.speaker.snapshot("D3")["job"]["state"], "stopped")


if __name__ == "__main__":
    unittest.main()
