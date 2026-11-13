from __future__ import annotations

__all__ = (
    "AuthenticationError",
    "EduarteError",
    "HTTPError",
    "MFARequiredError",
    "NotLoggedInError",
    "PageExpiredError",
    "ParseError",
)


class EduarteError(Exception):
    """The base class of every error this library raises.

    Catch it to handle any error from this library at once.
    """


class HTTPError(EduarteError):
    """The portal answered with an HTTP error status, such as 404 or 500.

    Parameters
    ----------
    status: :class:`int`
        The HTTP status code.
    url: :class:`str`
        The URL of the request.
    body: :class:`str`
        The body of the response.

    Attributes
    ----------
    status: :class:`int`
        The HTTP status code.
    url: :class:`str`
        The URL of the request.
    body: :class:`str`
        The body of the response.
    """

    def __init__(self, status: int, url: str, body: str) -> None:
        self.status = status
        self.url = url
        self.body = body
        super().__init__(f"HTTP {status} for {url}: {body[:200]}")


class NotLoggedInError(EduarteError):
    """The portal sent the client to the sign-in page.

    The session has expired or was never started. Log in again with one of the methods on :class:`AuthClient`.
    """


class AuthenticationError(EduarteError):
    """Logging in failed.

    This usually means the username or password is wrong, but it is also raised when the sign-in page asks for
    something the library does not support.

    Parameters
    ----------
    message: :class:`str`
        What went wrong.
    url: :class:`str` | :data:`None`
        The sign-in page the error happened on, if known.
    page: :class:`str` | :data:`None`
        The HTML of that page, if known. Useful when reporting a problem; it holds no password.

    Attributes
    ----------
    url: :class:`str` | :data:`None`
        The sign-in page the error happened on, if known.
    page: :class:`str` | :data:`None`
        The HTML of that page, if known.
    """

    def __init__(self, message: str, *, url: str | None = None, page: str | None = None) -> None:
        self.url = url
        self.page = page
        super().__init__(message)


class MFARequiredError(AuthenticationError):
    """The sign-in needs a second factor, but no way to provide it was given.

    Pass an ``mfa`` callback to :meth:`AuthClient.login`, or log in with :meth:`AuthClient.login_with_browser`.
    """


class PageExpiredError(EduarteError):
    """The portal no longer knows the page a request was made on, even after loading it again.

    The portal keeps only a limited number of recent pages per session. The library reloads a page once when this
    happens, so this error usually means the portal is overloaded or changed.
    """


class ParseError(EduarteError):
    """A page did not look the way the library expected.

    This usually means the portal changed its layout. Please report it, including the page it happened on.
    """
