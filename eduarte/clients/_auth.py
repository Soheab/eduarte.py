from __future__ import annotations

from typing import TYPE_CHECKING

from ..errors import NotLoggedInError
from ..login import browser_login, microsoft_login

if TYPE_CHECKING:
    from ..http import HTTPClient, SessionCookie
    from ..login import MFAHandler
    from ._client import Client

__all__ = ("AuthClient",)


class AuthClient:
    """Methods for logging in and for saving and restoring the session.

    The portal signs in through the school's Microsoft account, usually with a second factor, so there are several
    ways to log in:

    - :meth:`restore_session` or :meth:`restore_cookie_header`: reuse a session from earlier or from a browser.
    - :meth:`login_with_browser`: open a browser window and sign in by hand (needs the ``browser`` extra).
    - :meth:`login`: sign in with a username and password (experimental).

    Use it through :attr:`Client.auth` instead of creating it directly.

    Parameters
    ----------
    parent: :class:`Client`
        The client this belongs to.
    """

    def __init__(self, parent: Client, /) -> None:
        self._parent: Client = parent
        self.__http: HTTPClient = parent.http

    async def login(
        self, username: str, password: str, *, mfa: MFAHandler | None = None, stay_signed_in: bool = True
    ) -> None:
        """Sign in with the school's Microsoft account. **Experimental.**

        Parameters
        ----------
        username: :class:`str`
            The school account, such as ``123456@talnet.nl``.
        password: :class:`str`
            The account's password. It is only sent to Microsoft and is never stored.
        mfa: :class:`MFAHandler` | :data:`None`, optional
            Called when Microsoft asks for a second factor. It gets an :class:`MFAPrompt`; for code prompts it must
            return the code.
        stay_signed_in: :class:`bool`, optional
            Whether to answer "yes" to "Stay signed in?". Defaults to :data:`True`, which lets an exported session
            sign in again on its own later.

        Raises
        ------
        :class:`AuthenticationError`
            The username or password is wrong, or the sign-in asked for something unsupported.
        :class:`MFARequiredError`
            A second factor is needed and ``mfa`` was not given.
        :class:`HTTPError`
            A request failed.

        Examples
        --------
        ::

            async def ask(prompt: eduarte.MFAPrompt) -> str | None:
                if prompt.kind == "approve":
                    print("Approve the sign-in in the Authenticator app", prompt.number or "")
                    return None
                return input(f"Code sent to {prompt.display}: ")

            await client.auth.login("123456@talnet.nl", password, mfa=ask)
        """
        await microsoft_login(self.__http, username, password, mfa=mfa, stay_signed_in=stay_signed_in)

    async def login_with_browser(
        self,
        *,
        username: str | None = None,
        channel: str | None = None,
        headless: bool = False,
        timeout: float = 300.0,
    ) -> None:
        """Open a browser window, sign in there, and copy the session into the client.

        Needs the ``browser`` extra: ``pip install "eduarte.py[browser]"``, then ``playwright install chromium``
        (or pass ``channel="chrome"`` / ``"msedge"`` to use an installed browser).

        Parameters
        ----------
        username: :class:`str` | :data:`None`, optional
            Fill in the account name on the sign-in page.
        channel: :class:`str` | :data:`None`, optional
            Use an installed browser, such as ``chrome`` or ``msedge``.
        headless: :class:`bool`, optional
            Whether to hide the window. Defaults to :data:`False`.
        timeout: :class:`float`, optional
            How long to wait for the sign-in, in seconds. Defaults to ``300``.

        Raises
        ------
        :class:`AuthenticationError`
            Playwright is not installed, or the sign-in did not finish in time.
        """
        await browser_login(self.__http, username=username, channel=channel, headless=headless, timeout=timeout)

    def export_session(self) -> list[SessionCookie]:
        """Export the session cookies so the session can be restored later.

        This includes the identity provider's cookies, so an expired portal session can often sign in again on its
        own. Anyone with these cookies can use the account: store them securely, for example encrypted.

        Returns
        -------
        list[:class:`SessionCookie`]
            The cookies. Save them with :meth:`SessionCookie.to_dict`.
        """
        return self.__http.export_session()

    def restore_session(self, cookies: list[SessionCookie]) -> None:
        """Restore cookies from :meth:`export_session`.

        This does not check whether the session still works; call :meth:`is_logged_in` to check.

        Parameters
        ----------
        cookies: list[:class:`SessionCookie`]
            The cookies.
        """
        self.__http.restore_session(cookies)

    def restore_cookie_header(self, header: str) -> None:
        """Restore a session from a ``Cookie`` header copied from a browser.

        In the browser's developer tools, open the Network tab, click any request to the portal and copy the value
        of its ``Cookie`` request header.

        Parameters
        ----------
        header: :class:`str`
            The header's value.
        """
        self.__http.restore_session(self.__http.parse_cookie_header(header))

    async def is_logged_in(self) -> bool:
        """Check with the portal whether the session works.

        If the portal session has expired but the identity provider still knows the user, this signs in again on
        its own.

        Returns
        -------
        :class:`bool`
            :data:`True` if the session works.

        Raises
        ------
        :class:`HTTPError`
            The request failed.
        """
        try:
            await self.__http.get_page("")
        except NotLoggedInError:
            return False
        return True

    async def logout(self) -> None:
        """Log out of the portal.

        Raises
        ------
        :class:`HTTPError`
            The request failed.
        """
        try:
            page = await self.__http.get_page("")
        except NotLoggedInError:
            return
        url = page.behavior_url("menu-footer-2-uitloggen")
        if url is not None:
            async with self.__http.session.get(url, allow_redirects=True):
                pass
        self.__http.session.cookie_jar.clear()
