from __future__ import annotations

from typing import TYPE_CHECKING

from ..parsers import parse_dossier, parse_logbook, parse_placement_info, parse_placements

if TYPE_CHECKING:
    from ..http import HTTPClient
    from ..models import DossierEntry, LogbookWeek, Placement, PlacementInfo
    from ._client import Client

__all__ = ("InternshipClient",)


class InternshipClient:
    """Methods for internship placements. (*stage, BPV*)

    Use it through :attr:`Client.internships` instead of creating it directly.

    Parameters
    ----------
    parent: :class:`Client`
        The client this belongs to.
    """

    def __init__(self, parent: Client, /) -> None:
        self._parent: Client = parent
        self.__http: HTTPClient = parent.http

    async def placements(self) -> list[Placement]:
        """Every internship placement, current and past.

        Returns
        -------
        list[:class:`Placement`]
            The placements, newest first.

        Raises
        ------
        :class:`NotLoggedInError`
            The client is not logged in.
        :class:`HTTPError`
            A request failed.
        """
        page = await self.__http.get_page("stage")
        return parse_placements(page.tree)

    async def info(self, placement: Placement | str) -> PlacementInfo:
        """A placement's contact details and progress. (*info*)

        Parameters
        ----------
        placement: :class:`Placement` | :class:`str`
            The placement or its ID.

        Returns
        -------
        :class:`PlacementInfo`
            The placement's details.

        Raises
        ------
        :class:`NotLoggedInError`
            The client is not logged in.
        :class:`HTTPError`
            A request failed.
        """
        page = await self.__http.get_page(f"stage/b-{_id(placement)}/info")
        return parse_placement_info(page.tree)

    async def logbook(self, placement: Placement | str) -> list[LogbookWeek]:
        """A placement's logbook, with what was logged each day. (*logboek*)

        This only reads the logbook; it never changes it.

        Parameters
        ----------
        placement: :class:`Placement` | :class:`str`
            The placement or its ID.

        Returns
        -------
        list[:class:`LogbookWeek`]
            The weeks the portal shows, newest first.

        Raises
        ------
        :class:`NotLoggedInError`
            The client is not logged in.
        :class:`HTTPError`
            A request failed.
        """
        page = await self.__http.get_page(f"stage/b-{_id(placement)}/logboek")
        return parse_logbook(page.tree)

    async def dossier(self, placement: Placement | str) -> list[DossierEntry]:
        """The dossier entries that belong to a placement.

        Parameters
        ----------
        placement: :class:`Placement` | :class:`str`
            The placement or its ID.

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
        page = await self.__http.get_page(f"stage/b-{_id(placement)}/dossier")
        for url, container in page.lazy_loaders():
            if "-formulieren&" in str(url):
                response = await self.__http.load_lazy(page, url, container)
                return parse_dossier(response.html)
        return parse_dossier(page.tree)


def _id(placement: Placement | str) -> str:
    return placement if isinstance(placement, str) else placement.id
