# CodeGuard

CodeGuard is a lightweight Python static analyzer. It parses source code with Python's `ast` module and **does not execute the analyzed program**.

## Features

- **CG001** — Python syntax errors.
- **CG002** — Lines longer than the configured limit.
- **CG003** — Imports that appear unused.
- **CG004** — Functions longer than the configured limit.
- **CG005** — Local variables assigned but never read.
- **CG006** — Duplicate function definitions in the same scope.
- Human-readable and JSON reports.
- Automated tests through GitHub Actions.

## Requirements

Python 3.10 or newer.

## Install

Run these commands from the project directory:

```powershell
python -m pip install -e .
```

## Use

```powershell
python -m codeguard.cli sample.py
python -m codeguard.cli sample.py --json
python -m codeguard.cli sample.py --max-line-length 100 --max-function-lines 40
```

After installation, the `codeguard sample.py` command is also available.

## Run tests

```powershell
python -m unittest discover -s tests -v
```

## Limitations

CodeGuard is an educational portfolio project, not a replacement for Ruff, Pylint, mypy, Bandit, or a professional security audit. Unused-name checks are heuristic and can produce false positives in dynamic or reflection-heavy programs.

## Structure

```text
codeguard/
├── codeguard/
│   ├── __init__.py
│   ├── analyzer.py
│   └── cli.py
├── tests/
│   └── test_analyzer.py
├── .github/workflows/tests.yml
├── .gitignore
├── LICENSE
├── pyproject.toml
└── README.md
```
