import argparse
import io
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from codeguard.analyzer import analyze_file, analyze_source
from codeguard.cli import main, positive_integer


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

    def test_configurable_line_limit(self):
        findings = analyze_source("x = '12345'\n", max_line_length=20)
        self.assertFalse(any(item.rule_id == "CG002" for item in findings))

    def test_unused_import(self):
        findings = analyze_source("import os\n")
        self.assertTrue(any(item.rule_id == "CG003" for item in findings))

    def test_used_import_is_not_reported(self):
        findings = analyze_source("import os\nprint(os.name)\n")
        self.assertFalse(any(item.rule_id == "CG003" for item in findings))

    def test_long_function(self):
        body = "\n".join(f"    value_{i} = {i}" for i in range(55))
        findings = analyze_source("def large_function():\n" + body + "\n")
        self.assertTrue(any(item.rule_id == "CG004" for item in findings))

    def test_configurable_function_limit(self):
        source = "def short_function():\n    pass\n"
        findings = analyze_source(source, max_function_lines=1)
        self.assertTrue(any(item.rule_id == "CG004" for item in findings))

    def test_unused_local_variable(self):
        source = "def example():\n    unused = 10\n    print('ok')\n"
        findings = analyze_source(source)
        self.assertTrue(any(item.rule_id == "CG005" for item in findings))

    def test_used_local_variable_is_not_reported(self):
        source = "def example():\n    used = 10\n    print(used)\n"
        findings = analyze_source(source)
        self.assertFalse(any(item.rule_id == "CG005" for item in findings))

    def test_duplicate_function(self):
        source = "def greet():\n    pass\n\ndef greet():\n    pass\n"
        findings = analyze_source(source)
        self.assertTrue(any(item.rule_id == "CG006" for item in findings))

    def test_duplicate_async_function(self):
        source = "async def greet():\n    pass\n\nasync def greet():\n    pass\n"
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

    def test_analyze_source_rejects_non_string(self):
        with self.assertRaises(TypeError):
            analyze_source(b"print('hello')")

    def test_analyze_source_rejects_invalid_limits(self):
        for limit_name in ("max_line_length", "max_function_lines"):
            kwargs = {limit_name: 0}
            with (
                self.subTest(limit_name=limit_name),
                self.assertRaises(ValueError),
            ):
                analyze_source("print('hello')", **kwargs)

        with self.assertRaises(TypeError):
            analyze_source("print('hello')", max_line_length=True)

    def test_analyze_file_rejects_invalid_path_type(self):
        with self.assertRaises(TypeError):
            analyze_file(123)

    def test_analyze_file_missing_file(self):
        with self.assertRaises(FileNotFoundError):
            analyze_file("missing-codeguard-file.py")

    def test_analyze_file_invalid_utf8(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "invalid.py"
            path.write_bytes(b"\xff\xfe")
            with self.assertRaises(UnicodeDecodeError):
                analyze_file(path)

    def test_positive_integer(self):
        self.assertEqual(positive_integer("100"), 100)
        with self.assertRaises(argparse.ArgumentTypeError):
            positive_integer("0")

    def test_cli_human_output(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sample.py"
            path.write_text("import os\n", encoding="utf-8")
            output = io.StringIO()
            with redirect_stdout(output):
                status = main([str(path)])
            self.assertEqual(status, 0)
            self.assertIn("CodeGuard report:", output.getvalue())
            self.assertIn("CG003", output.getvalue())

    def test_cli_json_output(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sample.py"
            path.write_text("print('hello')\n", encoding="utf-8")
            output = io.StringIO()
            with redirect_stdout(output):
                status = main([str(path), "--json"])
            self.assertEqual(status, 0)
            self.assertIn('"total_findings": 0', output.getvalue())

    def test_cli_missing_file(self):
        error_output = io.StringIO()
        with redirect_stderr(error_output):
            status = main(["missing-codeguard-file.py"])
        self.assertEqual(status, 2)
        self.assertIn("file not found", error_output.getvalue())

    def test_cli_directory_path(self):
        with tempfile.TemporaryDirectory() as directory:
            error_output = io.StringIO()
            with redirect_stderr(error_output):
                status = main([directory])
            self.assertEqual(status, 2)
            self.assertIn("is a directory", error_output.getvalue())

    def test_closure_reference_is_not_unused(self):
        source = "def outer():\n    value = 10\n    def inner():\n        return value\n"
        findings = analyze_source(source)
        self.assertFalse(any(
            item.rule_id == "CG005" and "value" in item.message
            for item in findings
        ))

    def test_lambda_reference_is_not_unused_outer_variable(self):
        source = "def outer():\n    value = 10\n    callback = lambda: value\n"
        findings = analyze_source(source)
        self.assertFalse(any(
            item.rule_id == "CG005" and "value" in item.message
            for item in findings
        ))

    def test_async_function_arguments_and_locals(self):
        source = "async def sample(value):\n    unused = 10\n    return value\n"
        findings = analyze_source(source)
        self.assertTrue(any(item.rule_id == "CG005" for item in findings))
        self.assertFalse(any("value" in item.message for item in findings))

    def test_async_nested_function_reference(self):
        source = "async def outer():\n    value = 10\n    async def inner():\n        return value\n"
        findings = analyze_source(source)
        self.assertFalse(any(
            item.rule_id == "CG005" and "value" in item.message
            for item in findings
        ))

    def test_import_alias_is_detected_when_used(self):
        source = "import os as operating_system\nprint(operating_system.name)\n"
        findings = analyze_source(source)
        self.assertFalse(any(item.rule_id == "CG003" for item in findings))

    def test_from_import_alias_is_detected_when_unused(self):
        source = "from pathlib import Path as FilePath\n"
        findings = analyze_source(source)
        self.assertTrue(any(item.rule_id == "CG003" for item in findings))

    def test_import_listed_in_all_is_not_reported(self):
        source = "from pathlib import Path\n__all__ = ['Path']\n"
        findings = analyze_source(source)
        self.assertFalse(any(item.rule_id == "CG003" for item in findings))

    def test_dynamic_import_context_reduces_false_positive(self):
        source = "import os\nprint(globals())\n"
        findings = analyze_source(source)
        self.assertFalse(any(item.rule_id == "CG003" for item in findings))

    def test_analyze_file_permission_error(self):
        with (
            patch("pathlib.Path.read_text", side_effect=PermissionError),
            self.assertRaises(PermissionError),
        ):
            analyze_file("protected.py")

    def test_analyze_file_general_io_error(self):
        with (
            patch("pathlib.Path.read_text", side_effect=OSError("I/O failure")),
            self.assertRaises(OSError),
        ):
            analyze_file("broken.py")

    def test_positive_integer_rejects_text(self):
        with self.assertRaises(argparse.ArgumentTypeError):
            positive_integer("invalid")

    def test_cli_utf8_error(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "invalid.py"
            path.write_bytes(b"\xff\xfe")
            error_output = io.StringIO()
            with redirect_stderr(error_output):
                status = main([str(path)])
            self.assertEqual(status, 2)
            self.assertIn("not valid UTF-8", error_output.getvalue())

    def test_cli_permission_error(self):
        error_output = io.StringIO()
        with (
            patch("codeguard.cli.analyze_file", side_effect=PermissionError),
            redirect_stderr(error_output),
        ):
            status = main(["protected.py"])
        self.assertEqual(status, 2)
        self.assertIn("permission denied", error_output.getvalue())

    def test_cli_general_io_error(self):
        error_output = io.StringIO()
        with (
            patch("codeguard.cli.analyze_file", side_effect=OSError("I/O failure")),
            redirect_stderr(error_output),
        ):
            status = main(["broken.py"])
        self.assertEqual(status, 2)
        self.assertIn("could not read file", error_output.getvalue())

    def test_nested_scope_argument_variants(self):
        source = (
            "def outer():\n"
            "    value = 1\n"
            "    def inner(pos, /, regular, *values, keyword, **options):\n"
            "        return pos, regular, value, keyword\n"
        )
        findings = analyze_source(source)
        self.assertFalse(any(
            item.rule_id == "CG005" and "value" in item.message
            for item in findings
        ))

    def test_lambda_argument_shadowing(self):
        source = "def outer():\n    value = 1\n    callback = lambda value=value: value\n"
        findings = analyze_source(source)
        self.assertFalse(any(
            item.rule_id == "CG005" and "value" in item.message
            for item in findings
        ))

    def test_nested_scope_bindings_are_not_outer_loads(self):
        source = (
            "def outer():\n"
            "    value = 1\n"
            "    def inner():\n"
            "        import os\n"
            "        from pathlib import Path\n"
            "        def child(): pass\n"
            "        async def async_child(): pass\n"
            "        class Child: pass\n"
            "        global exported\n"
            "        nonlocal value\n"
            "        return value\n"
        )
        findings = analyze_source(source)
        self.assertFalse(any(item.rule_id == "CG005" for item in findings))

    def test_nested_async_function_argument_and_closure(self):
        source = (
            "def outer():\n"
            "    value = 1\n"
            "    async def inner(argument):\n"
            "        return value + argument\n"
        )
        findings = analyze_source(source)
        self.assertFalse(any(item.rule_id == "CG005" for item in findings))

    def test_nested_async_function_local(self):
        source = "def outer():\n    async def inner():\n        unused = 1\n"
        findings = analyze_source(source)
        self.assertTrue(any(item.rule_id == "CG005" for item in findings))

    def test_nested_lambda_local_load(self):
        source = "def outer():\n    value = 1\n    callback = lambda: (lambda nested: value)(0)\n"
        findings = analyze_source(source)
        self.assertFalse(any(
            item.rule_id == "CG005" and "value" in item.message
            for item in findings
        ))

    def test_import_exports_tuple_and_set_forms(self):
        source = (
            "from pathlib import Path\n"
            "from os import name\n"
            "__all__ = ('Path', 'name')\n"
            "__all__ |= {'extra'}\n"
        )
        findings = analyze_source(source)
        self.assertFalse(any(item.rule_id == "CG003" for item in findings))

    def test_importlib_dynamic_context(self):
        source = "import importlib\nmodule = importlib.import_module('package')\n"
        findings = analyze_source(source)
        self.assertFalse(any(item.rule_id == "CG003" for item in findings))

    def test_eval_dynamic_context(self):
        source = "from pathlib import Path\neval('Path')\n"
        findings = analyze_source(source)
        self.assertFalse(any(item.rule_id == "CG003" for item in findings))


if __name__ == "__main__":
    unittest.main()