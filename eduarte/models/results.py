from __future__ import annotations

import datetime as dt
from decimal import Decimal

import msgspec

__all__ = (
    "Attempt",
    "Grade",
    "GradeDetails",
    "MatrixRow",
    "ProgressRow",
    "ResultSection",
    "SubjectResult",
    "SubjectResults",
    "TestResult",
)


class Grade(msgspec.Struct, frozen=True, kw_only=True):
    """A grade as shown on the portal.

    Attributes
    ----------
    value: :class:`str`
        The grade as written, such as ``7,3``, ``V`` (sufficient) or ``G`` (good).
    is_passing: :class:`bool` | :data:`None`
        Whether the portal marks it as a pass, or :data:`None` if it does not say.
    is_average: :class:`bool`
        Whether this is an average or final result rather than a single test.
    """

    value: str
    is_passing: bool | None
    is_average: bool = False
    position: tuple[int, int] | None = None

    @property
    def number(self) -> Decimal | None:
        """The grade as a number.

        Returns
        -------
        :class:`decimal.Decimal` | :data:`None`
            :data:`None` for grades that are not numbers, such as ``V``.
        """
        try:
            return Decimal(self.value.replace(",", "."))
        except ArithmeticError:
            return None


class MatrixRow(msgspec.Struct, frozen=True, kw_only=True):
    """One subject in the results matrix. (*matrix*)

    Attributes
    ----------
    subject: :class:`str`
        The subject. (*toets*)
    grades: list[:class:`Grade`]
        The grades for the subject's tests, in order.
    average: :class:`Grade` | :data:`None`
        The subject's final or average grade, if the portal shows one.
    """

    subject: str
    grades: list[Grade]
    average: Grade | None


class Attempt(msgspec.Struct, frozen=True, kw_only=True):
    """One attempt at a test. (*poging*)

    Attributes
    ----------
    name: :class:`str`
        The attempt, such as ``Poging 1``.
    result: :class:`str`
        The result of the attempt.
    """

    name: str
    result: str


class GradeDetails(msgspec.Struct, frozen=True, kw_only=True):
    """The details of a grade, as shown when it is clicked.

    Attributes
    ----------
    title: :class:`str`
        The test's name.
    final_result: :class:`str` | :data:`None`
        The result that counts. (*eindresultaat*)
    test_code: :class:`str` | :data:`None`
        The test's code. (*toetscode*)
    weight: :class:`decimal.Decimal` | :data:`None`
        How much the test counts. (*weging*)
    achieved_on: :class:`datetime.date` | :data:`None`
        When the result was achieved. (*datum behaald*)
    test_type: :class:`str` | :data:`None`
        The kind of test. (*toetssoort*)
    status: :class:`str` | :data:`None`
        The result's status, such as ``Geëxamineerd`` (examined). (*status*)
    attempts: list[:class:`Attempt`]
        Every attempt and its result. (*pogingen*)
    fields: dict[:class:`str`, :class:`str`]
        Every field shown, by its Dutch label.
    """

    title: str
    final_result: str | None
    test_code: str | None
    weight: Decimal | None
    achieved_on: dt.date | None
    test_type: str | None
    status: str | None
    attempts: list[Attempt]
    fields: dict[str, str]


class SubjectResult(msgspec.Struct, frozen=True, kw_only=True):
    """A subject in the results overview. (*alle resultaten*)

    Attributes
    ----------
    name: :class:`str`
        The subject.
    average: :class:`str` | :data:`None`
        The subject's result, if there is one.
    status: :class:`str` | :data:`None`
        The status label, such as ``Behaald`` (achieved).
    """

    name: str
    average: str | None
    status: str | None
    url: str | None = None


class ResultSection(msgspec.Struct, frozen=True, kw_only=True):
    """A group of subjects in the results overview, such as ``Toetsen`` (tests).

    Attributes
    ----------
    title: :class:`str`
        The group's title.
    subjects: list[:class:`SubjectResult`]
        The subjects in the group.
    """

    title: str
    subjects: list[SubjectResult]


class TestResult(msgspec.Struct, frozen=True, kw_only=True):
    """A test on a subject's results page.

    Attributes
    ----------
    name: :class:`str`
        The test's name.
    attempts: :class:`str` | :data:`None`
        How often it was taken, such as ``1x``.
    grade: :class:`Grade` | :data:`None`
        The result, if there is one.
    children: list[:class:`TestResult`]
        Tests that count towards this one.
    """

    name: str
    attempts: str | None
    grade: Grade | None
    children: list[TestResult]
    index: int | None = None


class SubjectResults(msgspec.Struct, frozen=True, kw_only=True):
    """A subject's results page.

    Attributes
    ----------
    title: :class:`str`
        The page title, such as ``Examengericht``.
    average: :class:`str` | :data:`None`
        The subject's result.
    status: :class:`str` | :data:`None`
        The status label, such as ``Behaald``.
    tests: list[:class:`TestResult`]
        The subject's tests.
    """

    title: str
    average: str | None
    status: str | None
    tests: list[TestResult]
    url: str | None = None


class ProgressRow(msgspec.Struct, frozen=True, kw_only=True):
    """A subject on the study progress page. (*studievoortgang*)

    Attributes
    ----------
    subject: :class:`str`
        The subject.
    columns: dict[:class:`str`, :class:`str`]
        The other columns, by their Dutch heading.
    """

    subject: str
    columns: dict[str, str]
