from __future__ import annotations

from typing import TYPE_CHECKING

from yarl import URL

from ..errors import AuthenticationError
from ..http import SessionCookie

if TYPE_CHECKING:
    from ..http import HTTPClient

__all__ = ("browser_login",)


async def browser_login(
    http: HTTPClient,
    *,
    username: str | None = None,
    channel: str | None = None,
    headless: bool = False,
    timeout: float = 300.0,
) -> None:
    """Open a browser window, let the user sign in, and copy the session into the client.

    Needs the ``browser`` extra (Playwright). The password is typed by the user in the browser and never passes
    through this library.

    Parameters
    ----------
    http: :class:`HTTPClient`
        The client to copy the session into.
    username: :class:`str` | :data:`None`
        Fill in the account name on Microsoft's sign-in page.
    channel: :class:`str` | :data:`None`
        Use an installed browser instead of Playwright's own, such as ``chrome`` or ``msedge``.
    headless: :class:`bool`
        Whether to hide the window. Only useful when the identity provider remembers the user.
    timeout: :class:`float`
        How long to wait for the sign-in, in seconds.

    Raises
    ------
    :class:`AuthenticationError`
        Playwright is not installed, or the sign-in did not finish in time.
    """
    try:
        from playwright.async_api import Error as PlaywrightError  # ruff: ignore[import-outside-top-level]
        from playwright.async_api import async_playwright  # ruff: ignore[import-outside-top-level]
    except ImportError as exc:
        raise AuthenticationError('Install the browser extra: pip install "eduarte.py[browser]"') from exc

    host = http.base_url.host
    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(headless=headless, channel=channel)
        try:
            context = await browser.new_context()
            page = await context.new_page()
            await page.goto(str(http.base_url))
            if username and "login.microsoftonline.com" in page.url:
                field = page.locator('input[name="loginfmt"]')
                if await field.count():
                    await field.fill(username)
            try:
                await page.wait_for_url(lambda url: URL(url).host == host, timeout=timeout * 1000)
                await page.wait_for_selector("nav.navigation", timeout=timeout * 1000)
            except PlaywrightError as exc:
                raise AuthenticationError("The sign-in did not finish in time") from exc
            cookies = await context.cookies()
        finally:
            await browser.close()

    http.restore_session(
        [
            SessionCookie(
                cookie.get("name", ""),
                cookie.get("value", ""),
                cookie.get("domain", ""),
                cookie.get("path", "/"),
                expires if (expires := cookie.get("expires", -1)) > 0 else None,
            )
            for cookie in cookies
        ]
    )
