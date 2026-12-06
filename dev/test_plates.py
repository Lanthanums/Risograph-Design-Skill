from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import check
from artifact_io import background_file, background_manifest, write_json
from deck_plate import DeckPlates


class PlateTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.source = self.root / "assets"
        self.source.mkdir()
        self.media = self.root / "deck-media"
        self.media.mkdir()
        self.spec = {"meta": {"media": "assets"}, "pages": [{}]}

    def test_stale_jpeg_cannot_hide_missing_input_or_preempt_current_png(self):
        old = self.media / "bg1.jpg"
        old.write_bytes(b"previous deck")
        with self.assertRaisesRegex(ValueError, "Missing input background for page 1"):
            DeckPlates(self.spec, None, self.media, self.root)
        (self.source / "bg1.png").write_bytes(b"current")
        write_json(self.source / "manifest.json",
                   {"pages": [{"page": 1, "file": "bg1.png", "reversed": True, "bytes": 7}]})
        plates = DeckPlates(self.spec, None, self.media, self.root)
        self.assertEqual(plates.reversed_pages, {1})
        self.assertEqual(plates.finish()["total_bytes"], 7)
        self.assertEqual(plates.originals[1], background_file(self.media, 1))
        self.assertEqual(plates.originals[1].read_bytes(), b"current")
        self.assertEqual(old.read_bytes(), b"previous deck")
        self.assertNotIn(old, plates.files)

    def test_explicit_index_and_prebuilt_priority(self):
        for suffix in ("jpeg", "png"):
            (self.source / ("bg1." + suffix)).write_bytes(b"current")
        write_json(self.source / "manifest.json", {"pages": []})
        write_json(self.root / "custom.json", {"pages": [{"page": 1, "file": "bg1.jpeg", "reversed": True}]})
        self.spec["meta"]["bg_manifest"] = "custom.json"
        plates = DeckPlates(self.spec, None, self.media, self.root)
        self.assertEqual(plates.reversed_pages, {1})
        self.assertEqual(plates.originals[1].suffix, ".jpeg")
        self.assertEqual(plates.finish()["pages"][0]["file"], "bg1.jpeg")

    def test_unindexed_media_replaces_stale_lookup_after_quieting(self):
        from types import SimpleNamespace
        from unittest.mock import patch
        from PIL import Image
        from pptx import Presentation
        from artifact_io import sha
        Image.new("RGB", (320, 180), "white").save(self.source / "bg1.png")
        (self.media / "bg1.jpg").write_bytes(b"previous")
        write_json(self.media / "manifest.json",
                   {"pages": [{"page": 1, "file": "bg1.jpg", "reversed": True}]})
        deck = Presentation()
        slide = deck.slides.add_slide(deck.slide_layouts[6])
        plates = DeckPlates(self.spec, SimpleNamespace(paper="FFFFFF"), self.media, self.root)
        self.assertFalse(plates.reversed_pages)
        with patch("textmetrics.audit", return_value=[{"rect": [10, 10, 22, 33]}]):
            picture = plates.place(slide, 1)
        index = plates.finish()
        actual = background_file(self.media, 1)
        self.assertIsNone(background_manifest(self.media, declared_only=True))
        self.assertEqual(actual.name, "bg1-chrome.jpg")
        self.assertEqual(actual.read_bytes(), picture.image.blob)
        self.assertEqual(index["pages"][0]["sha256"], sha(actual)[:16])
        self.assertIn(self.media / "manifest.json", plates.files)
        self.assertFalse((self.source / "manifest.json").exists())
