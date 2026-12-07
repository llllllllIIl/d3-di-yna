import array
import io
import math
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import wave

from vacuula_server.audio_library import AudioLibrary, MAX_AUDIO_BYTES


FFMPEG = shutil.which("ffmpeg")
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0) if sys.platform == "win32" else 0


def synthetic_mp3(seconds: float) -> bytes:
    """Use generated tones, including a distinct ending, with no user media."""
    rate = 44100
    samples = array.array("h", (
        int(15000 * math.sin(2 * math.pi * (997 if index / rate >= seconds - 0.3 else 440) * index / rate))
        for index in range(round(seconds * rate))
    ))
    if sys.byteorder != "little":
        samples.byteswap()
    source = io.BytesIO()
    with wave.open(source, "wb") as audio:
        audio.setnchannels(1)
        audio.setsampwidth(2)
        audio.setframerate(rate)
        audio.writeframes(samples.tobytes())
    return subprocess.run(
        [FFMPEG, "-hide_banner", "-loglevel", "error", "-nostdin", "-i", "pipe:0",
         "-c:a", "libmp3lame", "-b:a", "128k", "-f", "mp3", "pipe:1"],
        input=source.getvalue(), stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        shell=False, timeout=20, check=True, creationflags=NO_WINDOW,
    ).stdout


class AudioMp3Tests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name).resolve()
        # Confirm the target belongs to the system's temporary directory before
        # TemporaryDirectory recursively cleans it up on Windows.
        self.root.relative_to(Path(tempfile.gettempdir()).resolve())
        self.library = AudioLibrary(self.root)

    def tearDown(self):
        self.temp.cleanup()

    @unittest.skipUnless(FFMPEG, "FFmpeg is needed for the real MP3 integration test")
    def test_complete_mp3_and_ending_are_preserved_as_pcm_wav(self):
        content = synthetic_mp3(16.602)
        # Independent decode without any duration cap provides the full reference.
        expected = subprocess.run(
            [FFMPEG, "-hide_banner", "-loglevel", "error", "-nostdin", "-i", "pipe:0",
             "-ac", "1", "-ar", "44100", "-f", "s16le", "pipe:1"],
            input=content, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            shell=False, timeout=20, check=True, creationflags=NO_WINDOW,
        ).stdout
        item = self.library.add("d3", "Voce completa.MP3", content)
        saved = self.library.file("d3", item["id"]).read_bytes()
        self.assertEqual(item["name"], "Voce completa.MP3")
        self.assertEqual((item["rate"], item["channels"]), (44100, 1))
        self.assertEqual(int.from_bytes(saved[4:8], "little"), len(saved) - 8)
        with wave.open(io.BytesIO(saved), "rb") as audio:
            self.assertEqual(audio.getsampwidth(), 2)
            self.assertGreater(audio.getnframes() / audio.getframerate(), 16.5)
            self.assertLess(audio.getnframes() / audio.getframerate(), 16.8)
            actual = audio.readframes(audio.getnframes())
        self.assertEqual(actual, expected)
        self.assertTrue(any(actual[-20000:]))
        self.assertEqual(self.library.list("d3"), [item])

    @unittest.skipUnless(FFMPEG, "FFmpeg is needed for the real duration rejection test")
    def test_mp3_longer_than_30_seconds_is_rejected_without_saving_a_clip(self):
        content = synthetic_mp3(30.5)
        with self.assertRaisesRegex(ValueError, "30 secondi"):
            self.library.add("d3", "Troppo lungo.mp3", content)
        self.assertEqual(self.library.list("d3"), [])
        self.assertFalse(self.library.directory("d3").exists())

    @unittest.skipUnless(FFMPEG, "FFmpeg is needed for the invalid MP3 integration test")
    def test_non_audio_renamed_mp3_is_rejected(self):
        for content in [b"This is text, not an MP3.", b"<html><body>not audio</body></html>"]:
            with self.subTest(content=content), self.assertRaisesRegex(ValueError, "MP3 valido"):
                self.library.add("d3", "fake.mp3", content)
        self.assertEqual(self.library.list("d3"), [])

    def test_oversized_mp3_is_rejected_before_starting_a_decoder(self):
        with patch("vacuula_server.audio_library.subprocess.run") as convert:
            with self.assertRaisesRegex(ValueError, "6 MB"):
                self.library.add("d3", "large.mp3", bytes(MAX_AUDIO_BYTES + 1))
            convert.assert_not_called()

    def test_missing_ffmpeg_has_an_actionable_italian_message(self):
        with patch("vacuula_server.audio_library.shutil.which", return_value=None):
            with self.assertRaisesRegex(ValueError, "FFmpeg.*PATH.*riavvia"):
                self.library.add("d3", "voice.mp3", b"ID3not-a-real-file")

    def test_decoder_timeout_does_not_save_partial_output(self):
        with patch("vacuula_server.audio_library.shutil.which", return_value="ffmpeg"), \
             patch("vacuula_server.audio_library.subprocess.run", side_effect=subprocess.TimeoutExpired("ffmpeg", 20)):
            with self.assertRaisesRegex(ValueError, "tempo disponibile"):
                self.library.add("d3", "voice.mp3", b"ID3not-a-real-file")
        self.assertEqual(self.library.list("d3"), [])


if __name__ == "__main__":
    unittest.main()
