"""Command-line interface for envcheck."""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from collections.abc import Sequence
from pathlib import Path

from . import __version__
from .checker import Report, compare
from .parser import EnvParseError, parse_file

EXIT_OK = 0
EXIT_ISSUES = 1
EXIT_ERROR = 2

_SAFE_VALUE_RE = re.compile(r"^[A-Za-z0-9_./:@+,=\-]*$")


def _can_encode(text: str) -> bool:
    """Whether stdout can print ``text`` (legacy Windows consoles can't print \u2714)."""
    try:
        text.encode(sys.stdout.encoding or "ascii")
    except (UnicodeEncodeError, LookupError):
        return False
    return True


class _Style:
    def __init__(self, enabled: bool) -> None:
        self.enabled = enabled
        self.ok_mark, self.fail_mark = (
            ("\u2714", "\u2718") if _can_encode("\u2714\u2718") else ("OK", "X")
        )

    def _wrap(self, code: str, text: str) -> str:
        return f"\033[{code}m{text}\033[0m" if self.enabled else text

    def red(self, t: str) -> str:
        return self._wrap("31", t)

    def yellow(self, t: str) -> str:
        return self._wrap("33", t)

    def green(self, t: str) -> str:
        return self._wrap("32", t)

    def bold(self, t: str) -> str:
        return self._wrap("1", t)

    def dim(self, t: str) -> str:
        return self._wrap("2", t)


def _use_color(flag: bool | None) -> bool:
    if flag is not None:
        return flag
    if os.environ.get("NO_COLOR"):
        return False
    if os.environ.get("FORCE_COLOR"):
        return True
    return sys.stdout.isatty()


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="envcheck",
        description="Check that your .env file matches .env.example.",
        epilog="Exit codes: 0 = all good, 1 = problems found, 2 = usage or file error.",
    )
    p.add_argument(
        "-e",
        "--env",
        default=".env",
        metavar="PATH",
        help="the env file to check (default: .env)",
    )
    p.add_argument(
        "-t",
        "--example",
        default=".env.example",
        metavar="PATH",
        help="the template file (default: .env.example)",
    )
    p.add_argument(
        "--from-environ",
        action="store_true",
        help="check the current process environment instead of an env file "
        "(useful in CI and containers; implies --allow-extra)",
    )
    p.add_argument(
        "--allow-extra",
        action="store_true",
        help="do not fail on variables that are not in the template",
    )
    p.add_argument(
        "--no-empty",
        action="store_true",
        help="fail if a variable from the template is present but empty",
    )
    p.add_argument(
        "-i",
        "--ignore",
        action="append",
        default=[],
        metavar="KEY",
        help="ignore this variable (can be repeated)",
    )
    p.add_argument(
        "--fix",
        action="store_true",
        help="append missing variables to the env file, using the template's values as defaults",
    )
    p.add_argument(
        "-f",
        "--format",
        choices=("text", "json"),
        default="text",
        help="output format (default: text)",
    )
    p.add_argument(
        "-q",
        "--quiet",
        action="store_true",
        help="print nothing; only set the exit code",
    )
    color = p.add_mutually_exclusive_group()
    color.add_argument(
        "--color", dest="color", action="store_true", default=None, help="force colored output"
    )
    color.add_argument(
        "--no-color",
        dest="color",
        action="store_false",
        help="disable colored output (NO_COLOR is also respected)",
    )
    p.add_argument("-V", "--version", action="version", version=f"%(prog)s {__version__}")
    return p


def _format_value(value: str) -> str:
    if _SAFE_VALUE_RE.match(value):
        return value
    escaped = (
        value.replace("\\", "\\\\")
        .replace('"', '\\"')
        .replace("\n", "\\n")
        .replace("\r", "\\r")
        .replace("\t", "\\t")
    )
    return f'"{escaped}"'


def apply_fix(env_path: Path, missing: list[str], defaults: dict[str, str]) -> None:
    """Append ``missing`` keys to ``env_path``, creating the file if needed."""
    existing = env_path.read_text(encoding="utf-8") if env_path.exists() else ""
    lines = []
    if existing and not existing.endswith("\n"):
        lines.append("")
    lines.append("# Added by envcheck --fix")
    lines.extend(f"{key}={_format_value(defaults.get(key, ''))}" for key in missing)
    with env_path.open("a", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")


def _print_text(report: Report, env_label: str, example_label: str, style: _Style) -> None:
    def section(title: str, keys: Sequence[str], color, hint: str) -> None:
        print(color(style.bold(f"{title} ({len(keys)})")) + style.dim(f"  {hint}"))
        for key in keys:
            print(f"  - {key}")

    if report.missing:
        section("Missing", report.missing, style.red, f"in {example_label}, not in {env_label}")
    if report.extra:
        color = style.yellow if report.allow_extra else style.red
        section("Extra", report.extra, color, f"in {env_label}, not in {example_label}")
    if report.empty:
        color = style.red if report.check_empty else style.yellow
        section("Empty", report.empty, color, f"set but empty in {env_label}")
    for path, keys in report.duplicates.items():
        section("Duplicated", keys, style.yellow, f"defined more than once in {path}")

    if report.ok:
        print(style.green(f"{style.ok_mark} {env_label} matches {example_label}"))
    else:
        print(style.red(f"{style.fail_mark} {env_label} does not match {example_label}"))


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    style = _Style(_use_color(args.color))

    if args.fix and args.from_environ:
        parser.error("--fix cannot be used with --from-environ")

    def fail(message: str) -> int:
        if not args.quiet:
            print(f"envcheck: error: {message}", file=sys.stderr)
        return EXIT_ERROR

    example_path = Path(args.example)
    env_path = Path(args.env)

    try:
        example = parse_file(example_path)
    except FileNotFoundError:
        return fail(f"template file not found: {example_path}")
    except EnvParseError as exc:
        return fail(str(exc))

    duplicates = {str(example_path): example.duplicates}

    if args.from_environ:
        # Only look at the template's keys: the rest of the process
        # environment (PATH, HOME, ...) is not "extra", it's just noise.
        env_values: dict[str, str] = {k: os.environ[k] for k in example.values if k in os.environ}
        env_label = "the environment"
        allow_extra = True
    else:
        env_label = str(env_path)
        allow_extra = args.allow_extra
        try:
            env = parse_file(env_path)
        except FileNotFoundError:
            if not args.fix:
                return fail(f"env file not found: {env_path} (use --fix to create it)")
            env_values = {}
        except EnvParseError as exc:
            return fail(str(exc))
        else:
            env_values = env.values
            duplicates[str(env_path)] = env.duplicates

    def run_compare() -> Report:
        return compare(
            env_values,
            example.values,
            allow_extra=allow_extra,
            check_empty=args.no_empty,
            ignore=args.ignore,
            duplicates=duplicates,
        )

    report = run_compare()

    fixed: list[str] = []
    if args.fix and report.missing:
        fixed = list(report.missing)
        apply_fix(env_path, fixed, example.values)
        env_values = {**env_values, **{k: example.values[k] for k in fixed}}
        report = run_compare()

    if not args.quiet:
        if args.format == "json":
            payload = report.to_dict()
            payload["fixed"] = fixed
            print(json.dumps(payload, indent=2))
        else:
            if fixed:
                print(
                    style.green(f"Added {len(fixed)} variable(s) to {env_path}: ")
                    + ", ".join(fixed)
                )
            _print_text(report, env_label, str(example_path), style)

    return EXIT_OK if report.ok else EXIT_ISSUES


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
