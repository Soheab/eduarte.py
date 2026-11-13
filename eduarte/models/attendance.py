from __future__ import annotations

import datetime as dt
from decimal import Decimal

import msgspec

__all__ = ("AbsenceSummary", "AttendanceOverview", "AttendanceRecord", "AttendanceRecordDetails", "AttendanceTotal")


class AttendanceTotal(msgspec.Struct, frozen=True, kw_only=True):
    """The total for one kind of attendance in a period.

    Attributes
    ----------
    category: :class:`str`
        The kind, such as ``Aanwezig`` (present), ``Geoorloofd afwezig`` (authorised absence), ``Ongeoorloofd
        afwezig`` (unauthorised absence) or ``Niet geregistreerd`` (not registered).
    lesson_hours: :class:`decimal.Decimal` | :data:`None`
        The number of lesson periods. (*aantal lesuren*)
    hours: :class:`decimal.Decimal` | :data:`None`
        The number of clock hours. (*aantal uren*)
    """

    category: str
    lesson_hours: Decimal | None
    hours: Decimal | None


class AttendanceRecord(msgspec.Struct, frozen=True, kw_only=True):
    """The attendance registered for one lesson period.

    Attributes
    ----------
    date: :class:`datetime.date` | :data:`None`
        The day.
    lesson_hour: :class:`int` | :data:`None`
        The lesson period. (*lesuur*)
    status: :class:`str`
        What was registered, such as ``Aanwezig`` (present). (*waarneming*)
    start: :class:`datetime.time` | :data:`None`
        When the appointment starts.
    end: :class:`datetime.time` | :data:`None`
        When the appointment ends.
    description: :class:`str`
        The appointment and teacher, as written on the page.
    reported: :class:`str` | :data:`None`
        A note about a reported absence, if any. (*gemeld*)
    """

    date: dt.date | None
    lesson_hour: int | None
    status: str
    start: dt.time | None
    end: dt.time | None
    description: str
    reported: str | None
    #: Where the record sits on the overview page: week, day, hour and lesson index.
    position: tuple[int, int, int, int] | None = None


class AttendanceRecordDetails(msgspec.Struct, frozen=True, kw_only=True):
    """More about one registered lesson period.

    Attributes
    ----------
    start: :class:`str` | :data:`None`
        The start, as written. (*begin datum tijd*)
    end: :class:`str` | :data:`None`
        The end, as written. (*eind datum tijd*)
    entered_by: :class:`str` | :data:`None`
        Who registered it. (*ingevoerd door*)
    status: :class:`str` | :data:`None`
        What was registered. (*waarneming soort*)
    fields: dict[:class:`str`, :class:`str`]
        Every field shown, by its Dutch label.
    """

    start: str | None
    end: str | None
    entered_by: str | None
    status: str | None
    fields: dict[str, str]


class AttendanceOverview(msgspec.Struct, frozen=True, kw_only=True):
    """Attendance in a period.

    Attributes
    ----------
    start: :class:`datetime.date` | :data:`None`
        The first day of the period.
    end: :class:`datetime.date` | :data:`None`
        The last day of the period.
    totals: list[:class:`AttendanceTotal`]
        The totals per kind of attendance.
    records: list[:class:`AttendanceRecord`]
        Every registered lesson period.
    """

    start: dt.date | None
    end: dt.date | None
    totals: list[AttendanceTotal]
    records: list[AttendanceRecord]


class AbsenceSummary(msgspec.Struct, frozen=True, kw_only=True):
    """The absence charts. (*absentie*)

    Attributes
    ----------
    notifications_authorised: :class:`decimal.Decimal`
        Reported absences that were authorised. (*absentiemeldingen, geoorloofd*)
    notifications_unauthorised: :class:`decimal.Decimal`
        Reported absences that were not authorised. (*absentiemeldingen, ongeoorloofd*)
    hours_authorised: :class:`decimal.Decimal`
        Hours of authorised absence. (*urenoverzicht, geoorloofd*)
    hours_unauthorised: :class:`decimal.Decimal`
        Hours of unauthorised absence. (*urenoverzicht, ongeoorloofd*)
    percentage_authorised: :class:`decimal.Decimal`
        The percentage of absent hours that was authorised. (*percentage uren*)
    """

    notifications_authorised: Decimal
    notifications_unauthorised: Decimal
    hours_authorised: Decimal
    hours_unauthorised: Decimal
    percentage_authorised: Decimal

    @property
    def hours_absent(self) -> Decimal:
        """All hours of absence.

        Returns
        -------
        :class:`decimal.Decimal`
            Authorised and unauthorised hours together.
        """
        return self.hours_authorised + self.hours_unauthorised
