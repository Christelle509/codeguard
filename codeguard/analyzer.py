"""AST-based static analysis. Analyzed source code is never executed."""
from __future__ import annotations

import ast
from dataclasses import asdict, dataclass
from pathlib import Path


@dataclass(frozen=True)
class Finding:
    rule_id: str
    severity: str
    message: str
    line: int

    def to_dict(self):
        return asdict(self)


class _Visitor(ast.NodeVisitor):
    def __init__(self):
        self.findings = []
        self.imports = []
        self.loaded_names = set()
        self.scopes = [set()]

    def visit_Import(self, node):
        for alias in node.names:
            self.imports.append((alias.asname or alias.name.split(".")[0], node.lineno))

    def visit_ImportFrom(self, node):
        for alias in node.names:
            if alias.name != "*":
                self.imports.append((alias.asname or alias.name, node.lineno))

    def visit_Name(self, node):
        if isinstance(node.ctx, ast.Load):
            self.loaded_names.add(node.id)

    def visit_FunctionDef(self, node):
        self._visit_function(node)

    def visit_AsyncFunctionDef(self, node):
        self._visit_function(node)

    def _visit_function(self, node):
        if node.name in self.scopes[-1]:
            self.findings.append(Finding("CG006", "warning",
                f"Duplicate function definition '{node.name}'.", node.lineno))
        self.scopes[-1].add(node.name)

        end_line = getattr(node, "end_lineno", node.lineno)
        if end_line - node.lineno + 1 > 50:
            self.findings.append(Finding("CG004", "warning",
                f"Function '{node.name}' exceeds 50 lines.", node.lineno))

        args = {arg.arg for arg in (
            list(node.args.posonlyargs) + list(node.args.args) + list(node.args.kwonlyargs)
        )}
        if node.args.vararg:
            args.add(node.args.vararg.arg)
        if node.args.kwarg:
            args.add(node.args.kwarg.arg)

        stores, loads = set(), set()

        class LocalVisitor(ast.NodeVisitor):
            def visit_FunctionDef(self, child):
                if child is node:
                    for item in child.body:
                        self.visit(item)
            def visit_AsyncFunctionDef(self, child):
                if child is node:
                    for item in child.body:
                        self.visit(item)
            def visit_Lambda(self, child):
                return
            def visit_Name(self, child):
                if isinstance(child.ctx, ast.Store):
                    stores.add(child.id)
                elif isinstance(child.ctx, ast.Load):
                    loads.add(child.id)

        local_visitor = LocalVisitor()
        for item in node.body:
            local_visitor.visit(item)

        for name in sorted(stores - loads - args):
            if not name.startswith("_"):
                line = next((n.lineno for n in ast.walk(node)
                             if isinstance(n, ast.Name) and n.id == name
                             and isinstance(n.ctx, ast.Store)), node.lineno)
                self.findings.append(Finding("CG005", "warning",
                    f"Local variable '{name}' is assigned but never used.", line))

        self.scopes.append(set())
        for item in node.body:
            self.visit(item)
        self.scopes.pop()

    def visit_ClassDef(self, node):
        self.scopes.append(set())
        for item in node.body:
            self.visit(item)
        self.scopes.pop()


def analyze_source(source: str, max_line_length: int = 88,
                   max_function_lines: int = 50) -> list[Finding]:
    """Return static-analysis findings ordered by source line."""
    try:
        tree = ast.parse(source)
    except SyntaxError as exc:
        return [Finding("CG001", "error", f"Syntax error: {exc.msg}.", exc.lineno or 1)]

    visitor = _Visitor()
    visitor.visit(tree)

    for number, line in enumerate(source.splitlines(), start=1):
        if len(line) > max_line_length:
            visitor.findings.append(Finding("CG002", "warning",
                f"Line exceeds {max_line_length} characters.", number))

    for name, line in visitor.imports:
        if name not in visitor.loaded_names:
            visitor.findings.append(Finding("CG003", "warning",
                f"Imported name '{name}' may be unused.", line))

    if max_function_lines != 50:
        visitor.findings = [f for f in visitor.findings if f.rule_id != "CG004"]
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                end_line = getattr(node, "end_lineno", node.lineno)
                if end_line - node.lineno + 1 > max_function_lines:
                    visitor.findings.append(Finding("CG004", "warning",
                        f"Function '{node.name}' exceeds {max_function_lines} lines.",
                        node.lineno))

    return sorted(visitor.findings, key=lambda f: (f.line, f.rule_id))


def analyze_file(path: str | Path, **kwargs) -> dict:
    """Analyze a UTF-8 Python file and return a JSON-serializable report."""
    file_path = Path(path)
    findings = analyze_source(file_path.read_text(encoding="utf-8"), **kwargs)
    return {
        "file": str(file_path),
        "findings": [finding.to_dict() for finding in findings],
        "total_findings": len(findings),
    }