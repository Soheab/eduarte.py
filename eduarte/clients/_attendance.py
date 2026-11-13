from __future__ import annotations

from typing import TYPE_CHECKING

from .._parsing import clean, format_date
from ..errors import ParseError
from ..parsers import parse_absence_summary, parse_attendance_overview, parse_attendance_record_details
from ..wicket import sidebar_field

if TYPE_CHECKING:
    import datetime as dt

    from ..filters import AbsencePeriod, AppointmentFilter, AttendanceStatus, AuthorisedFilter
    from ..http import HTTPClient
    from ..models import AbsenceSummary, AttendanceOverview, AttendanceRecord, AttendanceRecordDetails
    from ..wicket import Page
    from ._client import Client

__all__ = ("AttendanceClient",)


class AttendanceClient:
    """Methods for attendance and absence. (*presentie*)

    Use it through :attr:`Client.attendance` instead of creating it directly.

    Parameters
    ----------
    parent: :class:`Client`
        The client this belongs to.
    """

    def __init__(self, parent: Client, /) -> None:
        self._parent: Client = parent
        self.__http: HTTPClient = parent.http

    async def overview(
        self,
        start: dt.date | None = None,
        end: dt.date | None = None,
        *,
        status: AttendanceStatus | None = None,
        authorised: AuthorisedFilter | None = None,
    ) -> AttendanceOverview:
        """The registered attendance in a period, with totals.

        The portal remembers these filters for the rest of the session.

        Parameters
        ----------
        start: :class:`datetime.date` | :data:`None`, optional
            The first day. Defaults to the portal's current choice, usually the start of this week.
        end: :class:`datetime.date` | :data:`None`, optional
            The last day. Defaults to the portal's current choice, usually the end of this week.
        status: :class:`AttendanceStatus` | :data:`None`, optional
            Only show these registrations.
        authorised: :class:`AuthorisedFilter` | :data:`None`, optional
            Only show authorised or unauthorised absences.

        Returns
        -------
        :class:`AttendanceOverview`
            The totals and every registered lesson period.

        Raises
        ------
        :class:`NotLoggedInError`
            The client is not logged in.
        :class:`HTTPError`
            A request failed.
        """
        page = await self.__http.get_page("presentie/presentie.overzicht")
        changes: list[tuple[int, str]] = []
        if start is not None:
            changes.append((0, format_date(start)))
        if end is not None:
            changes.append((1, format_date(end)))
        if status is not None:
            changes.append((2, status.value))
        if authorised is not None:
            changes.append((3, authorised.value))
        for index, value in changes:
            page = await self._set_field(page, index, value)
        return parse_attendance_overview(page.tree)

    async def record_details(self, record: AttendanceRecord) -> AttendanceRecordDetails:
        """More about one registered lesson period, such as who registered it.

        The record must come from the most recent :meth:`overview` call.

        Parameters
        ----------
        record: :class:`AttendanceRecord`
            The record.

        Returns
        -------
        :class:`AttendanceRecordDetails`
            The details.

        Raises
        ------
        :class:`ParseError`
            The record is no longer on the overview.
        :class:`NotLoggedInError`
            The client is not logged in.
        :class:`HTTPError`
            A request failed.
        """
        if record.position is None:
            raise ParseError("This record has no position on the overview")
        week, day, hour, lesson = record.position
        page = await self.__http.get_page("presentie/presentie.overzicht")
        component = f"absentieWeken-{week}-weekpanel-days-{day}-hours-{hour}-lessen-{lesson}"
        response = await self.__http.ajax(page, page.require_behavior(component), method="GET")
        return parse_attendance_record_details(response.tree)

    async def absence_subjects(self) -> list[str]:
        """The subjects the absence charts can be filtered on.

        Returns
        -------
        list[:class:`str`]
            The subjects' names, as shown in the filter.

        Raises
        ------
        :class:`NotLoggedInError`
            The client is not logged in.
        :class:`HTTPError`
            A request failed.
        """
        page = await self.__http.get_page("presentie/absentie")
        return [name for _, name in _options(page, 0)]

    async def absence(
        self,
        *,
        subject: str | None = None,
        period: AbsencePeriod | None = None,
        appointments: AppointmentFilter | None = None,
    ) -> AbsenceSummary:
        """The absence charts. (*absentie*)

        Parameters
        ----------
        subject: :class:`str` | :data:`None`, optional
            Only count this subject, by its name from :meth:`absence_subjects`. Defaults to all subjects.
        period: :class:`AbsencePeriod` | :data:`None`, optional
            The period to count. Defaults to the portal's current choice, usually this school year.
        appointments: :class:`AppointmentFilter` | :data:`None`, optional
            Which appointments to count.

        Returns
        -------
        :class:`AbsenceSummary`
            The numbers behind the charts.

        Raises
        ------
        :exc:`ValueError`
            No subject has the given name.
        :class:`NotLoggedInError`
            The client is not logged in.
        :class:`HTTPError`
            A request failed.
        """
        page = await self.__http.get_page("presentie/absentie")
        scripts = page.html
        changes: list[tuple[int, str]] = []
        if subject is not None:
            value = next((v for v, name in _options(page, 0) if name.lower() == subject.strip().lower()), None)
            if value is None:
                raise ValueError(f"No subject named {subject!r}")
            changes.append((0, value))
        if period is not None:
            changes.append((1, period.value))
        if appointments is not None:
            changes.append((2, appointments.value))
        for index, value in changes:
            component, name = sidebar_field(index)
            response = await self.__http.ajax(page, page.require_behavior(component), data={name: value})
            if response.scripts:
                scripts = "\n".join(response.scripts)
        return parse_absence_summary(scripts)

    async def _set_field(self, page: Page, index: int, value: str) -> Page:
        component, name = sidebar_field(index)
        return await self.__http.ajax_page(page, page.require_behavior(component), data={name: value})


def _options(page: Page, index: int) -> list[tuple[str, str]]:
    _, name = sidebar_field(index)
    select = page.tree.css_first(f'select[name="{name}"]')
    if select is None:
        return []
    return [
        (str(option.attributes.get("value") or ""), clean(option.text()))
        for option in select.css("option")
        if option.attributes.get("value")
    ]
