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

## Development

Install development tools:

```powershell
python -m pip install -e ".[dev]"
```

Run the complete quality workflow:

```powershell
python -m unittest discover -s tests -v
python -m ruff check .
python -m mypy codeguard
python -m coverage erase
python -m coverage run -m unittest discover -s tests -v
python -m coverage report -m
```

## Limitations

CodeGuard is an educational portfolio project, not a replacement for Ruff, Pylint, mypy, Bandit, or a professional security audit.

- CG003 and CG005 are heuristic AST-based checks and may miss or misclassify dynamic, reflection-heavy, or `exec`/`eval`-based usage.
- CG005 handles direct nested closures and lambdas but does not perform full data-flow analysis across conditional branches.
- CG004 uses function end-line metadata and therefore includes the complete AST source range, excluding decorators.
- CG006 detects duplicate names in the visited lexical scope and does not model conditional or polymorphic overload semantics.
- CodeGuard does not execute source code, perform security analysis, infer runtime types, or replace a full static-analysis suite.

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
