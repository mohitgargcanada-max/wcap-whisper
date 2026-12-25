"""Offline checks using temporary files only."""
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from clips import destination, finalize


class RecordingTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.first = self.folder / "20261224_090000.mp4"
        self.first.write_bytes(b"first")

    def test_daily_number_and_title(self):
        saved = finalize([self.first], [], "Team: Review?")
        self.assertEqual(saved.name, "2026-12-24 - 001 - Team Review.mp4")
        self.assertEqual(saved.read_bytes(), b"first")
        self.assertEqual(destination(self.first, "").name, "2026-12-24 - 002 - Recording.mp4")
        tomorrow = self.folder / "20261225_090000.mp4"
        self.assertEqual(destination(tomorrow, "Demo").name, "2026-12-25 - 001 - Demo.mp4")

    def test_matching_transcript(self):
        text = self.first.with_suffix(".txt")
        text.write_text("09:00:01 Welcome", encoding="utf8")
        saved = finalize([self.first], [text], "Demo")
        self.assertEqual(saved.with_suffix(".txt").read_bytes(), b"09:00:01 Welcome\n")
        self.assertEqual(len(list(self.folder.iterdir())), 2)

    @patch("clips.probe")
    def test_mismatch_preserves_originals(self, probe):
        second = self.folder / "20261224_091000.mp4"
        second.write_bytes(b"second")
        probe.side_effect = [([{"width": width}], [100], 10) for width in (1280, 1920)]
        with self.assertRaisesRegex(ValueError, "settings changed"):
            finalize([self.first, second], [], "Demo")
        self.assertEqual(self.first.read_bytes(), b"first")
        self.assertEqual(second.read_bytes(), b"second")
