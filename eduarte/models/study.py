from __future__ import annotations

import datetime as dt

import msgspec

__all__ = ("Document", "DossierEntry", "DossierItem", "Elective", "Group", "Programme", "Subject")


class Programme(msgspec.Struct, frozen=True, kw_only=True):
    """A programme the student is or was enrolled in. (*opleiding*)

    Attributes
    ----------
    name: :class:`str`
        The programme's name.
    code: :class:`str` | :data:`None`
        The programme's code (crebo number).
    status: :class:`str` | :data:`None`
        The enrolment's status, such as ``actief`` (active) or ``beëindigd`` (ended).
    track: :class:`str` | :data:`None`
        ``BOL`` (school-based) or ``BBL`` (work-based). (*leerweg*)
    level: :class:`str` | :data:`None`
        The level, such as ``Niveau 4``. (*niveau*)
    intensity: :class:`str` | :data:`None`
        ``Voltijd`` (full-time) or ``Deeltijd`` (part-time).
    start: :class:`datetime.date` | :data:`None`
        When the enrolment started.
    end: :class:`datetime.date` | :data:`None`
        When the enrolment ended, if it has.
    location: :class:`str` | :data:`None`
        Where the programme is taught.
    """

    name: str
    code: str | None
    status: str | None
    track: str | None
    level: str | None
    intensity: str | None
    start: dt.date | None
    end: dt.date | None
    location: str | None

    @property
    def is_active(self) -> bool:
        """Whether the enrolment is active.

        Returns
        -------
        :class:`bool`
            :data:`True` if the status is ``actief``.
        """
        return (self.status or "").lower() == "actief"


class Group(msgspec.Struct, frozen=True, kw_only=True):
    """A class or group the student is in. (*groep*)

    Attributes
    ----------
    name: :class:`str`
        The group's name.
    size: :class:`int` | :data:`None`
        The number of students. (*aantal*)
    members: list[:class:`str`]
        The students' names.
    """

    name: str
    size: int | None
    members: list[str]


class Elective(msgspec.Struct, frozen=True, kw_only=True):
    """A chosen elective. (*keuzevak*)

    Attributes
    ----------
    columns: dict[:class:`str`, :class:`str`]
        The row's columns by their Dutch heading, such as ``Naam keuzevak``, ``Uren`` and ``Status``.
    """

    columns: dict[str, str]


class Subject(msgspec.Struct, frozen=True, kw_only=True):
    """A subject the student takes or took. (*vak*)

    Attributes
    ----------
    name: :class:`str`
        The subject's name.
    code: :class:`str` | :data:`None`
        The subject's code.
    start: :class:`datetime.date` | :data:`None`
        When the student started it.
    end: :class:`datetime.date` | :data:`None`
        When the student finished it, if they have.
    """

    name: str
    code: str | None
    start: dt.date | None
    end: dt.date | None


class Document(msgspec.Struct, frozen=True, kw_only=True):
    """A document in the student's file, such as a signed agreement or a letter. (*document*)

    Attributes
    ----------
    category: :class:`str`
        The kind of document, such as ``Verzuim`` (absence).
    date: :class:`datetime.date` | :data:`None`
        The document's date.
    filename: :class:`str` | :data:`None`
        The file's name.
    """

    category: str
    date: dt.date | None
    filename: str | None
    index: int | None = None


class DossierEntry(msgspec.Struct, frozen=True, kw_only=True):
    """An entry in the student's dossier, such as a conversation report. (*dossier*)

    Attributes
    ----------
    title: :class:`str`
        The entry's title.
    description: :class:`str`
        The date and author as written, such as ``Maandag 3 maart door J. Jansen``.
    date: :class:`datetime.date` | :data:`None`
        The entry's date.
    author: :class:`str` | :data:`None`
        Who wrote it.
    """

    title: str
    description: str
    date: dt.date | None
    author: str | None
    index: int | None = None


class DossierItem(msgspec.Struct, frozen=True, kw_only=True):
    """The full text of a dossier entry.

    Attributes
    ----------
    id: :class:`str`
        The entry's ID.
    title: :class:`str`
        The entry's title.
    category: :class:`str` | :data:`None`
        The entry's category.
    when: :class:`str` | :data:`None`
        When it took place, as written.
    fields: dict[:class:`str`, :class:`str`]
        Every field by its Dutch label, such as ``Samenvatting`` (summary).
    """

    id: str
    title: str
    category: str | None
    when: str | None
    fields: dict[str, str]
