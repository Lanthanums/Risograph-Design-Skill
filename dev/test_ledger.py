import json
from pathlib import Path
import tempfile
import unittest

import check
import content_plan as poster
import deck_content_plan as deck
import plan_ledger


class LedgerTests(unittest.TestCase):
    def test_one_inventory_including_label_units_and_relations(self):
        source = {"content": {"data": [{"value": 12, "label": "visits"}]},
                  "relations": {"data": "comparison"}}
        for route in (poster, deck):
            self.assertIs(route.inventory, plan_ledger.inventory)
            first = route.inventory(source)[0]
            self.assertEqual(first["unit_context"], {"unit": "visits", "atom": "data.0.label"})
            self.assertEqual(first["relations"], ["comparison"])
            self.assertEqual(route.scaffold(source, "deck")["purpose"], "accompany a talk")
        self.assertEqual(deck.scaffold(source, "poster")["purpose"], "accompany a talk")
        self.assertEqual(poster.scaffold(source)["purpose"], "standalone reading")

    def test_bidirectional_coverage_and_immutable_source(self):
        for route in (deck, poster):
            plan = route.scaffold({"content": {"title": "Moving paper", "quote": "Keep me"}})
            plan["source"]["content"]["title"] = "Rewritten"
            plan["ledger"][1]["into"] = ["m0"]
            plan["modules"][1]["body"] = "Lost 42"
            errors = route.lint(plan)["errors"]
            for message in ("source hash mismatch: restore original source", "source atom changed: title",
                            "ledger/module binding differs: quote", "m1: reverse ledger binding missing quote",
                            "m1: unsourced number 42", "m1: protected quote/name changed: Keep me"):
                self.assertIn(message, errors)

    def test_storyboard_suppresses_summary_layers_only_on_deck(self):
        source = {"content": {"title": "Paper", "body": "The press is ready. " * 40}}
        for route in (poster, deck):
            plan = route.scaffold(source, copy_mode="adapt")
            layer = route.annotate(plan)["ledger"][1]["summary_layers"]
            self.assertEqual(layer["l3"], ["The press is ready."])
            self.assertNotIn("summary_layers", plan["ledger"][1])
            plan["storyboard"] = []
            self.assertEqual("summary_layers" in route.annotate(plan)["ledger"][1], route is poster)

    def test_copy_fields_in_saved_outline(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "plan.json"
            for route in (poster, deck):
                plan = route.scaffold({"content": {"title": "Press"}})
                plan["modules"][0].update(items=[{"context": "Ink", "kicker": "Studio"}])
                route.save(plan, path)
                self.assertEqual(json.loads(path.read_bytes()), plan)
                outline = path.with_suffix(".md").read_text(encoding="utf-8")
                self.assertEqual("Ink\nStudio" in outline, route is deck)
                self.assertIn("## Coverage ledger", outline)

    def test_both_gates_verify_output_evidence_and_repair_command(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "a plan.json"
            for route in (deck, poster):
                plan = route.scaffold({"content": {"title": "Press"}})
                spec = route.to_spec(plan)
                path.write_text(json.dumps(plan), encoding="utf-8-sig")
                self.assertEqual(route.gate(spec, path), route.lint(plan))
                self.assertTrue(route.gate(spec, None, skip=True)["skipped"])
                with self.assertRaisesRegex(ValueError, "Stage 0 required") as exc:
                    route.gate(spec, None, source_path="source with spaces.json")
                self.assertIn(str(Path(route.__file__).resolve()), str(exc.exception))
                self.assertIn("source with spaces.json", str(exc.exception))
                with self.assertRaisesRegex(ValueError, "Stale/unbound evidence profile"):
                    route.gate(dict(spec, evidence={"modified": True}), path)
                with self.assertRaisesRegex(ValueError, "Stale/unbound content plan"):
                    route.gate(dict(spec, content={"title": "Changed"}), path)
                with self.assertRaisesRegex(ValueError, "Stale/unbound content plan"):
                    route.gate(dict(spec, content_plan={}), path)
                path.write_text("{}", encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "Stage 0 lint failed"):
                    route.gate(spec, path)

    def test_deck_cannot_downgrade_a_storyboard_to_a_hash_check(self):
        with self.assertRaisesRegex(ValueError, "cannot be combined"):
            deck.gate({}, None, skip=True, require_storyboard=True)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "plan.json"
            plan = deck.scaffold({"content": {"title": "Press"}})
            path.write_text(json.dumps(plan), encoding="utf-8")
            spec = deck.to_spec(plan)
            with self.assertRaisesRegex(ValueError, "requires plan.storyboard"):
                deck.gate(spec, path, require_storyboard=True)
            with self.assertRaisesRegex(ValueError, "requires plan.storyboard"):
                deck.gate(dict(spec, storyboard=[]), path)
