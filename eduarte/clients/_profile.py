from __future__ import annotations

from typing import TYPE_CHECKING

from .._parsing import text
from ..parsers import parse_personal_details, parse_school, parse_worklist

if TYPE_CHECKING:
    from ..http import HTTPClient
    from ..models import PersonalDetails, School, WorklistItem
    from ._client import Client

__all__ = ("ProfileClient", "WorklistClient")


class ProfileClient:
    """Methods for the student's own details. (*profiel*)

    Use it through :attr:`Client.profile` instead of creating it directly.

    Parameters
    ----------
    parent: :class:`Client`
        The client this belongs to.
    """

    def __init__(self, parent: Client, /) -> None:
        self._parent: Client = parent
        self.__http: HTTPClient = parent.http

    async def personal_details(self) -> PersonalDetails:
        """The student's name, student number, contact details and addresses. (*personalia*)

        Returns
        -------
        :class:`PersonalDetails`
            The details.

        Raises
        ------
        :class:`NotLoggedInError`
            The client is not logged in.
        :class:`HTTPError`
            A request failed.
        """
        page = await self.__http.get_page("personalia")
        return parse_personal_details(page.tree)

    async def school(self) -> School:
        """The student's school location. (*school*)

        Returns
        -------
        :class:`School`
            The location.

        Raises
        ------
        :class:`NotLoggedInError`
            The client is not logged in.
        :class:`HTTPError`
            A request failed.
        """
        page = await self.__http.get_page("school")
        return parse_school(page.tree)

    async def greeting(self) -> str:
        """The greeting on the home page, such as ``Goedemorgen Sam``.

        Returns
        -------
        :class:`str`
            The greeting.

        Raises
        ------
        :class:`NotLoggedInError`
            The client is not logged in.
        :class:`HTTPError`
            A request failed.
        """
        page = await self.__http.get_page("")
        return text(page.tree.css_first(".now--wrapper h1"))


class WorklistClient:
    """Methods for the worklist: homework and tests to do. (*werklijst*)

    Use it through :attr:`Client.worklist` instead of creating it directly.

    Parameters
    ----------
    parent: :class:`Client`
        The client this belongs to.
    """

    def __init__(self, parent: Client, /) -> None:
        self._parent: Client = parent
        self.__http: HTTPClient = parent.http

    async def items(self) -> list[WorklistItem]:
        """The items on the worklist, with the portal's current filters.

        Returns
        -------
        list[:class:`WorklistItem`]
            The items.

        Raises
        ------
        :class:`NotLoggedInError`
            The client is not logged in.
        :class:`HTTPError`
            A request failed.
        """
        page = await self.__http.get_page("werklijst")
        headings = [text(th) for th in page.css("table thead th")]
        for url, container in page.lazy_loaders():
            if "-studiewijzers&" in str(url):
                response = await self.__http.load_lazy(page, url, container)
                if response.components:
                    return parse_worklist(response.html, headings)
        return parse_worklist(page.tree)
