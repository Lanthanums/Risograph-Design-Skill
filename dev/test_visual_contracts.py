from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from PIL import Image

import check
from artifact_io import sha
import deck_collage
import deck_preview
import evidence_metrics
import deck_evidence_forms
import evidence_forms
import evidence_marks
import evidence_style
import poster_collage
import poster_review


class VisualContracts(unittest.TestCase):
    def test_seeded_pieces_and_draw_order(self):
        samples = [
            (deck_collage.Composer(7, 2, []), "plum-screen", [-4.77, 4.09, -1.86, 0, -16.96], .9768127370535497),
            (poster_collage.Composer(7, 2, [0, 0, 600, 800]), "flood-screen",
             [-5.99, 2.65, -2.14, 0, -16.06], .04786168854092432),
        ]
        for composer, second, angles, following in samples:
            composer.stack([70, 72, 390, 510])
            pieces = composer.under + composer.over
            self.assertEqual([p["treatment"] for p in pieces], ["duotone", second, "news", "spot", "bone"])
            self.assertEqual([p["rotation"] for p in pieces], angles)
            self.assertEqual(composer.rng.random(), following)

    def test_surface_and_footer_cannot_mask_unused_body(self):
        plan = {"canvas": {"width": 100, "height": 200, "safe": [0, 0, 100, 190]},
                "objects": [{"kind": "text", "rect": [5, 4, 100, 90], "fit": {"width": 70}},
                            {"kind": "path", "layer": "surface", "rect": [0, 0, 100, 200]},
                            {"kind": "text", "role": "meta", "rect": [5, 180, 60, 190], "fit": {"width": 42}}]}
        measured = evidence_metrics.edge_void(plan)
        self.assertEqual(measured["bottom_unused"], .5)
        self.assertEqual(measured["right"], .25)
        self.assertEqual(evidence_metrics.union_area([[1, 1, 5, 5], [3, 2, 6, 5]]), 19)

    def test_swiss_stroke_is_route_specific(self):
        for deck, width in [(True, 2), (False, .75)]:
            mark = {"kind": "path", "line": "123456", "line_width": 2}
            plan = {"seed": 5, "dialect": "swiss", "ink_plan": {}, "objects": [mark]}
            evidence_style.apply(plan, 0, {"id": "m"}, [0, 0, 10, 10], 10, deck=deck)
            self.assertEqual(mark["line_width"], width)

    def test_review_inputs_use_the_original_png_digest(self):
        self.assertIs(deck_preview.review_images, poster_review.review_images)
        with TemporaryDirectory() as directory:
            png = Path(directory) / "page.png"
            Image.new("RGBA", (105, 123)).save(png)
            review = deck_preview.review_images(png, directory)
            self.assertEqual(review["render_sha256"], sha(png))
            for name in ("thumbnail-10pct.png", "blur.png"):
                with Image.open(png.with_name(name)) as image:
                    self.assertEqual(image.size, (10, 12))
                    self.assertEqual(image.mode, "RGB")


    def test_editable_mark_vocabulary_and_source_bindings(self):
        self.assertIs(deck_evidence_forms.FORMS, evidence_forms.FORMS)
        source = {"info_type": "comparison", "visual_data": {"unit": "people"}}
        self.assertEqual(evidence_marks.visual_data(source)["icon"], "person")
        self.assertNotIn("icon", source["visual_data"])
        for engine in (deck_evidence_forms, evidence_forms):
            plan = dict(objects=[], module_metrics=[], seed=1, ink_plan={"main": ["FF0000", "0000FF"]},
                        scale_ladder={"body": 18}, canvas={"height": 800}, dialect="swiss",
                        hero={"object_ids": []})

            def put(oid, value, x, y, w, size, *args):
                obj = dict(id=oid, kind="text", rect=[x, y, x+w, y+size], fit={"width": size})
                plan["objects"].append(obj)
                return obj

            ctx = dict(plan=plan, put=put, rect=None, path=None, node=lambda *a: None, theme={})
            stat = dict(id="m", level=2, visual="stat-tile", info_type="statistic",
                        visual_data=dict(atom="n", value=3, label="Readers", unit="people"))
            engine.render_module(0, stat, iter([5, 7, 720, 700]), ctx)
            objects = plan["objects"]
            self.assertEqual(objects[0]["data_label"], {"atom": "n", "value": 3, "unit": "people"})
            self.assertEqual(plan["hero"]["object_ids"], [objects[0]["id"]])
            self.assertEqual(len([o for o in objects if "-count-" in o["id"]]), 3)
            self.assertFalse(plan["module_metrics"][0]["text_only"])
            with self.assertRaisesRegex(ValueError, "stat-row supports"):
                engine.render_module(1, dict(stat, visual="stat-row"), [0, 0, 500, 500], ctx)
