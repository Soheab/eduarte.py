from __future__ import annotations

import datetime as dt
from typing import TYPE_CHECKING, Final

import msgspec

from .._parsing import format_date
from ..errors import ParseError
from ..filters import AgendaView
from ..models import AppointmentDetails
from ..parsers import parse_agenda_list, parse_appointment_details, parse_homework, parse_lesson

if TYPE_CHECKING:
    from ..http import HTTPClient
    from ..models import Appointment, Lesson
    from ..wicket import Page
    from ._client import Client

__all__ = ("AgendaClient",)

_VIEW_FIELD: Final = "filter:weergaveKiezer:choicesContainer:enumHiddenField"
_VIEW_COMPONENT: Final = "filter-weergaveKiezer-choicesContainer-enumHiddenField"


class AgendaClient:
    """Methods for the timetable. (*agenda*)

    Use it through :attr:`Client.agenda` instead of creating it directly.

    Parameters
    ----------
    parent: :class:`Client`
        The client this belongs to.
    """

    def __init__(self, parent: Client, /) -> None:
        self._parent: Client = parent
        self.__http: HTTPClient = parent.http

    async def week(self, day: dt.date | None = None) -> list[Appointment]:
        """The appointments in the week of a day.

        The portal remembers the agenda's view and date per session. This switches to the list view to read the week
        and then switches the view back.

        Parameters
        ----------
        day: :class:`datetime.date` | :data:`None`, optional
            Any day in the week. Defaults to today.

        Returns
        -------
        list[:class:`Appointment`]
            The week's appointments, in order.

        Raises
        ------
        :class:`NotLoggedInError`
            The client is not logged in.
        :class:`HTTPError`
            A request failed.
        """
        day = day or dt.date.today()
        page, original_view = await self._list_page(day)
        appointments = parse_agenda_list(page.tree, year=day.year)
        await self._restore_view(page, original_view)
        return appointments

    async def between(self, start: dt.date, end: dt.date) -> list[Appointment]:
        """The appointments between two days, both included.

        Parameters
        ----------
        start: :class:`datetime.date`
            The first day.
        end: :class:`datetime.date`
            The last day.

        Returns
        -------
        list[:class:`Appointment`]
            The appointments, in order.

        Raises
        ------
        :exc:`ValueError`
            ``end`` is before ``start``.
        :class:`NotLoggedInError`
            The client is not logged in.
        :class:`HTTPError`
            A request failed.
        """
        if end < start:
            raise ValueError("end is before start")
        appointments: list[Appointment] = []
        monday = start - dt.timedelta(days=start.weekday())
        while monday <= end:
            appointments.extend(a for a in await self.week(monday) if start <= a.date <= end)
            monday += dt.timedelta(days=7)
        return appointments

    async def today(self) -> list[Appointment]:
        """Today's appointments.

        Returns
        -------
        list[:class:`Appointment`]
            The appointments, in order.

        Raises
        ------
        :class:`NotLoggedInError`
            The client is not logged in.
        :class:`HTTPError`
            A request failed.
        """
        today = dt.date.today()
        return [a for a in await self.week(today) if a.date == today]

    async def details(self, appointment: Appointment) -> AppointmentDetails:
        """The details of an appointment, as shown when it is clicked: participants, description and attendance.

        Parameters
        ----------
        appointment: :class:`Appointment`
            An appointment from :meth:`week`, :meth:`today` or :meth:`between`.

        Returns
        -------
        :class:`AppointmentDetails`
            The details.

        Raises
        ------
        :class:`ParseError`
            The appointment is no longer in the agenda.
        :class:`NotLoggedInError`
            The client is not logged in.
        :class:`HTTPError`
            A request failed.
        """
        page, original_view = await self._list_page(appointment.date)
        try:
            cell = page.tree.css_first(f'td.agenda-item[id="{appointment.id}"]') if appointment.id else None
            row = cell.parent if cell is not None else None
            click = page.click_url(row.id) if row is not None and row.id else None
            if click is None:
                raise ParseError(f"Appointment {appointment.title!r} is no longer in the agenda")
            response = await self.__http.ajax(page, click[0], method="GET")
            return parse_appointment_details(response.tree)
        finally:
            await self._restore_view(page, original_view)

    async def lesson(self, lesson: Appointment | AppointmentDetails | str, *, homework: bool = True) -> Lesson:
        """A lesson's page, with its teachers, groups and homework.

        Parameters
        ----------
        lesson: :class:`Appointment` | :class:`AppointmentDetails` | :class:`str`
            The appointment, its details from :meth:`details`, or a lesson ID.
        homework: :class:`bool`, optional
            Whether to also load the lesson's homework. Defaults to :data:`True`.

        Returns
        -------
        :class:`Lesson`
            The lesson.

        Raises
        ------
        :exc:`ValueError`
            The appointment is not a lesson.
        :class:`ParseError`
            The appointment is no longer in the agenda.
        :class:`NotLoggedInError`
            The client is not logged in.
        :class:`HTTPError`
            A request failed.
        """
        if isinstance(lesson, str):
            lesson_id: str | None = lesson
        elif isinstance(lesson, AppointmentDetails):
            lesson_id = lesson.lesson_id
        else:
            lesson_id = (await self.details(lesson)).lesson_id
        if not lesson_id:
            raise ValueError("This appointment is not a lesson")
        page = await self.__http.get_page(f"l-{lesson_id}")
        result = parse_lesson(page.tree, lesson_id)
        if not homework:
            return result
        homework_page = await self.__http.get_page(f"l-{lesson_id}/huiswerk")
        return msgspec.structs.replace(result, homework=parse_homework(homework_page.tree))

    async def _list_page(self, day: dt.date) -> tuple[Page, str | None]:
        page = await self.__http.get_page("agenda")
        original_view = _current_view(page)
        if _current_date(page) != format_date(day):
            page = await self.__http.ajax_page(
                page, page.require_behavior("filter-datum"), data={"filter:datum": format_date(day)}
            )
        if original_view != AgendaView.LIST:
            page = await self._set_view(page, AgendaView.LIST)
        return page, original_view

    async def _restore_view(self, page: Page, original_view: str | None) -> None:
        if original_view and original_view != AgendaView.LIST:
            await self._set_view(page, AgendaView(original_view))

    async def _set_view(self, page: Page, view: AgendaView) -> Page:
        return await self.__http.ajax_page(page, page.require_behavior(_VIEW_COMPONENT), data={_VIEW_FIELD: view.value})


def _current_view(page: Page) -> str | None:
    node = page.tree.css_first(f'input[name="{_VIEW_FIELD}"]')
    return node.attributes.get("value") if node is not None else None


def _current_date(page: Page) -> str | None:
    node = page.tree.css_first('input[name="filter:datum"]')
    return node.attributes.get("value") if node is not None else None
