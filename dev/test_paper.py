import unittest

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
