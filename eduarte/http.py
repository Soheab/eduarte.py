from __future__ import annotations

import asyncio
import json
import time
from http.cookies import SimpleCookie
from typing import TYPE_CHECKING, Final, Self, TypedDict, override

import aiohttp
from selectolax.lexbor import LexborHTMLParser as HTMLParser
from yarl import URL

from .errors import HTTPError, NotLoggedInError, PageExpiredError
from .wicket import AjaxResponse, Page

if TYPE_CHECKING:
    from collections.abc import Mapping
    from types import TracebackType

__all__ = ("DEFAULT_BASE_URL", "HTTPClient", "SessionCookie", "SessionCookieData")

DEFAULT_BASE_URL: Final = "https://talnet-student.educus.nl"
USER_AGENT: Final = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0 Safari/537.36 "
    "eduarte.py/0.1"
)
_LOGIN_HOSTS: Final = ("login.microsoftonline.com", "login.live.com")
_MAX_FORM_HOPS: Final = 6


class SessionCookieData(TypedDict):
    name: str
    value: str
    domain: str
    path: str
    expires_at: float | None


class SessionCookie:
    """One cookie of a logged-in session.

    Anyone with these cookies can use the account, so store them securely and never log them.

    Parameters
    ----------
    name: :class:`str`
        The cookie's name.
    value: :class:`str`
        The cookie's value.
    domain: :class:`str`
        The host the cookie belongs to.
    path: :class:`str`, optional
        The path the cookie belongs to. Defaults to ``/``.
    expires_at: :class:`float` | :data:`None`, optional
        When the cookie expires, as a Unix timestamp, or :data:`None` for a session cookie.
    """

    __slots__ = ("domain", "expires_at", "name", "path", "value")

    def __init__(self, name: str, value: str, domain: str, path: str = "/", expires_at: float | None = None) -> None:
        self.name = name
        self.value = value
        self.domain = domain.lstrip(".")
        self.path = path
        self.expires_at = expires_at

    @override
    def __repr__(self) -> str:
        return f"SessionCookie(name={self.name!r}, domain={self.domain!r}, value=<redacted>)"

    @override
    def __eq__(self, other: object) -> bool:
        return isinstance(other, SessionCookie) and other.to_dict() == self.to_dict()

    @override
    def __hash__(self) -> int:
        return hash((self.name, self.domain, self.path, self.value))

    def to_dict(self) -> SessionCookieData:
        """Convert the cookie to a dictionary that can be saved as JSON.

        Returns
        -------
        :class:`SessionCookieData`
            The cookie's fields.
        """
        return SessionCookieData(
            name=self.name, value=self.value, domain=self.domain, path=self.path, expires_at=self.expires_at
        )

    @classmethod
    def from_dict(cls, data: SessionCookieData) -> Self:
        """Create a cookie from :meth:`to_dict`'s output.

        Parameters
        ----------
        data: :class:`SessionCookieData`
            The cookie's fields.

        Returns
        -------
        :class:`SessionCookie`
            The cookie.
        """
        return cls(data["name"], data["value"], data["domain"], data.get("path", "/"), data.get("expires_at"))


