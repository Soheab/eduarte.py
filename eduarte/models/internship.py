from __future__ import annotations

import datetime as dt

import msgspec

__all__ = ("LogbookDay", "LogbookWeek", "Placement", "PlacementInfo")


class Placement(msgspec.Struct, frozen=True, kw_only=True):
    """An internship placement. (*stage, BPV*)

    Attributes
    ----------
    id: :class:`str`
        The placement's ID.
    company: :class:`str`
        The company. (*bedrijf*)
    status: :class:`str` | :data:`None`
        The status, such as ``Actief`` (active) or ``Afgerond`` (finished).
    qualification: :class:`str` | :data:`None`
        What the placement counts towards, with its hours, such as ``Kwalificatie (400 uur)``.
    hours: :class:`int` | :data:`None`
        The expected hours.
    start: :class:`datetime.date` | :data:`None`
        When the placement starts.
    end: :class:`datetime.date` | :data:`None`
        When it ends, if known.
    school_supervisor: :class:`str` | :data:`None`
        The school's supervisor. (*onderwijsbegeleider*)
    workplace_supervisor: :class:`str` | :data:`None`
        The supervisor at the company. (*praktijkbegeleider*)
    """

    id: str
    company: str
    status: str | None
    qualification: str | None
    hours: int | None
    start: dt.date | None
    end: dt.date | None
    school_supervisor: str | None
    workplace_supervisor: str | None

    @property
    def is_active(self) -> bool:
        """Whether the placement is active.

        Returns
        -------
        :class:`bool`
            :data:`True` if the status is ``Actief``.
        """
        return (self.status or "").lower() == "actief"


class PlacementInfo(msgspec.Struct, frozen=True, kw_only=True):
    """The contact details and progress of a placement. (*info*)

    Attributes
    ----------
    sections: dict[:class:`str`, dict[:class:`str`, :class:`str`]]
        Each block on the page by its heading (such as ``Contactinformatie bedrijf``, ``Praktijkbegeleider`` and
        ``Stage-info``), with its fields by their Dutch label.
    expected_hours: :class:`int` | :data:`None`
        The expected hours. (*verwacht aantal uren*)
    approved_hours: :class:`int` | :data:`None`
        The hours approved so far. (*goedgekeurd aantal uren*)
    """

    sections: dict[str, dict[str, str]]
    expected_hours: int | None
    approved_hours: int | None


class LogbookDay(msgspec.Struct, frozen=True, kw_only=True):
    """One day in the internship logbook. (*logboek*)

    Attributes
    ----------
    weekday: :class:`str`
        The day of the week, such as ``ma``.
    date: :class:`datetime.date` | :data:`None`
        The date, worked out from the week's heading.
    hours: :class:`str` | :data:`None`
        The hours logged, such as ``7u``.
    status: :class:`str` | :data:`None`
        Whether the log was approved, such as ``Akkoord``.
    mood: :class:`str` | :data:`None`
        The mood picked for the day, such as ``happy``.
    text: :class:`str` | :data:`None`
        What was written for the day.
    """

    weekday: str
    date: dt.date | None
    hours: str | None
    status: str | None
    mood: str | None
    text: str | None

    @property
    def is_empty(self) -> bool:
        """Whether nothing was logged on this day.

        Returns
        -------
        :class:`bool`
            :data:`True` if the day has no hours, status or text.
        """
        return not (self.hours or self.status or self.text)


class LogbookWeek(msgspec.Struct, frozen=True, kw_only=True):
    """One week in the internship logbook.

    Attributes
    ----------
    title: :class:`str`
        The heading, such as ``9 november - 15 november / Week 46``.
    week_number: :class:`int` | :data:`None`
        The ISO week number.
    start: :class:`datetime.date` | :data:`None`
        The first day of the week.
    days: list[:class:`LogbookDay`]
        The days of the week.
    """

    title: str
    week_number: int | None
    start: dt.date | None
    days: list[LogbookDay]
