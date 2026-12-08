import argparse
import json
import sys

from codeguard.analyzer import analyze_file


def main():
    parser = argparse.ArgumentParser(
        description="CodeGuard - A lightweight Python code quality analyzer."
    )

    parser.add_argument(
        "file",
        help="Path to the Python file to analyze.",
    )

    args = parser.parse_args()

    try:
        report = analyze_file(args.file)

    except FileNotFoundError:
        print(f"Error: File not found: {args.file}", file=sys.stderr)
        return 2

    except UnicodeDecodeError:
        print(f"Error: File is not valid UTF-8: {args.file}", file=sys.stderr)
        return 2

    print(json.dumps(report, indent=4))

    has_errors = any(
        finding["severity"] == "error"
        for finding in report["findings"]
    )

    return 1 if has_errors else 0


if __name__ == "__main__":
    sys.exit(main())