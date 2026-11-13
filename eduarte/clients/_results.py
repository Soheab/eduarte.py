from __future__ import annotations

from typing import TYPE_CHECKING

from yarl import URL

from .._parsing import clean, text
from ..errors import ParseError
from ..parsers import parse_grade_details, parse_matrix, parse_progress, parse_result_sections, parse_subject_results
from ..wicket import location_clicks

if TYPE_CHECKING:
    from ..filters import ResultType, SubjectsFilter
    from ..http import HTTPClient
    from ..models import Grade, GradeDetails, MatrixRow, ProgressRow, ResultSection, SubjectResult, SubjectResults
    from ..models import TestResult as TestResultModel
    from ..wicket import Page
    from ._client import Client

__all__ = ("ResultsClient",)


class ResultsClient:
    """Methods for grades and study progress. (*resultaten*)

    Use it through :attr:`Client.results` instead of creating it directly.

    Parameters
    ----------
    parent: :class:`Client`
        The client this belongs to.
    """

    def __init__(self, parent: Client, /) -> None:
        self._parent: Client = parent
        self.__http: HTTPClient = parent.http

    async def matrix(self, result_type: ResultType | None = None) -> list[MatrixRow]:
        """The results matrix: every subject with its grades. (*matrix*)

        Parameters
        ----------
        result_type: :class:`ResultType` | :data:`None`, optional
            Which results to show. Defaults to the portal's current choice, usually all.

        Returns
        -------
        list[:class:`MatrixRow`]
            One row per subject.

        Raises
        ------
        :class:`NotLoggedInError`
            The client is not logged in.
        :class:`HTTPError`
            A request failed.
        """
        _, html = await self._matrix_page(result_type)
        return parse_matrix(html)

    async def grade_details(self, grade: Grade, *, result_type: ResultType | None = None) -> GradeDetails:
        """The details of a grade from :meth:`matrix`, such as its weight and attempts.

        Parameters
        ----------
        grade: :class:`Grade`
            A grade from :attr:`MatrixRow.grades`.
        result_type: :class:`ResultType` | :data:`None`, optional
            The ``result_type`` the matrix was loaded with.

        Returns
        -------
        :class:`GradeDetails`
            The details.

        Raises
        ------
        :exc:`ValueError`
            The grade is not from :attr:`MatrixRow.grades`.
        :class:`NotLoggedInError`
            The client is not logged in.
        :class:`HTTPError`
            A request failed.
        """
        if grade.position is None:
            raise ValueError("Only grades from MatrixRow.grades have details")
        row, column = grade.position
        page, _ = await self._matrix_page(result_type)
        component = f"loader-content-vakken-{row}-cijfers-{column}-cijfer-container-link"
        response = await self.__http.ajax(page, page.behavior_url(component) or page.build_url(component), method="GET")
        return parse_grade_details(response.tree)

    async def _matrix_page(self, result_type: ResultType | None) -> tuple[Page, str]:
        page = await self.__http.get_page("resultaten")
        if result_type is not None:
            await self.__http.ajax(page, page.require_behavior("type"), data={"type": result_type.value})
        response = await self.__http.ajax(page, page.require_behavior(""), method="GET")
        return page, response.html

    async def overview(
        self,
        *,
        subjects: SubjectsFilter | None = None,
        programme: str | None = None,
        phase: str | None = None,
    ) -> list[ResultSection]:
        """Every subject with its result, grouped as on the portal. (*alle resultaten*)

        Parameters
        ----------
        subjects: :class:`SubjectsFilter` | :data:`None`, optional
            Current subjects, past ones or all. Defaults to the portal's current choice, usually current.
        programme: :class:`str` | :data:`None`, optional
            Only show this enrolment, by the name shown in the filter (such as ``Software Developer``). Matching
            ignores case and the status in brackets.
        phase: :class:`str` | :data:`None`, optional
            Only show this phase, by its name (such as ``Leerjaar 3``).

        Returns
        -------
        list[:class:`ResultSection`]
            The groups of subjects.

        Raises
        ------
        :exc:`ValueError`
            No enrolment or phase has the given name.
        :class:`NotLoggedInError`
            The client is not logged in.
        :class:`HTTPError`
            A request failed.
        """
        page = await self.__http.get_page("alleresultaten")
        html, scripts = page.html, page.html
        changes: list[tuple[str, str, str]] = []
        if subjects is not None:
            changes.append(("filter-deelnemerAfnameActief", "filter:deelnemerAfnameActief", subjects.value))
        if programme is not None:
            changes.append(("filter-items", "filter:items", _option_value(page, "filter:items", programme)))
        if phase is not None:
            value = _option_value(page, "filter:faseCont:fasen", phase)
            changes.append(("filter-faseCont-fasen", "filter:faseCont:fasen", value))
        for component, name, value in changes:
            response = await self.__http.ajax(page, page.require_behavior(component), data={name: value})
            if response.components:
                html = response.html
                scripts = "\n".join(response.scripts)
        clicks = {key: str(page.resolve(url)) for key, url in location_clicks(scripts).items()}
        return parse_result_sections(html, clicks)

    async def subject(self, subject: SubjectResult | str) -> SubjectResults:
        """A subject's results page, with every test.

        Parameters
        ----------
        subject: :class:`SubjectResult` | :class:`str`
            A subject from :meth:`overview`, or its name.

        Returns
        -------
        :class:`SubjectResults`
            The subject's tests and grades.

        Raises
        ------
        :exc:`ValueError`
            No current subject has that name.
        :class:`NotLoggedInError`
            The client is not logged in.
        :class:`HTTPError`
            A request failed.
        """
        name = subject if isinstance(subject, str) else subject.name
        sections = await self.overview()
        match = next(
            (s for section in sections for s in section.subjects if s.name.lower() == name.strip().lower() and s.url),
            None,
        )
        if match is None or match.url is None:
            raise ValueError(f"No subject named {name!r} with results")
        overview_page = self.__http.base_url.join(URL("alleresultaten"))
        page = await self.__http.get_page(self.__http.base_url.join(_url(match.url)), referer=overview_page)
        return parse_subject_results(page.tree, str(page.url.with_query(None)))

    async def test_details(self, results: SubjectResults, test: TestResultModel) -> GradeDetails:
        """The details of a test from :meth:`subject`.

        Parameters
        ----------
        results: :class:`SubjectResults`
            The subject's results page.
        test: :class:`TestResult`
            One of its tests.

        Returns
        -------
        :class:`GradeDetails`
            The details.

        Raises
        ------
        :exc:`ValueError`
            The test has no result yet.
        :class:`ParseError`
            The test is no longer on the page.
        :class:`NotLoggedInError`
            The client is not logged in.
        :class:`HTTPError`
            A request failed.
        """
        if results.url is None:
            raise ParseError("These results have no page URL")
        if test.grade is None:
            raise ValueError(f"Test {test.name!r} has no result yet")
        page = await self.__http.get_page(self.__http.base_url.join(_url(results.url)))
        for node in page.css(".result-structure--test"):
            name = text(node.css_first(".result-structure--name span"))
            if name == test.name and node.id:
                click = page.click_url(node.id)
                if click is not None:
                    response = await self.__http.ajax(page, click[0], method="GET")
                    return parse_grade_details(response.tree)
        raise ParseError(f"Test {test.name!r} is not on the page")

    async def progress(self, *, programme: str | None = None, phase: str | None = None) -> list[ProgressRow]:
        """Study progress per subject. (*studievoortgang*)

        Parameters
        ----------
        programme: :class:`str` | :data:`None`, optional
            Only show this enrolment, by the name shown in the filter.
        phase: :class:`str` | :data:`None`, optional
            Only show this phase, by its name.

        Returns
        -------
        list[:class:`ProgressRow`]
            One row per subject.

        Raises
        ------
        :exc:`ValueError`
            No enrolment or phase has the given name.
        :class:`NotLoggedInError`
            The client is not logged in.
        :class:`HTTPError`
            A request failed.
        """
        page = await self.__http.get_page("studievoortgang")
        if programme is not None:
            value = _option_value(page, "items", programme)
            page = await self.__http.ajax_page(page, page.require_behavior("items"), data={"items": value})
        if phase is not None:
            value = _option_value(page, "faseCont:fasen", phase)
            page = await self.__http.ajax_page(page, page.require_behavior("faseCont-fasen"), data={"faseCont:fasen": value})
        headings = [text(th) for th in page.css("table thead th")]
        loader = next((item for item in page.lazy_loaders() if "voortgangCont-studievoortgang" in str(item[0])), None)
        if loader is None:
            return parse_progress(page.tree, headings)
        response = await self.__http.load_lazy(page, *loader)
        return parse_progress(response.html, headings)


def _option_value(page: Page, name: str, label: str) -> str:
    select = page.tree.css_first(f'select[name="{name}"]')
    wanted = label.strip().lower()
    if select is not None:
        for option in select.css("option"):
            option_label = clean(option.text()).lower()
            if option_label == wanted or option_label.split(" (", 1)[0] == wanted:
                return str(option.attributes.get("value") or "")
    raise ValueError(f"No option named {label!r}")


def _url(value: str) -> URL:
    return URL(value, encoded=True)
