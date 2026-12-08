import ast
from dataclasses import asdict, dataclass


@dataclass
class Finding:
    rule_id: str
    severity: str
    message: str
    line: int


def analyze_source(
    source: str,
    max_line_length: int = 88,
    max_function_lines: int = 50,
) -> list[Finding]:

    findings = []

    # CG001: Detect Python syntax errors
    try:
        tree = ast.parse(source)
    except SyntaxError as error:
        return [
            Finding(
                rule_id="CG001",
                severity="error",
                message=f"Syntax error: {error.msg}",
                line=error.lineno or 1,
            )
        ]

    # CG002: Detect excessively long lines
    for line_number, line in enumerate(source.splitlines(), start=1):
        if len(line) > max_line_length:
            findings.append(
                Finding(
                    rule_id="CG002",
                    severity="warning",
                    message=f"Line exceeds {max_line_length} characters.",
                    line=line_number,
                )
            )

    # CG003: Detect potentially unused imports
    imported_names = []

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                imported_names.append(
                    (alias.asname or alias.name.split(".")[0], node.lineno)
                )

        elif isinstance(node, ast.ImportFrom):
            for alias in node.names:
                if alias.name != "*":
                    imported_names.append(
                        (alias.asname or alias.name, node.lineno)
                    )

    loaded_names = {
        node.id
        for node in ast.walk(tree)
        if isinstance(node, ast.Name)
        and isinstance(node.ctx, ast.Load)
    }

    for name, line_number in imported_names:
        if name not in loaded_names:
            findings.append(
                Finding(
                    rule_id="CG003",
                    severity="warning",
                    message=f"Imported name '{name}' may be unused.",
                    line=line_number,
                )
            )

    # CG004: Detect oversized functions
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            function_length = node.end_lineno - node.lineno + 1

            if function_length > max_function_lines:
                findings.append(
                    Finding(
                        rule_id="CG004",
                        severity="warning",
                        message=(
                            f"Function '{node.name}' contains "
                            f"{function_length} lines."
                        ),
                        line=node.lineno,
                    )
                )

    return sorted(findings, key=lambda finding: finding.line)


def analyze_file(path: str) -> dict:
    with open(path, "r", encoding="utf-8") as file:
        source = file.read()

    findings = analyze_source(source)

    return {
        "file": path,
        "findings": [asdict(finding) for finding in findings],
        "total_findings": len(findings),
    }