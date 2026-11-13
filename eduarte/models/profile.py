from __future__ import annotations

import datetime as dt

import msgspec

__all__ = ("PersonalDetails", "School", "WorklistItem")


class PersonalDetails(msgspec.Struct, frozen=True, kw_only=True):
    """The student's personal details. (*personalia*)

    Attributes
    ----------
    name: :class:`str` | :data:`None`
        The student's full name. (*naam*)
    date_of_birth: :class:`datetime.date` | :data:`None`
        The date of birth. (*geboortedatum*)
    student_number: :class:`str` | :data:`None`
        The student number. (*studentnummer*)
    contact: dict[:class:`str`, list[:class:`str`]]
        Phone numbers and e-mail addresses by their Dutch label, such as ``Telefoon`` and ``E-mail adres ROC``.
    addresses: list[:class:`str`]
        The addresses, one line per part. (*adressen*)
    """

    name: str | None
    date_of_birth: dt.date | None
    student_number: str | None
    contact: dict[str, list[str]]
    addresses: list[str]


class School(msgspec.Struct, frozen=True, kw_only=True):
    """The student's school location. (*school*)

    Attributes
    ----------
    name: :class:`str`
        The location's name.
    fields: dict[:class:`str`, list[:class:`str`]]
        Every field by its Dutch label, such as ``Adres``.
    """

    name: str
    fields: dict[str, list[str]]


class WorklistItem(msgspec.Struct, frozen=True, kw_only=True):
    """An item on the worklist, such as homework or a test. (*werklijst*)

    Attributes
    ----------
    columns: dict[:class:`str`, :class:`str`]
        The row's columns by their Dutch heading, such as ``Naam``, ``Status``, ``Type`` and ``Deadline``.
    """

    columns: dict[str, str]
