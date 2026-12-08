"""AST-based static analysis for Python source code.

The analyzer never executes analyzed source code.
"""
from __future__ import annotations

import ast
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class Finding:
    """A single static-analysis finding."""

    rule_id: str
    severity: str
    message: str
    line: int

    def to_dict(self) -> dict[str, str | int]:
        """Return a JSON-serializable representation of this finding."""
        return asdict(self)


def _argument_names(node: ast.FunctionDef | ast.AsyncFunctionDef | ast.Lambda) -> set[str]:
    """Return names introduced as arguments by a function or lambda."""
    arguments = {
        argument.arg
        for argument in (
            list(node.args.posonlyargs)
            + list(node.args.args)
            + list(node.args.kwonlyargs)
        )
    }
    if node.args.vararg:
        arguments.add(node.args.vararg.arg)
    if node.args.kwarg:
        arguments.add(node.args.kwarg.arg)
    return arguments


class _Visitor(ast.NodeVisitor):
    """Collect imports, local scopes, and findings from an AST."""

    def __init__(self, max_function_lines: int) -> None:
        self.findings: list[Finding] = []
        self.imports: list[tuple[str, int]] = []
        self.loaded_names: set[str] = set()
        self.exported_names: set[str] = set()
        self.dynamic_import_context: bool = False
        self.scopes: list[set[str]] = [set()]
        self.max_function_lines = max_function_lines

    def visit_Import(self, node: ast.Import) -> None:
        for alias in node.names:
            imported_name = alias.asname or alias.name.split(".")[0]
            self.imports.append((imported_name, node.lineno))
            if alias.name == "importlib":
                self.loaded_names.add(imported_name)

    def visit_ImportFrom(self, node: ast.ImportFrom) -> None:
        for alias in node.names:
            if alias.name != "*":
                imported_name = alias.asname or alias.name
                self.imports.append((imported_name, node.lineno))

    def visit_Name(self, node: ast.Name) -> None:
        if isinstance(node.ctx, ast.Load):
            self.loaded_names.add(node.id)
            if node.id in {"exec", "eval", "globals", "locals", "vars", "__import__", "importlib"}:
                self.dynamic_import_context = True

    def visit_Assign(self, node: ast.Assign) -> None:
        for target in node.targets:
            if (
                isinstance(target, ast.Name)
                and target.id == "__all__"
                and isinstance(node.value, (ast.List, ast.Tuple, ast.Set))
            ):
                self.exported_names.update(
                    element.value
                    for element in node.value.elts
                    if isinstance(element, ast.Constant) and isinstance(element.value, str)
                )

    def visit_AugAssign(self, node: ast.AugAssign) -> None:
        if isinstance(node.target, ast.Name) and node.target.id == "__all__":
            self.dynamic_import_context = True

    def visit_Call(self, node: ast.Call) -> None:
        if (
            isinstance(node.func, ast.Attribute)
            and isinstance(node.func.value, ast.Name)
            and node.func.value.id == "importlib"
        ):
            self.dynamic_import_context = True
        self.generic_visit(node)

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        self._visit_function(node)

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
        self._visit_function(node)

    def _visit_function(self, node: ast.FunctionDef | ast.AsyncFunctionDef) -> None:
        self._check_duplicate_name(node)
        self._check_function_length(node)
        self._check_unused_local_variables(node)

        self.scopes.append(set())
        for statement in node.body:
            self.visit(statement)
        self.scopes.pop()

    def _check_duplicate_name(self, node: ast.FunctionDef | ast.AsyncFunctionDef) -> None:
        if node.name in self.scopes[-1]:
            self.findings.append(Finding(
                "CG006",
                "warning",
                f"Duplicate function definition '{node.name}'.",
                node.lineno,
            ))
        self.scopes[-1].add(node.name)

    def _check_function_length(self, node: ast.FunctionDef | ast.AsyncFunctionDef) -> None:
        end_line = getattr(node, "end_lineno", None) or node.lineno
        function_length = end_line - node.lineno + 1
        if function_length > self.max_function_lines:
            self.findings.append(Finding(
                "CG004",
                "warning",
                f"Function '{node.name}' exceeds {self.max_function_lines} lines.",
                node.lineno,
            ))

    def _check_unused_local_variables(
        self,
        node: ast.FunctionDef | ast.AsyncFunctionDef,
    ) -> None:
        arguments = _argument_names(node)
        stored_names = {
            child.id
            for child in ast.walk(node)
            if isinstance(child, ast.Name)
            and isinstance(child.ctx, ast.Store)
        }
        loaded_names = {
            child.id
            for child in ast.walk(node)
            if isinstance(child, ast.Name)
            and isinstance(child.ctx, ast.Load)
        }

        unused_names = stored_names - loaded_names - arguments
        for name in sorted(unused_names):
            if name.startswith("_"):
                continue
            line_number = next(
                (
                    child.lineno
                    for child in ast.walk(node)
                    if isinstance(child, ast.Name)
                    and child.id == name
                    and isinstance(child.ctx, ast.Store)
                ),
                node.lineno,
            )
            self.findings.append(Finding(
                "CG005",
                "warning",
                f"Local variable '{name}' is assigned but never used.",
                line_number,
            ))

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        self.scopes.append(set())
        for statement in node.body:
            self.visit(statement)
        self.scopes.pop()


def _validate_positive_limit(name: str, value: int) -> None:
    """Validate that a configurable line or function limit is positive."""
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{name} must be an integer")
    if value <= 0:
        raise ValueError(f"{name} must be greater than zero")


def analyze_source(
    source: str,
    max_line_length: int = 88,
    max_function_lines: int = 50,
) -> list[Finding]:
    """Analyze Python source and return findings ordered by line and rule."""
    if not isinstance(source, str):
        raise TypeError("source must be a string")
    _validate_positive_limit("max_line_length", max_line_length)
    _validate_positive_limit("max_function_lines", max_function_lines)

    try:
        tree = ast.parse(source)
    except SyntaxError as error:
        return [Finding(
            "CG001",
            "error",
            f"Syntax error: {error.msg}.",
            error.lineno or 1,
        )]

    visitor = _Visitor(max_function_lines=max_function_lines)
    visitor.visit(tree)

    for line_number, line in enumerate(source.splitlines(), start=1):
        if len(line) > max_line_length:
            visitor.findings.append(Finding(
                "CG002",
                "warning",
                f"Line exceeds {max_line_length} characters.",
                line_number,
            ))

    for imported_name, line_number in visitor.imports:
        if (
            imported_name not in visitor.loaded_names
            and imported_name not in visitor.exported_names
            and not visitor.dynamic_import_context
        ):
            visitor.findings.append(Finding(
                "CG003",
                "warning",
                f"Imported name '{imported_name}' may be unused.",
                line_number,
            ))

    return sorted(visitor.findings, key=lambda finding: (finding.line, finding.rule_id))


def analyze_file(
    path: str | Path,
    max_line_length: int = 88,
    max_function_lines: int = 50,
) -> dict[str, Any]:
    """Read a UTF-8 Python file and return a JSON-serializable analysis report."""
    if not isinstance(path, (str, Path)):
        raise TypeError("path must be a string or pathlib.Path")

    file_path = Path(path)
    if file_path.is_dir():
        raise IsADirectoryError(f"Path is a directory: {file_path}")
    source = file_path.read_text(encoding="utf-8")
    findings = analyze_source(
        source,
        max_line_length=max_line_length,
        max_function_lines=max_function_lines,
    )
    return {
        "file": str(file_path),
        "findings": [finding.to_dict() for finding in findings],
        "total_findings": len(findings),
    }