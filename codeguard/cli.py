"""Command-line interface for CodeGuard."""
from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence

from .analyzer import analyze_file


def positive_integer(value: str) -> int:
    """Argparse converter that accepts only positive integer values."""
    try:
        integer_value = int(value)
    except ValueError as error:
        raise argparse.ArgumentTypeError("must be an integer") from error
    if integer_value <= 0:
        raise argparse.ArgumentTypeError("must be greater than zero")
    return integer_value


def build_parser() -> argparse.ArgumentParser:
    """Create the CodeGuard command-line argument parser."""
    parser = argparse.ArgumentParser(
        prog="codeguard",
        description="Statically analyze Python source without executing it.",
    )
    parser.add_argument("file", help="Python source file to analyze")
    parser.add_argument("--json", action="store_true", help="Print JSON report")
    parser.add_argument(
        "--max-line-length",
        type=positive_integer,
        default=88,
        help="Maximum allowed line length (default: 88)",
    )
    parser.add_argument(
        "--max-function-lines",
        type=positive_integer,
        default=50,
        help="Maximum allowed function length (default: 50)",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Run the CLI and return a process-compatible exit status."""
    parser = build_parser()
    arguments = parser.parse_args(argv)

    try:
        report = analyze_file(
            arguments.file,
            max_line_length=arguments.max_line_length,
            max_function_lines=arguments.max_function_lines,
        )
    except FileNotFoundError:
        print(f"CodeGuard: file not found: {arguments.file}", file=sys.stderr)
        return 2
    except IsADirectoryError:
        print(f"CodeGuard: path is a directory: {arguments.file}", file=sys.stderr)
        return 2
    except PermissionError:
        print(f"CodeGuard: permission denied: {arguments.file}", file=sys.stderr)
        return 2
    except UnicodeDecodeError:
        print(
            f"CodeGuard: file is not valid UTF-8: {arguments.file}",
            file=sys.stderr,
        )
        return 2
    except OSError as error:
        print(f"CodeGuard: could not read file: {error}", file=sys.stderr)
        return 2

    if arguments.json:
        print(json.dumps(report, indent=2))
    else:
        print(f"CodeGuard report: {report['file']}")
        if not report["findings"]:
            print("No findings.")
        for finding in report["findings"]:
            print(
                f"{finding['severity'].upper()} {finding['rule_id']} "
                f"line {finding['line']}: {finding['message']}"
            )
        print(f"Total findings: {report['total_findings']}")

    has_error = any(
        finding["severity"] == "error"
        for finding in report["findings"]
    )
    return 1 if has_error else 0


if __name__ == "__main__":
    raise SystemExit(main())