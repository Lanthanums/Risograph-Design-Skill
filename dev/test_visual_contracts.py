from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from PIL import Image

import check
import collage_pieces
import deck_sheet_type
import layout
import layout_check
from artifact_io import sha
from collage_pieces import add_marks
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

    def test_restored_layout_receives_marks_and_text_only_reading_order(self):
        page = dict(objects=[], regions=[], reading_order=[], ink_plan={"main": ["first", "second"]})
        rect, path, node = evidence_marks.mark_writers(page)
        probe = page["objects"]
        rect("discard", [0, 0, 2, 2], "first")
        page.update(objects=[], regions=[], reading_order=[])
        rule = path("rule", [[[1, 2], [3, 4]]])
        box = rect("box", [2, 3, 7, 12], "second")
        self.assertEqual([o["id"] for o in probe], ["discard"])
        self.assertEqual(page["objects"], [rule, box])
        self.assertEqual((rule["rect"], rule["line"]), ([0, 1, 4, 5], "second"))
        node("empty", [None, rule], rule["rect"])
        title = dict(id="title", kind="text", rect=[3, 4, 6, 7])
        node("head", [None, box, title], box["rect"], 0, 2)
        self.assertEqual(page["reading_order"], [
            dict(order=1, region="head", objects=["title"], band=0, column=2, x=3)])
        self.assertEqual(page["regions"], [dict(id="head", rect=box["rect"], objects=["title"], column=2)])

    def test_print_marks_preserve_existing_layers_and_round_once(self):
        prior = [dict(kind="image")]
        piece = {"print": prior}
        add_marks(piece, "ink", [])
        self.assertIs(piece["print"], prior)
        add_marks(piece, "inkB", [[1.123, 2, 3, 4.678]], .45, rough=True)
        self.assertEqual(piece["print"], [dict(kind="image"),
            dict(kind="marks", ink="inkB", rects=[[1.12, 2, 3, 4.68]], opacity=.45, rough=True)])
        self.assertEqual(len(prior), 1)

    def test_sheet_lines_keep_route_specific_emphasis_limits(self):
        clause = "one two three four five six seven"
        sentence = "At noon: " + clause + "."
        self.assertIsNone(deck_sheet_type.auto_emphasis(sentence))
        self.assertEqual(poster_collage._emphasis(sentence, None), clause)
        self.assertEqual(poster_collage._emphasis(sentence, "noon"), "noon")
        self.assertEqual(collage_pieces.segments(["red ink", "over", "blue"], 4, 14),
                         [(0, 4, 7), (1, 0, 4), (2, 0, 1)])
        objects = [dict(id="m-nav-2", rect=[0, 40, 10, 45]),
                   dict(id="visual_data.items.2.label", rect=[12, 42, 30, 53]),
                   dict(id="m-nav-1", rect=[0, 10, 10, 18])]
        self.assertEqual(collage_pieces.row_bounds(objects), [[10, 18], [40, 53]])

    def test_geometry_connects_chains_but_ink_requires_matching_text_and_layers(self):
        from types import SimpleNamespace
        boxes = [[x, 0, x + 10, 10] for x in (0, 45, 12, 24)]
        self.assertEqual(layout_check._clusters(boxes, 3), [[0, 2, 3], [1]])
        shape = SimpleNamespace(name="riso-layer[1]", text_frame=SimpleNamespace(paragraphs=[]))
        texts = [dict(text="press", rect=box, shape=shape) for box in boxes]
        self.assertEqual(layout.layer_groups(texts, 12), [[0, 2, 3], [1]])
        texts[2]["text"] = "ink"
        self.assertEqual(layout.layer_groups(texts, 12), [[0], [1], [2], [3]])
        shape.name = "ordinary"
        self.assertEqual(layout.layer_groups(texts, 100), [[0], [1], [2], [3]])