class HTTPClient:
    """The low-level client that loads pages and makes Wicket AJAX calls.

    The portal is a server-rendered Apache Wicket app: it has no JSON API. Requests are made one at a time, because the
    portal keeps per-session page state that parallel requests would mix up.

    Parameters
    ----------
    base_url: :class:`str`
        The portal's address.
    session: :class:`aiohttp.ClientSession` | :data:`None`
        Session to make requests with. If :data:`None`, the client creates its own.
    timeout: :class:`float`
        Request timeout in seconds.
    """

    def __init__(self, base_url: str, *, session: aiohttp.ClientSession | None = None, timeout: float = 30.0) -> None:
        self.base_url: Final = URL(base_url.rstrip("/") + "/")
        self._owns_session = session is None
        self._session = session or aiohttp.ClientSession(
            timeout=aiohttp.ClientTimeout(total=timeout),
            headers={"User-Agent": USER_AGENT, "Accept-Language": "nl-NL,nl;q=0.9,en;q=0.8"},
            cookie_jar=aiohttp.CookieJar(),
        )
        self._lock = asyncio.Lock()

    @property
    def session(self) -> aiohttp.ClientSession:
        """The :class:`aiohttp.ClientSession` requests are made with.

        Returns
        -------
        :class:`aiohttp.ClientSession`
            The session.
        """
        return self._session

    async def close(self) -> None:
        """Close the session, if the client created it."""
        if self._owns_session:
            await self._session.close()

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(
        self, exc_type: type[BaseException] | None, exc: BaseException | None, tb: TracebackType | None
    ) -> None:
        await self.close()

    def is_portal(self, url: URL) -> bool:
        """Check whether a URL is on the portal itself.

        Parameters
        ----------
        url: :class:`yarl.URL`
            The URL to check.

        Returns
        -------
        :class:`bool`
            :data:`True` if ``url`` is on the portal's host.
        """
        return url.host == self.base_url.host

    async def get_page(self, path: str | URL, *, referer: URL | None = None) -> Page:
        """Load a page.

        If the session has expired but the identity provider still knows the user, the single sign-on forms are
        followed automatically.

        Parameters
        ----------
        path: :class:`str` | :class:`yarl.URL`
            The page's path relative to the portal, such as ``agenda``, or an absolute URL.
        referer: :class:`yarl.URL` | :data:`None`
            The page the link was followed from. The portal refuses some links without it.

        Returns
        -------
        :class:`Page`
            The page.

        Raises
        ------
        :class:`NotLoggedInError`
            The portal sent the client to the sign-in page.
        :class:`HTTPError`
            The request failed.
        """
        url = path if isinstance(path, URL) else self.base_url.join(URL(path.lstrip("/")))
        async with self._lock:
            return await self._get_page(url, referer)

    async def _get_page(self, url: URL, referer: URL | None = None) -> Page:
        headers = self._navigation_headers()
        if referer is not None:
            headers["Referer"] = str(referer)
        async with self._session.get(url, allow_redirects=True, headers=headers) as response:
            text = await response.text()
            final = response.url
            self._raise_for_status(response.status, final, text)
        if not self.is_portal(final):
            final, text = await self.follow_sso(final, text)
        if "pageExpired" in final.path or "PageExpired" in text[:2000]:
            raise PageExpiredError(f"{url} expired")
        return Page(final, text, self.base_url)

    async def follow_sso(self, url: URL, text: str) -> tuple[URL, str]:
        """Follow automatic sign-on forms until the portal is reached.

        Identity providers answer with a page holding a hidden form (``SAMLResponse``) that a browser submits on its
        own. This submits those forms.

        Parameters
        ----------
        url: :class:`yarl.URL`
            The URL of the current page.
        text: :class:`str`
            The HTML of the current page.

        Returns
        -------
        tuple[:class:`yarl.URL`, :class:`str`]
            The portal URL that was reached and its HTML.

        Raises
        ------
        :class:`NotLoggedInError`
            A page needs the user to sign in.
        :class:`HTTPError`
            A request failed.
        """
        for _ in range(_MAX_FORM_HOPS):
            if self.is_portal(url):
                return url, text
            form = auto_submit_form(url, text)
            if form is None:
                raise NotLoggedInError(f"Sign-in required at {url.host}")
            action, fields = form
            async with self._session.post(action, data=fields, allow_redirects=True) as response:
                text = await response.text()
                url = response.url
                self._raise_for_status(response.status, url, text)
        if self.is_portal(url):
            return url, text
        raise NotLoggedInError(f"Sign-in did not return to the portal (stopped at {url.host})")

    async def ajax(
        self,
        page: Page,
        url: URL,
        *,
        data: Mapping[str, str] | list[tuple[str, str]] | None = None,
        method: str = "POST",
    ) -> AjaxResponse:
        """Make a Wicket AJAX call on a page.

        Parameters
        ----------
        page: :class:`Page`
            The page the call belongs to.
        url: :class:`yarl.URL`
            The behaviour's URL, from :meth:`Page.behavior_url` or :meth:`Page.click_url`.
        data: Mapping[:class:`str`, :class:`str`] | list[tuple[:class:`str`, :class:`str`]] | :data:`None`
            Form fields to send.
        method: :class:`str`
            ``POST`` or ``GET``.

        Returns
        -------
        :class:`AjaxResponse`
            The parsed response.

        Raises
        ------
        :class:`NotLoggedInError`
            The session has expired.
        :class:`HTTPError`
            The request failed.
        """
        headers = {
            **self._fetch_headers(page),
            "Wicket-Ajax": "true",
            "Wicket-Ajax-BaseURL": page.ajax_base,
            "X-Requested-With": "XMLHttpRequest",
            "Accept": "application/xml, text/xml, */*; q=0.01",
        }
        if method == "GET":
            url = URL(f"{url}&_={int(time.time() * 1000)}", encoded=True)
        async with (
            self._lock,
            self._session.request(
                method, url, data=data if method == "POST" else None, headers=headers, allow_redirects=True
            ) as response,
        ):
            text = await response.text()
            final = response.url
            self._raise_for_status(response.status, final, text)
            ajax_location = response.headers.get("Ajax-Location")
        if not self.is_portal(final) or (ajax_location and not self.is_portal(page.resolve(ajax_location))):
            raise NotLoggedInError("The session has expired")
        if not text.lstrip().startswith("<"):
            return AjaxResponse("<ajax-response></ajax-response>")
        if "<ajax-response" not in text[:200]:
            raise NotLoggedInError("The portal answered with a page instead of an AJAX response")
        return AjaxResponse(text)

    async def ajax_page(
        self,
        page: Page,
        url: URL,
        *,
        data: Mapping[str, str] | list[tuple[str, str]] | None = None,
        method: str = "POST",
    ) -> Page:
        """Make a Wicket AJAX call that answers with a redirect, and load the page it points to.

        Parameters
        ----------
        page: :class:`Page`
            The page the call belongs to.
        url: :class:`yarl.URL`
            The behaviour's URL.
        data: Mapping[:class:`str`, :class:`str`] | list[tuple[:class:`str`, :class:`str`]] | :data:`None`
            Form fields to send.
        method: :class:`str`
            ``POST`` or ``GET``.

        Returns
        -------
        :class:`Page`
            The page after the call. If the call did not redirect, ``page`` is loaded again.

        Raises
        ------
        :class:`NotLoggedInError`
            The session has expired.
        :class:`HTTPError`
            The request failed.
        """
        response = await self.ajax(page, url, data=data, method=method)
        target = page.resolve(response.redirect) if response.redirect else page.url
        async with self._lock:
            return await self._get_page(target, page.url)

    async def load_lazy(self, page: Page, url: URL, container_id: str) -> AjaxResponse:
        """Load a panel that the portal fills in after the page is shown.

        Parameters
        ----------
        page: :class:`Page`
            The page the panel is on.
        url: :class:`yarl.URL`
            The panel's AJAX URL, from :meth:`Page.lazy_loaders`.
        container_id: :class:`str`
            The ``id`` of the panel's element.

        Returns
        -------
        :class:`AjaxResponse`
            The panel's content.

        Raises
        ------
        :class:`NotLoggedInError`
            The session has expired.
        :class:`HTTPError`
            The request failed.
        """
        container = page.tree.css_first(f"#{container_id}")
        target = container.css_first("tbody[id]") if container is not None else None
        argument = target.id if target is not None and target.id else container_id
        data = {
            "arg0": json.dumps([argument]),
            "arg1": "[]",
            "argCount": "2",
            "methodName": "onScroll",
            "callId": "1",
        }
        return await self.ajax(page, url, data=data)

    async def download(self, url: URL) -> tuple[bytes, str | None]:
        """Download a file, such as a document.

        Parameters
        ----------
        url: :class:`yarl.URL`
            The file's URL.

        Returns
        -------
        tuple[:class:`bytes`, :class:`str` | :data:`None`]
            The file's contents and its name, if the portal sent one.

        Raises
        ------
        :class:`NotLoggedInError`
            The session has expired.
        :class:`HTTPError`
            The request failed.
        """
        async with self._lock, self._session.get(url, allow_redirects=True, headers=self._navigation_headers()) as response:
            body = await response.read()
            self._raise_for_status(response.status, response.url, body[:500].decode(errors="replace"))
            if not self.is_portal(response.url):
                raise NotLoggedInError("The session has expired")
            return body, response.content_disposition.filename if response.content_disposition else None

    @staticmethod
    def _navigation_headers() -> dict[str, str]:
        # Wicket's resource isolation policy rejects requests without the fetch metadata a browser sends.
        return {
            "Sec-Fetch-Site": "same-origin",
            "Sec-Fetch-Mode": "navigate",
            "Sec-Fetch-Dest": "document",
            "Sec-Fetch-User": "?1",
        }

    def _fetch_headers(self, page: Page) -> dict[str, str]:
        origin = str(self.base_url.origin())
        return {
            "Sec-Fetch-Site": "same-origin",
            "Sec-Fetch-Mode": "cors",
            "Sec-Fetch-Dest": "empty",
            "Origin": origin,
            "Referer": str(page.url),
        }

    @staticmethod
    def _raise_for_status(status: int, url: URL, text: str) -> None:
        if status >= 400:
            raise HTTPError(status, str(url), text)

    def export_session(self) -> list[SessionCookie]:
        """Export the cookies of the portal and its sign-in hosts.

        Returns
        -------
        list[:class:`SessionCookie`]
            The cookies.
        """
        cookies: list[SessionCookie] = []
        for morsel in self._session.cookie_jar:
            expires: float | None = None
            if morsel["max-age"]:
                expires = time.time() + int(morsel["max-age"])
            elif morsel["expires"]:
                try:
                    expires = time.mktime(time.strptime(morsel["expires"], "%a, %d-%b-%Y %H:%M:%S %Z"))
                except ValueError:
                    expires = None
            cookies.append(SessionCookie(morsel.key, morsel.value, morsel["domain"], morsel["path"] or "/", expires))
        return cookies

    def restore_session(self, cookies: list[SessionCookie]) -> None:
        """Load cookies into the session.

        Parameters
        ----------
        cookies: list[:class:`SessionCookie`]
            Cookies from :meth:`export_session`, a browser or :meth:`parse_cookie_header`.
        """
        for cookie in cookies:
            morsel: SimpleCookie = SimpleCookie()
            morsel[cookie.name] = cookie.value
            morsel[cookie.name]["domain"] = cookie.domain
            morsel[cookie.name]["path"] = cookie.path
            self._session.cookie_jar.update_cookies(morsel, URL.build(scheme="https", host=cookie.domain))

    def parse_cookie_header(self, header: str) -> list[SessionCookie]:
        """Turn a ``Cookie`` header copied from a browser into cookies for the portal.

        Parameters
        ----------
        header: :class:`str`
            The header's value, such as ``JSESSIONID=abc; other=def``.

        Returns
        -------
        list[:class:`SessionCookie`]
            One cookie per name.
        """
        host = self.base_url.host or ""
        cookies: list[SessionCookie] = []
        for part in header.removeprefix("Cookie:").split(";"):
            name, sep, value = part.strip().partition("=")
            if sep and name:
                cookies.append(SessionCookie(name, value, host))
        return cookies

    def has_session_cookie(self) -> bool:
        """Check whether the client has any cookie for the portal.

        Returns
        -------
        :class:`bool`
            :data:`True` if a cookie for the portal exists. It may have expired.
        """
        return bool(self._session.cookie_jar.filter_cookies(self.base_url))


def auto_submit_form(url: URL, text: str) -> tuple[URL, dict[str, str]] | None:
    """Find a form that a browser would submit on its own, such as a SAML response.

    Parameters
    ----------
    url: :class:`yarl.URL`
        The URL of the page.
    text: :class:`str`
        The HTML of the page.

    Returns
    -------
    tuple[:class:`yarl.URL`, dict[:class:`str`, :class:`str`]] | :data:`None`
        The form's target and fields, or :data:`None` if the page has no such form.
    """
    tree = HTMLParser(text)
    for form in tree.css("form"):
        fields = {
            str(field.attributes.get("name")): str(field.attributes.get("value") or "")
            for field in form.css("input[name]")
            if field.attributes.get("type", "hidden") == "hidden"
        }
        if not ({"SAMLResponse", "SAMLRequest", "wresult", "code", "id_token"} & fields.keys()):
            continue
        action = form.attributes.get("action") or str(url)
        return url.join(URL(action, encoded=True)), fields
    if url.host in _LOGIN_HOSTS:
        return None
    return None
