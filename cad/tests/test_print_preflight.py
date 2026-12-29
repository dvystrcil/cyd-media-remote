"""The model scripts take Print Preflight from its own repository, not through vt350 (fc-print-preflight#16)."""
import pathlib
import re
import unittest

CAD = pathlib.Path(__file__).resolve().parents[1]
MODULES = "floating|meshcheck|printchamfer|printnote|teardrop|builtin_support|paramdoc"
BARE = re.compile(rf"^\s*(?:import\s+(?:[\w.]+(?:\s+as\s+\w+)?\s*,\s*)*(?:{MODULES})\b|from\s+(?:{MODULES})\s+import)", re.M)


class PrintPreflight(unittest.TestCase):
    def setUp(self):
        self.text = {p.name: p.read_text() for p in sorted(CAD.glob("*.py"))}

    def test_there_are_scripts_to_check(self):
        self.assertTrue(any("print_preflight.chain" in t for t in self.text.values()), "no script uses Print Preflight")

    def test_scripts_import_from_the_package(self):
        self.assertEqual([], [n for n, t in self.text.items() if BARE.search(t)])

    def test_no_script_looks_in_vt350_for_them(self):
        self.assertEqual([], [n for n, t in self.text.items() if "platform/freecad" in t])


if __name__ == "__main__":
    unittest.main()
