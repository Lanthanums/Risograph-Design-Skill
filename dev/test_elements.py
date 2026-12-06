import json
import subprocess
import sys
import unittest

from check import SCRIPTS


class ElementTests(unittest.TestCase):
    def test_import_orders(self):
        check = """
assert len(b.REGISTRY) == 74 and len(b.own()) == 41
assert next(iter(b.REGISTRY)) == "torn_paper"
import elements
assert b.REGISTRY is elements.REGISTRY
"""
        for first in ("", "import elements"):
            subprocess.run([sys.executable, "-c", first + "\nimport elements_b as b\n" + check],
                           cwd=SCRIPTS, check=True)

    def test_catalogue(self):
        for args, count in [([], 74), (["--safe"], 38), (["--role", "hero"], 16),
                            (["--dialect", "C", "--safe"], 13), (["--dialect", "F"], 27)]:
            raw = subprocess.check_output([sys.executable, "elements.py", "catalogue", "--json", *args],
                                          cwd=SCRIPTS)
            self.assertEqual(len(json.loads(raw)), count)

    def test_safe_pools_are_shared_and_exclude_authored_copy(self):
        import compose
        import poster_legacy_compose as poster
        from elements import COPY_FIELDS
        for primary in "ABCDEF":
            for secondary in "ABCDEF":
                pool = compose.element_pool(primary, secondary)
                self.assertEqual(pool, poster.element_pool(primary, secondary))
                self.assertFalse(set(COPY_FIELDS) & {n for _, n in pool})
                self.assertEqual(compose.element_pool(primary, secondary, candidates=[]), [])
        with self.assertRaisesRegex(ValueError, "poster canvas"):
            poster.plan_page("quote", "A", "B", "poster", None, [])
