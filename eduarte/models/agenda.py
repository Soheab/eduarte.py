from __future__ import annotations

import datetime as dt

import msgspec

__all__ = ("Appointment", "AppointmentDetails", "Lesson")


class Appointment(msgspec.Struct, frozen=True, kw_only=True):
    """An item in the timetable. (*afspraak*)

    Attributes
    ----------
    id: :class:`str` | :data:`None`
        The appointment's ID, used by :meth:`AgendaClient.details` and :meth:`AgendaClient.lesson`.
    date: :class:`datetime.date`
        The day of the appointment.
    start: :class:`datetime.time` | :data:`None`
        When it starts.
    end: :class:`datetime.time` | :data:`None`
        When it ends.
    lesson_hours: :class:`str` | :data:`None`
        The lesson periods it covers, such as ``3-36``. (*lesuren*)
    title: :class:`str`
        The subject and group, such as ``Engels ICT2A``.
    teachers: list[:class:`str`]
        The teachers' short codes, such as ``JANSJ``. (*docenten*)
    location: :class:`str` | :data:`None`
        The room or rooms. (*locatie*)
    homework: :class:`str` | :data:`None`
        The homework shown next to the appointment, if any. (*huiswerk*)
    """

    id: str | None
    date: dt.date
    start: dt.time | None
    end: dt.time | None
    lesson_hours: str | None
    title: str
    teachers: list[str] = msgspec.field(default_factory=list[str])
    location: str | None = None
    homework: str | None = None

    @property
    def starts_at(self) -> dt.datetime | None:
        """When the appointment starts, as a date and time.

        Returns
        -------
        :class:`datetime.datetime` | :data:`None`
            :data:`None` if the start time is unknown.
        """
        return dt.datetime.combine(self.date, self.start) if self.start else None

    @property
    def ends_at(self) -> dt.datetime | None:
        """When the appointment ends, as a date and time.

        Returns
        -------
        :class:`datetime.datetime` | :data:`None`
            :data:`None` if the end time is unknown.
        """
        return dt.datetime.combine(self.date, self.end) if self.end else None


class AppointmentDetails(msgspec.Struct, frozen=True, kw_only=True):
    """The details of an appointment, as shown when it is clicked in the week view.

    Attributes
    ----------
    title: :class:`str`
        The appointment's title.
    subject: :class:`str` | :data:`None`
        The subject. (*vak*)
    location: :class:`str` | :data:`None`
        The room or rooms. (*locatie*)
    time: :class:`str` | :data:`None`
        The time and lesson periods as written, such as ``8:30 - 17:00 uur (lesuur 3 t/m 36)``. (*tijd*)
    participants: list[:class:`str`]
        The teachers and groups. (*met*)
    description: :class:`str` | :data:`None`
        The description. (*omschrijving*)
    attendance: list[:class:`str`]
        The attendance registered for each lesson period, such as ``Aanwezig``. (*presentie*)
    lesson_id: :class:`str` | :data:`None`
        The ID of the lesson, for :meth:`AgendaClient.lesson`.
    """

    title: str
    subject: str | None
    location: str | None
    time: str | None
    participants: list[str]
    description: str | None
    attendance: list[str]
    lesson_id: str | None


class Lesson(msgspec.Struct, frozen=True, kw_only=True):
    """A lesson's page. (*les*)

    Attributes
    ----------
    id: :class:`str`
        The lesson's ID.
    title: :class:`str`
        The heading of the page, usually the subject.
    description: :class:`str` | :data:`None`
        The description. (*omschrijving*)
    location: :class:`str` | :data:`None`
        The room or rooms. (*locatie*)
    start: :class:`datetime.time` | :data:`None`
        When the lesson starts.
    end: :class:`datetime.time` | :data:`None`
        When the lesson ends.
    lesson_hours: :class:`str` | :data:`None`
        The lesson periods, such as ``3 t/m 36``. (*lesuren*)
    subjects: list[:class:`str`]
        The subjects. (*vak*)
    groups: list[:class:`str`]
        The groups and students taking part. (*groep(en) en student(en)*)
    teachers: list[:class:`str`]
        The teachers' names. (*docent(en)*)
    homework: :class:`str` | :data:`None`
        The homework for this lesson, if it was requested and there is any. (*huiswerk*)
    """

    id: str
    title: str
    description: str | None
    location: str | None
    start: dt.time | None
    end: dt.time | None
    lesson_hours: str | None
    subjects: list[str]
    groups: list[str]
    teachers: list[str]
    homework: str | None = None
