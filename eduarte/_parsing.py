from __future__ import annotations

import datetime as dt
import re
from decimal import Decimal, InvalidOperation
from typing import TYPE_CHECKING, Final

if TYPE_CHECKING:
    from selectolax.lexbor import LexborNode as Node

MONTHS: Final = {
    "jan": 1, "januari": 1, "feb": 2, "februari": 2, "mrt": 3, "maart": 3, "apr": 4, "april": 4, "mei": 5,
    "jun": 6, "juni": 6, "jul": 7, "juli": 7, "aug": 8, "augustus": 8, "sep": 9, "sept": 9, "september": 9,
    "okt": 10, "oktober": 10, "nov": 11, "november": 11, "dec": 12, "december": 12,
}  # fmt: skip
WEEKDAYS: Final = ("ma", "di", "wo", "do", "vr", "za", "zo")

_SPACE_RE: Final = re.compile(r"\s+")
_NUMERIC_DATE_RE: Final = re.compile(r"(\d{1,2})-(\d{1,2})-(\d{4})")
_WORD_DATE_RE: Final = re.compile(r"(\d{1,2})\s+([a-z]+)\.?(?:\s+(\d{4}))?", re.IGNORECASE)
_TIME_RE: Final = re.compile(r"(\d{1,2})[:.](\d{2})")
_NUMBER_RE: Final = re.compile(r"-?\d+(?:[.,]\d+)?")


def clean(text: str | None) -> str:
    """Collapse whitespace (including non-breaking spaces) and strip."""
    if not text:
        return ""
    return _SPACE_RE.sub(" ", text.replace("\xa0", " ")).strip()


def text(node: Node | None, *, separator: str = " ") -> str:
    """The cleaned text of a node, or an empty string."""
    if node is None:
        return ""
    return clean(node.text(deep=True, separator=separator))


def lines(node: Node | None) -> list[str]:
    """The text of a node split on ``<br>`` and block boundaries."""
    if node is None:
        return []
    html = node.html or ""
    html = re.sub(r"<br\s*/?>|</(?:p|div|li|h\d)>", "\n", html, flags=re.IGNORECASE)
    from selectolax.lexbor import LexborHTMLParser as HTMLParser  # ruff: ignore[import-outside-top-level]

    raw = HTMLParser(f"<div>{html}</div>").body
    content = raw.text(deep=True, separator="") if raw is not None else ""
    return [line for line in (clean(part) for part in content.split("\n")) if line]


def optional(value: str) -> str | None:
    """Return :data:`None` for an empty string."""
    return value or None


def parse_date(value: str | None, *, default_year: int | None = None) -> dt.date | None:
    """Parse a Dutch date such as ``13-11-2026``, ``12 april 2024``, ``ma 9 nov`` or ``Donderdag 2 juli``.

    Dates without a year use ``default_year``, or the year that puts the date closest to today.
    """
    if not value:
        return None
    if match := _NUMERIC_DATE_RE.search(value):
        day, month, year = (int(part) for part in match.groups())
        return _safe_date(year, month, day)
    for match in _WORD_DATE_RE.finditer(value):
        month = MONTHS.get(match[2].lower())
        if month is None:
            continue
        day = int(match[1])
        if match[3]:
            return _safe_date(int(match[3]), month, day)
        if default_year is not None:
            return _safe_date(default_year, month, day)
        today = dt.date.today()
        candidates = [d for d in (_safe_date(today.year + offset, month, day) for offset in (-1, 0, 1)) if d]
        return min(candidates, key=lambda d: abs((d - today).days), default=None)
    return None


def _safe_date(year: int, month: int, day: int) -> dt.date | None:
    try:
        return dt.date(year, month, day)
    except ValueError:
        return None


def parse_times(value: str | None) -> tuple[dt.time | None, dt.time | None]:
    """Parse ``8:30 - 17:00`` into a start and end time."""
    found = [dt.time(int(h) % 24, int(m)) for h, m in _TIME_RE.findall(value or "")]
    start = found[0] if found else None
    end = found[1] if len(found) > 1 else None
    return start, end


def parse_time(value: str | None) -> dt.time | None:
    """Parse ``8:30`` into a time."""
    return parse_times(value)[0]


def parse_decimal(value: str | None) -> Decimal | None:
    """Parse a Dutch number such as ``7,3`` or ``10.0``."""
    if not value:
        return None
    match = _NUMBER_RE.search(value)
    if match is None:
        return None
    try:
        return Decimal(match[0].replace(",", "."))
    except InvalidOperation:
        return None


def parse_int(value: str | None) -> int | None:
    """Parse the first whole number in a string."""
    number = parse_decimal(value)
    return int(number) if number is not None else None


def format_date(value: dt.date) -> str:
    """Format a date the way the portal's date fields expect, ``dd-MM-yyyy``."""
    return value.strftime("%d-%m-%Y")


def definition_list(node: Node | None) -> list[tuple[str, Node]]:
    """Pair each ``<dt>`` in a ``<dl>`` with the ``<dd>`` elements that follow it."""
    if node is None:
        return []
    pairs: list[tuple[str, Node]] = []
    label = ""
    child = node.child
    while child is not None:
        if child.tag == "dt":
            label = text(child)
        elif child.tag == "dd":
            pairs.append((label, child))
        child = child.next
    return pairs


def definition_dict(node: Node | None) -> dict[str, str]:
    """Like :func:`definition_list`, with each value as text. Repeated labels keep their first value."""
    result: dict[str, str] = {}
    for label, value in definition_list(node):
        result.setdefault(label, "\n".join(lines(value)))
    return result
