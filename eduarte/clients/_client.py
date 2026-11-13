from __future__ import annotations

from typing import TYPE_CHECKING, Self

from ..http import DEFAULT_BASE_URL, HTTPClient
from ._agenda import AgendaClient
from ._attendance import AttendanceClient
from ._auth import AuthClient
from ._internship import InternshipClient
from ._profile import ProfileClient, WorklistClient
from ._results import ResultsClient
from ._study import StudyClient

if TYPE_CHECKING:
    from types import TracebackType

    import aiohttp

__all__ = ("Client",)


class Client:
    """Async client for the Eduarte student portal.

    Methods are grouped by topic into sub-clients that follow the portal's menu: :attr:`auth`, :attr:`agenda`,
    :attr:`attendance`, :attr:`internships`, :attr:`study`, :attr:`worklist`, :attr:`results` and :attr:`profile`.

    Parameters
    ----------
    base_url: :class:`str`, optional
        The portal's address. Defaults to Talnet's, ``https://talnet-student.educus.nl``. Other schools that use the
        Eduarte student portal have their own address on ``educus.nl``.
    session: :class:`aiohttp.ClientSession`, optional
        Session to make requests with. If omitted, the client creates its own and closes it in :meth:`close`.
    timeout: :class:`float`, optional
        Request timeout in seconds. Defaults to ``30.0``.

    Attributes
    ----------
    http: :class:`HTTPClient`
        The low-level client that loads pages and makes AJAX calls.

    Examples
    --------
    ::

        async with eduarte.Client() as client:
            await client.auth.login_with_browser()
            for appointment in await client.agenda.week():
                print(appointment.date, appointment.start, appointment.title)
    """

    def __init__(
        self,
        *,
        base_url: str = DEFAULT_BASE_URL,
        session: aiohttp.ClientSession | None = None,
        timeout: float = 30.0,
    ) -> None:
        self.http: HTTPClient = HTTPClient(base_url, session=session, timeout=timeout)

    async def close(self) -> None:
        """Close the underlying HTTP session.

        This is called automatically when the client is used with ``async with``.
        """
        await self.http.close()

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(
        self, exc_type: type[BaseException] | None, exc: BaseException | None, tb: TracebackType | None
    ) -> None:
        await self.close()

    @property
    def auth(self) -> AuthClient:
        """Methods for logging in and for saving and restoring the session.

        Returns
        -------
        :class:`AuthClient`
            A new sub-client that uses this client's session.
        """
        return AuthClient(self)

    @property
    def agenda(self) -> AgendaClient:
        """Methods for the timetable.

        Returns
        -------
        :class:`AgendaClient`
            A new sub-client that uses this client's session.
        """
        return AgendaClient(self)

    @property
    def attendance(self) -> AttendanceClient:
        """Methods for attendance and absence.

        Returns
        -------
        :class:`AttendanceClient`
            A new sub-client that uses this client's session.
        """
        return AttendanceClient(self)

    @property
    def internships(self) -> InternshipClient:
        """Methods for internship placements and logbooks.

        Returns
        -------
        :class:`InternshipClient`
            A new sub-client that uses this client's session.
        """
        return InternshipClient(self)

    @property
    def study(self) -> StudyClient:
        """Methods for programmes, groups, subjects, documents and the dossier.

        Returns
        -------
        :class:`StudyClient`
            A new sub-client that uses this client's session.
        """
        return StudyClient(self)

    @property
    def worklist(self) -> WorklistClient:
        """Methods for the worklist.

        Returns
        -------
        :class:`WorklistClient`
            A new sub-client that uses this client's session.
        """
        return WorklistClient(self)

    @property
    def results(self) -> ResultsClient:
        """Methods for grades and study progress.

        Returns
        -------
        :class:`ResultsClient`
            A new sub-client that uses this client's session.
        """
        return ResultsClient(self)

    @property
    def profile(self) -> ProfileClient:
        """Methods for the student's own details.

        Returns
        -------
        :class:`ProfileClient`
            A new sub-client that uses this client's session.
        """
        return ProfileClient(self)
