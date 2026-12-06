import unittest
from types import SimpleNamespace

import check
import chart_qa
import deck_chart_qa
import deck_source_profile as deck
import source_profile as poster
from evidence_scale import scale


class EvidenceTests(unittest.TestCase):
    def test_distinct_route_rules(self):
        context = {"unit": "visits", "atom": "chart.unit"}
        accepted, excluded = poster.quantities("10000001", "row", context)
        self.assertEqual(accepted[0]["value"], 10000001)
        self.assertEqual(accepted[0]["unit_provenance"], context)
        self.assertFalse(excluded)
        self.assertEqual(deck.quantities("10000001", "row", context)[1][0]["reason"], "phone/identifier")
        self.assertEqual(deck.quantities("4.4 kg", "row")[0][0]["value"], 4.4)
        self.assertEqual(poster.quantities("4.4 kg", "row")[1][0]["reason"], "enumeration")
        atom = {"id": "row", "text": "Source", "relations": ["contrast"]}
        for module, kind in [(poster, "statement"), (deck, "contrast")]:
            self.assertEqual(module.profile([atom])["atoms"][0]["evidence"][0]["kind"], kind)

    def test_poster_ignores_non_iterable_declarations(self):
        atom = {"id": "a", "text": "A fact"}
        for value in (None, 0):
            row = poster.profile([dict(atom, relations=value)])["atoms"][0]
            self.assertEqual(row, poster.profile([atom])["atoms"][0])

    def test_quoted_figure_and_legacy_chart_unit(self):
        self.assertTrue(deck.quoted_figure("4.4", "billion years", "4.4 billion years ago"))
        self.assertFalse(deck.quoted_figure("4.4", "billion years", "14.4 billion years ago"))
        slide = SimpleNamespace(shapes=[])
        plan = {"objects": [{"id": "bar", "chart_unit": "kg"}]}
        self.assertTrue(deck_chart_qa.check(slide, plan)["ok"])
        self.assertFalse(chart_qa.check(slide, plan)["ok"])
        slide.shapes.append(SimpleNamespace(name="art[bar]", text="12 kg", has_text_frame=True))
        self.assertTrue(chart_qa.check(slide, plan)["ok"])

    def test_poster_labels_do_not_require_deck_quote_atoms(self):
        plan = {"evidence": {"profile": {"atoms": None, "quantities": []}},
                "objects": [{"id": "stat", "data_label": {"value": 3, "unit": "kg"}}]}
        report = chart_qa.check(SimpleNamespace(shapes=[]), plan)
        self.assertEqual(report["status"], "SOURCE_CHECKED")
        self.assertEqual(len(report["errors"]), 2)

    def test_scale_boundaries(self):
        self.assertEqual(scale(.5)["word_budget"], [100, 210])
        self.assertEqual(scale(.375)["word_budget"], [110, 235])
        for value in (-1, 1.01, float("nan"), float("inf")):
            with self.assertRaises(ValueError):
                scale(value)

    def test_ownership(self):
        owner = check.owners()
        for name in ("source_profile", "chart_qa"):
            self.assertEqual(owner[name], "poster")
            self.assertEqual(owner["deck_" + name], "deck")
        for name in ("source_evidence", "chart_checks", "evidence_scale"):
            self.assertEqual(owner[name], "shared")
