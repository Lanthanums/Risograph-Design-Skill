import unittest
from unittest.mock import patch
from tempfile import TemporaryDirectory
from pathlib import Path

import check
import metric_cache
import textmetrics as tm
import typefit as tf


class TextTests(unittest.TestCase):
    def test_cache_tracks_collection_index_and_bytes(self):
        with TemporaryDirectory() as tmp:
            font = Path(tmp) / "font.ttc"
            font.write_bytes(b"test")
            first = metric_cache.key("advance", ["hi"], font, 0)
            self.assertNotEqual(first, metric_cache.key("advance", ["hi"], font, 1))
            font.write_bytes(b"changed")
            self.assertNotEqual(first, metric_cache.key("advance", ["hi"], font, 0))

    def test_rich_and_plain_boundaries(self):
        opts = dict(font="Example", bold=False, size=10, spc=0)
        value = "One 35 kg\n\ntwo!"
        with patch.object(tm, "resolve", return_value="example"), patch.object(
                tm, "advance", side_effect=lambda text, *args: len(text)):
            plain = tf.lines_of(value, "Example", 10, 6)
            rich = tf.wrap_runs([("One 3", opts), ("5 kg\n\ntwo!", opts)], 6)
            self.assertEqual(plain, ["One", "35 kg", "", "two!"])
            self.assertEqual(["".join(t for t, _ in line) for line in rich], plain)
            with self.assertRaisesRegex(ValueError, "unbreakable"):
                tf.lines_of("Indivisible", "Example", 10, 4)

    def test_metric_dependencies(self):
        edges = check.graph()
        self.assertFalse(check.reachable(edges, "textmetrics") & {"typefit", "riso_kit", "layout"})
        self.assertNotIn("textmetrics", check.reachable(edges, "metric_cache"))
