"""Compare a set of environment variables against a template."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field


@dataclass
class Report:
    """The result of comparing an env against its template.

    Only variable *names* are stored here, never values, so a report can be
    printed or logged without leaking secrets.
    """

    missing: list[str] = field(default_factory=list)
    extra: list[str] = field(default_factory=list)
    empty: list[str] = field(default_factory=list)
    duplicates: dict[str, list[str]] = field(default_factory=dict)
    allow_extra: bool = False
    check_empty: bool = False

    @property
    def ok(self) -> bool:
        if self.missing:
            return False
        if self.extra and not self.allow_extra:
            return False
        if self.empty and self.check_empty:
            return False
        return True

    def to_dict(self) -> dict:
        return {
            "ok": self.ok,
            "missing": self.missing,
            "extra": self.extra,
            "empty": self.empty,
            "duplicates": self.duplicates,
        }


def compare(
    env: Mapping[str, str],
    example: Mapping[str, str],
    *,
    allow_extra: bool = False,
    check_empty: bool = False,
    ignore: Iterable[str] | None = None,
    duplicates: dict[str, list[str]] | None = None,
) -> Report:
    """Compare ``env`` (the real values) with ``example`` (the template).

    * ``missing``: keys in the template that are not set in ``env``.
    * ``extra``: keys in ``env`` that the template does not mention.
    * ``empty``: template keys that are present in ``env`` but empty.
    """
    ignored = set(ignore or ())

    missing = [k for k in example if k not in env and k not in ignored]
    extra = sorted(k for k in env if k not in example and k not in ignored)
    empty = [k for k in example if k in env and k not in ignored and not env[k].strip()]

    return Report(
        missing=missing,
        extra=extra,
        empty=empty,
        duplicates={k: v for k, v in (duplicates or {}).items() if v},
        allow_extra=allow_extra,
        check_empty=check_empty,
    )
