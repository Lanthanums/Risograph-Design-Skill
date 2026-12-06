from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stdout
import io
from pathlib import Path
import random
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

import numpy as np
from PIL import Image

import check
import make_textures as textures

import deck_paper_stock as deck
import poster_paper_stock as poster


class PlateTests(unittest.TestCase):
    theme = dict(inkA="FE8234", inkB="1D4F55", paper="FCEDD0", ink="242424")

    def test_preparation_order_and_route_isolation(self):
        pieces = [dict(id=str(i), stock=stock, rect=[i*17-2, 7, 70+i*13, 72], rotation=i*2-5,
                       print=[dict(kind="halftone", ink="inkA")], edges=["deckle", "rip", "cut", "torn"])
                  for i, stock in enumerate(("bone", "kraft", "cream", "news"))]
        pieces[1]["translucent"] = .72
        pieces[2]["shape"] = "disc"
        sheet = deck.Plate((155, 90), 1.5, self.theme, 733)
        for piece in pieces:
            sheet.place(piece)
        self.assertEqual(sheet.image().mode, "RGBA")
        for workers in (1, 4):
            parallel = poster.Plate((155, 90), 1.5, self.theme, 733)
            parallel.place_all(pieces, workers=workers)
            self.assertEqual(sheet.records, parallel.records)
            self.assertEqual(sheet.image().tobytes(), parallel.image().tobytes())

    def test_picture_is_deck_only(self):
        piece = dict(id="photo", rect=[1, 2, 40, 42],
                     picture={"path": "missing.png", "treatment": "mono"})
        poster.Plate((50, 50), 1, self.theme, 1).place(piece)
        with self.assertRaises(FileNotFoundError):
            deck.Plate((50, 50), 1, self.theme, 1).place(piece)


class TextureTests(unittest.TestCase):
    def setUp(self):
        self.ctx = textures.Ctx(192, 144, 1, textures.PALETTES["G"])
        self.spec = dict(circles=[[100, 80, 35, "A"]], pattern="circles_r",
                         quiet_zones=[[1, 2, 35, 40]], reverse=True)

    def render(self, page):
        return textures.render_page(self.ctx, self.spec, -11, page)[0].tobytes()

    def test_rendering_does_not_reseed_other_callers(self):
        py_state = random.getstate()
        np_state = np.random.get_state()
        self.render(1)
        self.assertEqual(py_state, random.getstate())
        np.testing.assert_equal(np_state, np.random.get_state())
        with TemporaryDirectory() as tmp, redirect_stdout(io.StringIO()):
            source = Path(tmp) / "in.png"
            Image.linear_gradient("L").save(source)
            args = SimpleNamespace(palette="G", seed=9, infile=source, max_dim=128, cells=35,
                                   out=str(Path(tmp) / "out.png"), format="png", quality=90)
            textures.cmd_duotone(args)
            self.assertEqual(py_state, random.getstate())
            np.testing.assert_equal(np_state, np.random.get_state())

    def test_parallel_pages_match_serial_rendering_with_shared_context(self):
        pages = [2, 1, 3, 2, 4, 1, 3, 4]
        expected = {page: self.render(page) for page in set(pages)}
        self.assertEqual(len(set(expected.values())), 4)
        with ThreadPoolExecutor(4) as pool:
            for page, image in zip(pages, pool.map(self.render, pages)):
                self.assertTrue(image == expected[page], f"seed drift on page {page}")
