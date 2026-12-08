import unittest
from codeguard.analyzer import analyze_source


class TestCodeGuard(unittest.TestCase):

    def test_clean_code(self):
        findings = analyze_source("print('Hello')\n")
        self.assertEqual(findings, [])

    def test_syntax_error(self):
        findings = analyze_source("def greet(\n")
        self.assertEqual(findings[0].rule_id, "CG001")

    def test_long_line(self):
        source = "x = " + "a" * 100 + "\n"
        findings = analyze_source(source)
        self.assertTrue(any(f.rule_id == "CG002" for f in findings))

    def test_unused_import(self):
        findings = analyze_source("import os\n")
        self.assertTrue(any(f.rule_id == "CG003" for f in findings))

    def test_long_function(self):
        body = "\n".join(f"    value_{i} = {i}" for i in range(55))
        source = f"def large_function():\n{body}\n"
        findings = analyze_source(source)
        self.assertTrue(any(f.rule_id == "CG004" for f in findings))


if __name__ == "__main__":
    unittest.main()