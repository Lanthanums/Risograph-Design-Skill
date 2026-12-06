import ast
import unittest

from check import cycles, duplicate_bodies, imports, graph, process_owners, reachable


class ArchitectureTests(unittest.TestCase):
    def test_lazy_edges_and_components(self):
        code = """def run():
            import first
            from second import fn
            command('qa-rendered', [])
            __import__('last')
        """
        self.assertEqual(set(imports(ast.parse(code))), {"first", "second", "qa", "last"})
        edges = {"a": {"b"}, "b": {"a"}, "c": {"c"}, "outer": {"a"}}
        self.assertEqual(cycles(edges), {"a b", "c"})

    def test_poster_contract_and_metrics_do_not_load_planners(self):
        edges = graph()
        for module in ("poster_contract", "poster_design", "poster_metrics"):
            self.assertFalse(reachable(edges, module) & {
                "poster_print", "poster_flow", "poster_direction", "infographic", "poster_run"})

    def test_poster_source_paths_and_overrides(self):
        from poster_design import content_roles
        from poster_contract import validate, ContractError
        source = {"title": "Bus", "blocks": [{"title": "Riders", "text": "32 riders"}]}
        rows = content_roles(source, {"blocks.0.text": "facts"})
        self.assertEqual([(r["source"], r["text"], r["role"]) for r in rows],
                         [("title", "Bus", "hook"), ("blocks.0.title", "Riders", "parallel_set"),
                          ("blocks.0.text", "32 riders", "facts")])
        with self.assertRaisesRegex(ValueError, "no source"):
            content_roles(source, {"blocks.2.text": "facts"})
        with self.assertRaises(ContractError):
            validate({"content": source, "art_direction": {"roles": {"blocks.2.text": "facts"}}})

    def test_poster_void_and_reading_checks(self):
        from poster_metrics import validate_reading, voids
        plan = {"canvas": {"safe": [0, 0, 100, 100], "height": 100},
                "objects": [{"id": "title", "role": "hook", "kind": "text", "rect": [0, 0, 80, 25]},
                            {"id": "foot", "role": "meta", "kind": "text", "rect": [0, 85, 80, 95]}],
                "reading_order": [{"region": "head", "order": 1, "objects": ["title"],
                                   "band": 1, "column": 1}],
                "reading_graph": {"node_ids": ["head"], "edges": []}}
        self.assertEqual(voids(plan), [{"rect": [0, 25, 100, 85], "share": .6, "intentional": False}])
        self.assertEqual(validate_reading(plan), [])
        plan["reading_order"][0]["order"] = 2
        self.assertIn("Reading order indices are not sequential", validate_reading(plan))

    def test_duplicate_functions_and_process_owners(self):
        trees = {
            "a": ast.parse("def f(x):\n    'doc'\n    y = x + 1\n    z = y * y\n    return z"),
            "b": ast.parse("import subprocess\ndef nested():\n    def g(x):\n        y=x+1\n        z=y*y\n        return z"),
        }
        self.assertEqual(process_owners(trees), {"b"})
        self.assertEqual(list(duplicate_bodies(trees)), ["duplicate body a.f line 1, b.g line 3"])
        self.assertFalse(list(duplicate_bodies({"a": trees["a"], "c": ast.parse("def g(x): return x")})))
