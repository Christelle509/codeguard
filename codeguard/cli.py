"""CodeGuard command-line interface."""
import argparse
import json
import sys

from .analyzer import analyze_file


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="codeguard",
        description="Statically analyze Python source without executing it.",
    )
    parser.add_argument("file", help="Python source file to analyze")
    parser.add_argument("--json", action="store_true", help="Print JSON report")
    parser.add_argument("--max-line-length", type=int, default=88)
    parser.add_argument("--max-function-lines", type=int, default=50)
    args = parser.parse_args(argv)

    try:
        report = analyze_file(args.file,
            max_line_length=args.max_line_length,
            max_function_lines=args.max_function_lines)
    except FileNotFoundError:
        print(f"CodeGuard: file not found: {args.file}", file=sys.stderr)
        return 2
    except UnicodeDecodeError:
        print(f"CodeGuard: file is not valid UTF-8: {args.file}", file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(f"CodeGuard report: {report['file']}")
        if not report["findings"]:
            print("No findings.")
        for item in report["findings"]:
            print(f"{item['severity'].upper()} {item['rule_id']} "
                  f"line {item['line']}: {item['message']}")
        print(f"Total findings: {report['total_findings']}")

    return 1 if any(item["severity"] == "error" for item in report["findings"]) else 0


if __name__ == "__main__":
    raise SystemExit(main())