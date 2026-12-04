"""A small, dependency-free parser for ``.env`` files.

Supported syntax::

    # full-line comments
    KEY=value
    export KEY=value          # ``export`` prefix is allowed
    KEY="quoted value"        # double quotes (supports \\n, \\t, \\", \\\\ escapes)
    KEY='literal value'       # single quotes (no escapes)
    KEY=value # inline comment (only after whitespace, unquoted values)
    KEY=                      # empty value
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

_KEY_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_.\-]*$")
_DOUBLE_QUOTE_ESCAPES = {"n": "\n", "t": "\t", "r": "\r", '"': '"', "\\": "\\"}


class EnvParseError(ValueError):
    """Raised when a line of a ``.env`` file cannot be parsed."""

    def __init__(self, message: str, path: str, line_no: int) -> None:
        self.path = path
        self.line_no = line_no
        super().__init__(f"{path}:{line_no}: {message}")


@dataclass
class EnvFile:
    """The parsed contents of a ``.env`` file."""

    path: str
    values: dict[str, str]
    duplicates: list[str]

    @property
    def keys(self) -> list[str]:
        return list(self.values)


def _unquote_double(raw: str) -> str:
    out = []
    i = 0
    while i < len(raw):
        ch = raw[i]
        if ch == "\\" and i + 1 < len(raw) and raw[i + 1] in _DOUBLE_QUOTE_ESCAPES:
            out.append(_DOUBLE_QUOTE_ESCAPES[raw[i + 1]])
            i += 2
        else:
            out.append(ch)
            i += 1
    return "".join(out)


def _parse_value(raw: str, path: str, line_no: int) -> str:
    raw = raw.strip()
    if not raw:
        return ""

    quote = raw[0]
    if quote in ("'", '"'):
        # Find the closing quote, skipping escaped quotes inside double quotes.
        i = 1
        while i < len(raw):
            if quote == '"' and raw[i] == "\\":
                i += 2
                continue
            if raw[i] == quote:
                break
            i += 1
        else:
            raise EnvParseError(f"unterminated {quote} quote", path, line_no)

        inner, rest = raw[1:i], raw[i + 1 :].strip()
        if rest and not rest.startswith("#"):
            raise EnvParseError("unexpected text after closing quote", path, line_no)
        return _unquote_double(inner) if quote == '"' else inner

    # Unquoted: strip an inline comment that starts after whitespace.
    match = re.search(r"\s#", raw)
    if match:
        raw = raw[: match.start()]
    return raw.strip()


def parse_string(text: str, path: str = "<string>") -> EnvFile:
    """Parse the text of a ``.env`` file."""
    values: dict[str, str] = {}
    duplicates: list[str] = []

    for line_no, line in enumerate(text.splitlines(), start=1):
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue

        if stripped.startswith("export ") or stripped.startswith("export\t"):
            stripped = stripped[len("export") :].lstrip()

        if "=" not in stripped:
            raise EnvParseError(f"expected KEY=VALUE, got {stripped!r}", path, line_no)

        key, raw_value = stripped.split("=", 1)
        key = key.strip()
        if not _KEY_RE.match(key):
            raise EnvParseError(f"invalid variable name {key!r}", path, line_no)

        if key in values and key not in duplicates:
            duplicates.append(key)
        values[key] = _parse_value(raw_value, path, line_no)

    return EnvFile(path=path, values=values, duplicates=duplicates)


def parse_file(path: str | Path) -> EnvFile:
    """Read and parse a ``.env`` file from disk."""
    path = Path(path)
    text = path.read_text(encoding="utf-8-sig")  # tolerate a UTF-8 BOM
    return parse_string(text, path=str(path))
