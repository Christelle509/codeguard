import tempfile
import unittest
from pathlib import Path

from codeguard.analyzer import analyze_source, analyze_file


class TestCodeGuard(unittest.TestCase):
    def test_clean_code(self):
        self.assertEqual(analyze_source("print('Hello')\n"), [])

    def test_syntax_error(self):
        findings = analyze_source("def greet(\n")
        self.assertEqual(findings[0].rule_id, "CG001")
        self.assertEqual(findings[0].severity, "error")

    def test_long_line(self):
        findings = analyze_source("value = '" + ("x" * 100) + "'\n")
        self.assertTrue(any(item.rule_id == "CG002" for item in findings))

    def test_unused_import(self):
        findings = analyze_source("import os\n")
        self.assertTrue(any(item.rule_id == "CG003" for item in findings))

    def test_long_function(self):
        body = "\n".join(f"    value_{i} = {i}" for i in range(55))
        findings = analyze_source("def large_function():\n" + body + "\n")
        self.assertTrue(any(item.rule_id == "CG004" for item in findings))

    def test_unused_local_variable(self):
        source = "def example():\n    unused = 10\n    print('ok')\n"
        findings = analyze_source(source)
        self.assertTrue(any(item.rule_id == "CG005" for item in findings))

    def test_duplicate_function(self):
        source = "def greet():\n    pass\n\ndef greet():\n    pass\n"
        findings = analyze_source(source)
        self.assertTrue(any(item.rule_id == "CG006" for item in findings))

    def test_findings_sorted_by_line(self):
        source = "import os\nx = '" + ("a" * 100) + "'\n"
        findings = analyze_source(source)
        lines = [item.line for item in findings]
        self.assertEqual(lines, sorted(lines))

    def test_analyze_file(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sample.py"
            path.write_text("print('hello')\n", encoding="utf-8")
            self.assertEqual(analyze_file(path)["total_findings"], 0)


if __name__ == "__main__":
    unittest.main()