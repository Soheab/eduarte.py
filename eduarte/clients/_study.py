from __future__ import annotations

from typing import TYPE_CHECKING

from .._parsing import lines, text
from ..errors import ParseError
from ..parsers import (
    parse_documents,
    parse_dossier,
    parse_dossier_item,
    parse_electives,
    parse_groups,
    parse_programmes,
    parse_subjects,
)

if TYPE_CHECKING:
    from ..filters import DossierType
    from ..http import HTTPClient
    from ..models import Document, DossierEntry, DossierItem, Elective, Group, Programme, Subject
    from ..wicket import AjaxResponse, Page
    from ._client import Client

__all__ = ("StudyClient",)

_DOSSIER_FIELD = "fieldset_fieldSetMarkup_inputFields_0_controlGroup_controlGroup_body_formField"


class StudyClient:
    """Methods for the student's programme, groups, subjects, documents and dossier. (*studie*)

    Use it through :attr:`Client.study` instead of creating it directly.

    Parameters
    ----------
    parent: :class:`Client`
        The client this belongs to.
    """

    def __init__(self, parent: Client, /) -> None:
        self._parent: Client = parent
        self.__http: HTTPClient = parent.http

    async def programmes(self) -> list[Programme]:
        """The programmes the student is or was enrolled in. (*opleiding*)

        Returns
        -------
        list[:class:`Programme`]
            The enrolments, newest first.

        Raises
        ------
        :class:`NotLoggedInError`
            The client is not logged in.
        :class:`HTTPError`
            A request failed.
        """
        page = await self.__http.get_page("studie/opleiding")
        return parse_programmes(page.tree)

    async def groups(self) -> list[Group]:
        """The student's classes and groups, with their members. (*groepen*)

        Returns
        -------
        list[:class:`Group`]
            The groups.

        Raises
        ------
        :class:`NotLoggedInError`
            The client is not logged in.
        :class:`HTTPError`
            A request failed.
        """
        page = await self.__http.get_page("studie/groepen")
        return parse_groups(page.tree)

    async def electives(self) -> list[Elective]:
        """The electives the student chose. (*keuzevakken*)

        Returns
        -------
        list[:class:`Elective`]
            The chosen electives.

        Raises
        ------
        :class:`NotLoggedInError`
            The client is not logged in.
        :class:`HTTPError`
            A request failed.
        """
        page = await self.__http.get_page("studie/keuzevakken")
        return parse_electives(page.tree)

    async def subjects(self) -> list[Subject]:
        """Every subject the student takes or took. (*vakken*)

        Returns
        -------
        list[:class:`Subject`]
            The subjects.

        Raises
        ------
        :class:`NotLoggedInError`
            The client is not logged in.
        :class:`HTTPError`
            A request failed.
        """
        page = await self.__http.get_page("studie/archief")
        response = await self._lazy(page, "datapanel")
        return parse_subjects(response.html)

    async def documents(self) -> list[Document]:
        """The documents in the student's file. (*documenten*)

        Returns
        -------
        list[:class:`Document`]
            The documents, newest first.

        Raises
        ------
        :class:`NotLoggedInError`
            The client is not logged in.
        :class:`HTTPError`
            A request failed.
        """
        page = await self.__http.get_page("studie/documenten")
        response = await self._lazy(page, "bijlagen")
        return parse_documents(response.html)

    async def download_document(self, document: Document) -> tuple[bytes, str | None]:
        """Download a document from :meth:`documents`.

        Parameters
        ----------
        document: :class:`Document`
            The document.

        Returns
        -------
        tuple[:class:`bytes`, :class:`str` | :data:`None`]
            The file's contents and its name, if the portal sent one.

        Raises
        ------
        :class:`ParseError`
            The document is no longer in the list.
        :class:`NotLoggedInError`
            The client is not logged in.
        :class:`HTTPError`
            A request failed.
        """
        page = await self.__http.get_page("studie/documenten")
        response = await self._lazy(page, "bijlagen")
        for link in response.tree.css("a[href]"):
            href = link.attributes.get("href") or ""
            if f"-skeletons-{document.index}-bones-" in href and "document-open" in href:
                body, name = await self.__http.download(page.resolve(href))
                return body, name or document.filename
        raise ParseError(f"Document {document.filename!r} is no longer in the list")

    async def dossier(self, types: list[DossierType] | None = None) -> list[DossierEntry]:
        """The entries in the student's dossier, such as conversation reports. (*dossier*)

        Parameters
        ----------
        types: list[:class:`DossierType`] | :data:`None`, optional
            Only show these kinds of entries. Defaults to the portal's current choice, usually all.

        Returns
        -------
        list[:class:`DossierEntry`]
            The entries, newest first.

        Raises
        ------
        :class:`NotLoggedInError`
            The client is not logged in.
        :class:`HTTPError`
            A request failed.
        """
        page, response = await self._dossier(types)
        del page
        return parse_dossier(response.html)

    async def dossier_item(self, entry: DossierEntry, *, types: list[DossierType] | None = None) -> DossierItem:
        """The full text of a dossier entry.

        Parameters
        ----------
        entry: :class:`DossierEntry`
            An entry from :meth:`dossier`.
        types: list[:class:`DossierType`] | :data:`None`, optional
            The ``types`` the entry was listed with.

        Returns
        -------
        :class:`DossierItem`
            The entry's full text.

        Raises
        ------
        :class:`ParseError`
            The entry is no longer in the dossier.
        :class:`NotLoggedInError`
            The client is not logged in.
        :class:`HTTPError`
            A request failed.
        """
        if entry.index is None:
            raise ParseError("This entry has no position in the dossier")
        page, _ = await self._dossier(types)
        component = f"formulieren-table-bodies-0-skeletons-{entry.index}-bones-formulier-link"
        item_page = await self.__http.ajax_page(page, page.build_url(component), method="GET")
        item_id = item_page.url.path.rsplit("/", 1)[-1].removeprefix("g-")
        return parse_dossier_item(item_page.tree, item_id)

    async def test_registrations(self) -> list[str]:
        """Tests the student can sign up for. (*toetsmomenten, inschrijven*)

        This only reads the list; it never signs up.

        Returns
        -------
        list[:class:`str`]
            The text of each test shown, or an empty list when there are none.

        Raises
        ------
        :class:`NotLoggedInError`
            The client is not logged in.
        :class:`HTTPError`
            A request failed.
        """
        page = await self.__http.get_page("toetsmomenten")
        return _items(page)

    async def drop_in_lectures(self) -> list[str]:
        """Drop-in lectures the student can attend. (*inloopcolleges*)

        This only reads the list; it never signs up.

        Returns
        -------
        list[:class:`str`]
            The text of each lecture shown, or an empty list when there are none.

        Raises
        ------
        :class:`NotLoggedInError`
            The client is not logged in.
        :class:`HTTPError`
            A request failed.
        """
        page = await self.__http.get_page("inloopcolleges")
        return _items(page)

    async def _dossier(self, types: list[DossierType] | None) -> tuple[Page, AjaxResponse]:
        page = await self.__http.get_page("studie/dossier")
        if types is not None:
            data = [(_DOSSIER_FIELD, t.value) for t in types] + [("zoeken", "1")]
            await self.__http.ajax(page, page.require_behavior("sidebar-sidebarContent-0-content-form-zoeken"), data=data)
        return page, await self._lazy(page, "formulieren")

    async def _lazy(self, page: Page, component: str) -> AjaxResponse:
        for url, container in page.lazy_loaders():
            if f"-{component}&" in str(url):
                return await self.__http.load_lazy(page, url, container)
        raise ParseError(f"{page.path} has no lazy panel {component!r}")


def _items(page: Page) -> list[str]:
    content = page.tree.css_first("section.content-wrapper .content")
    if content is None or (content.css_first(".page-is-empty") is not None and not content.css(".task, tbody tr")):
        return []
    rows = content.css(".task, tbody tr")
    return [" ".join(lines(row)) or text(row) for row in rows]
