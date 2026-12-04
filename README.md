# envcheck

[![CI](https://github.com/Huanca2/envcheck/actions/workflows/ci.yml/badge.svg)](https://github.com/Huanca2/envcheck/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.9%2B-blue)
![Dependencies](https://img.shields.io/badge/dependencies-0-brightgreen)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

**Check that your `.env` matches `.env.example`, before it bites you in production.**

Someone adds a new variable to `.env.example`, you pull, the app crashes with a cryptic `KeyError`.
`envcheck` catches that in one command, in your terminal, in a pre-commit hook or in CI.

```text
$ envcheck
Missing (2)  in .env.example, not in .env
  - STRIPE_API_KEY
  - REDIS_URL
Extra (1)  in .env, not in .env.example
  - OLD_FEATURE_FLAG
✘ .env does not match .env.example
```

- **Zero dependencies.** Pure Python standard library.
- **Never prints your values.** Only variable *names* appear in the output, so it's safe in CI logs.
- **CI-friendly.** Clear exit codes, JSON output, `NO_COLOR` support.
- **Can fix things for you.** `--fix` appends the missing variables with the template's defaults.

## Install

```bash
pip install envcheck
```

Or straight from GitHub:

```bash
pip install git+https://github.com/Huanca2/envcheck.git
```

## Usage

```bash
envcheck                               # compare .env with .env.example
envcheck -e .env.local -t .env.sample  # custom paths
envcheck --fix                         # add missing variables to .env
envcheck --allow-extra                 # don't fail on variables not in the template
envcheck --no-empty                    # fail if a required variable is empty
envcheck -i SENTRY_DSN -i DEBUG        # ignore some variables
envcheck --from-environ                # check the real process environment (CI, Docker)
envcheck --format json                 # machine-readable output
envcheck --quiet                       # no output, just the exit code
```

| Exit code | Meaning |
|-----------|---------|
| `0` | Everything matches |
| `1` | Missing / extra / empty variables found |
| `2` | Usage error, file not found or file could not be parsed |

### Supported `.env` syntax

```bash
# comments and blank lines
PLAIN=value
export WITH_EXPORT=value
DOUBLE="supports \"escapes\" and \n newlines"
SINGLE='taken literally, # not a comment'
INLINE=value  # a comment after whitespace
COLOR=#ff0000 # a # without a space before it is part of the value
EMPTY=
```

Variables defined twice are reported as **Duplicated** (a warning, not a failure).

## Use it in CI

### GitHub Actions

```yaml
- run: pip install envcheck
- run: envcheck --from-environ --no-empty
  env:
    DATABASE_URL: ${{ secrets.DATABASE_URL }}
    SECRET_KEY: ${{ secrets.SECRET_KEY }}
```

### pre-commit

```yaml
# .pre-commit-config.yaml
repos:
  - repo: https://github.com/Huanca2/envcheck
    rev: v0.1.0
    hooks:
      - id: envcheck
        args: [--allow-extra]
```

### As a library

```python
from envcheck import compare, parse_file

report = compare(parse_file(".env").values, parse_file(".env.example").values)
if not report.ok:
    print("Missing:", report.missing)
```

## Development

```bash
git clone https://github.com/Huanca2/envcheck.git
cd envcheck
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
pytest
ruff check . && ruff format --check .
```

Contributions are welcome! Open an issue or a pull request.

## License

[MIT](LICENSE)
