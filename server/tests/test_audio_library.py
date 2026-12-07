import io
from pathlib import Path
import tempfile
import unittest
import wave

from vacuula_server.audio_library import AudioLibrary


def wav(seconds=1, width=2, rate=16000):
    content = io.BytesIO()
    with wave.open(content, "wb") as audio:
        audio.setnchannels(1)
        audio.setsampwidth(width)
        audio.setframerate(rate)
        audio.writeframes(bytes(int(seconds * rate) * width))
    return content.getvalue()


class AudioTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.library = AudioLibrary(Path(self.temp.name))

    def tearDown(self):
        self.temp.cleanup()

    def test_round_trip_preserves_audio_and_separates_robots(self):
        audio = wav()
        item = self.library.add("robot1", "Voce.wav", audio)
        self.assertEqual(self.library.file("robot1", item["id"]).read_bytes(), audio)
        self.assertEqual(self.library.list("robot1"), [item])
        self.assertEqual(self.library.list("robot2"), [])
        self.assertFalse(self.library.file("robot2", item["id"]).exists())
        self.library.delete("robot1", item["id"])
        self.assertEqual(self.library.list("robot1"), [])

    def test_upload_name_cannot_escape_storage(self):
        item = self.library.add("../../other", "..\\..\\name.wav\x00", wav())
        self.assertEqual(item["name"], "name.wav")
        self.assertTrue(self.library.file("../../other", item["id"]).is_relative_to(Path(self.temp.name)))
        with self.assertRaises(ValueError):
            self.library.file("robot1", "../../other")

    def test_rejects_malformed_truncated_and_incompatible_wav(self):
        for audio in [b"not wav", wav()[:-100], wav(width=1), wav(seconds=31), wav(rate=96000), wav(seconds=0)]:
            with self.subTest(length=len(audio)):
                with self.assertRaises(ValueError):
                    self.library.add("robot1", "bad.wav", audio)
        self.assertEqual(self.library.list("robot1"), [])

    def test_rejects_oversized_upload(self):
        with self.assertRaises(ValueError):
            self.library.add("robot1", "large.wav", bytes(6 * 1024 * 1024 + 1))

    def test_corrupted_metadata_does_not_break_listing(self):
        self.library.add("robot1", "good.wav", wav())
        (self.library.directory("robot1") / "broken.json").write_text("{")
        self.assertEqual(len(self.library.list("robot1")), 1)


if __name__ == "__main__":
    unittest.main()
