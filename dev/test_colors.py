from types import SimpleNamespace
import unittest

import check
import deck_print
import elements
import ink_colors as colors
import make_textures as textures
import poster_collage
import poster_design
import qa


class ColorContracts(unittest.TestCase):
    def test_hex_channels_and_palette_precedence(self):
        for reader in (elements._rgb, qa.hex2rgb, poster_design.rgb, textures.hex2rgb):
            self.assertIs(reader, colors.hex2rgb)
            self.assertEqual(reader("#FF6c2F"), (255, 108, 47))
        self.assertIs(textures.PALETTES, colors.PALETTES)
        custom = ",".join(colors.PALETTES["C"])
        self.assertEqual(colors.palette_colors("B", custom), custom.split(","))
        self.assertEqual(colors.palette_colors("B", ""), colors.PALETTES["B"])
        args = SimpleNamespace(palette="B", colors=custom)
        self.assertEqual(textures._cli_palette(args), colors.PALETTES["B"])

    def test_reverse_labels_and_poster_copy_choose_by_linearized_contrast(self):
        self.assertIs(poster_design.contrast, colors.contrast)
        self.assertEqual(colors.contrast("#000000", "FFFFFF"), 21)
        self.assertEqual(colors.contrast("#010203", "010203"), 1)
        for bg, expected in [("757575", "FFFFFF"), ("767676", "000000")]:
            theme = SimpleNamespace(inkA=bg, paper="FFFFFF", ink="000000")
            self.assertEqual(deck_print.chrome_foreground(theme), expected)
            self.assertEqual(poster_design.foreground(bg, vars(theme) | {"body": theme.ink}), expected)

    def test_poster_overprint_rounding_is_distinct_from_collage_floor(self):
        plan = dict(paper="FFFFFF", main=["808080", "010101"], body="000000", accent="AA0000")
        self.assertEqual(poster_design.multiply(*plan["main"]), "010101")
        self.assertEqual(poster_collage.tokens(plan)["accent2"], "000000")
