from __future__ import annotations

import asyncio
import json
import re
import time
from collections.abc import Awaitable, Callable
from typing import TYPE_CHECKING, Any, Final, Literal

import msgspec
from yarl import URL

from ..errors import AuthenticationError, MFARequiredError
from ..http import auto_submit_form

if TYPE_CHECKING:
    from ..http import HTTPClient

__all__ = ("MFAHandler", "MFAPrompt", "microsoft_login")

_CONFIG_RE: Final = re.compile(r"\$Config=(\{.*?\});\s*$", re.MULTILINE | re.DOTALL)
_PUSH_METHODS: Final = ("PhoneAppNotification",)
_CODE_METHODS: Final = ("PhoneAppOTP", "OneWaySMS", "ConsolidatedTelephony")
_MAX_STEPS: Final = 20
_MAX_RELOADS: Final = 3
_POLL_INTERVAL: Final = 2.0
_POLL_LIMIT: Final = 60


class MFAPrompt(msgspec.Struct, frozen=True, kw_only=True):
    """What the second sign-in step asks for.

    Attributes
    ----------
    method: :class:`str`
        Microsoft's name for the method, such as ``PhoneAppNotification`` (approve in the Authenticator app),
        ``PhoneAppOTP`` (code from the app) or ``OneWaySMS`` (code by text message).
    kind: :class:`str`
        ``approve`` when the user must approve the sign-in on their phone, or ``code`` when the handler must return a
        code.
    display: :class:`str` | :data:`None`
        Where the request was sent, such as a masked phone number.
    number: :class:`str` | :data:`None`
        The number to type in the Authenticator app, when Microsoft uses number matching.
    """

    method: str
    kind: Literal["approve", "code"]
    display: str | None = None
    number: str | None = None


#: Called when the sign-in needs a second factor. For ``code`` prompts it must return the code; for ``approve``
#: prompts the return value is ignored and the library waits for the approval.
type MFAHandler = Callable[[MFAPrompt], Awaitable[str | None]]


def _config(html: str) -> dict[str, Any] | None:
    match = _CONFIG_RE.search(html)
    if match is None:
        return None
    try:
        data = json.loads(match[1])
    except json.JSONDecodeError:
        return None
    return data if isinstance(data, dict) else None  # pyright: ignore[reportUnknownVariableType]


async def microsoft_login(
    http: HTTPClient,
    username: str,
    password: str,
    *,
    mfa: MFAHandler | None = None,
    stay_signed_in: bool = True,
) -> None:
    """Sign in through Microsoft Entra ID the way a browser would.

    This is experimental: Microsoft changes its sign-in pages without notice, and schools can add steps (such as
    their own sign-in page) that this does not support.

    Parameters
    ----------
    http: :class:`HTTPClient`
        The client to sign in.
    username: :class:`str`
        The school account, such as ``123456@school.nl``.
    password: :class:`str`
        The account's password. It is only sent to Microsoft and is never stored.
    mfa: :class:`MFAHandler` | :data:`None`
        Called when a second factor is needed.
    stay_signed_in: :class:`bool`
        Whether to answer "yes" to "Stay signed in?", which lets the session be refreshed without a password later.

    Raises
    ------
    :class:`AuthenticationError`
        The username or password is wrong, or the sign-in asked for something unsupported.
    :class:`MFARequiredError`
        A second factor is needed and ``mfa`` was not given.
    :class:`HTTPError`
        A request failed.
    """
    session = http.session
    async with session.get(http.base_url, allow_redirects=True) as response:
        url, html = response.url, await response.text()
    reloads = 0
    last_post: tuple[URL, dict[str, str]] | None = None

    for _ in range(_MAX_STEPS):
        if http.is_portal(url):
            return
        form = auto_submit_form(url, html)
        if form is not None:
            async with session.post(form[0], data=form[1], allow_redirects=True) as response:
                url, html = response.url, await response.text()
            continue

        config = _config(html)
        if config is None:
            raise AuthenticationError(f"Unsupported sign-in page at {url.host}{url.path}", url=str(url), page=html)
        page_id = str(config.get("pgid") or "")
        if not page_id and config.get("iSessionPullType") and reloads < _MAX_RELOADS:
            # A page without a step only checks for an existing session. Its script sends the same request again to
            # urlPost (marked sso_reload): a GET for the first page, or the form that was just posted.
            reloads += 1
            reload_url = url.join(URL(str(config.get("urlPost") or ""), encoded=True)) if config.get("urlPost") else url
            if "sso_reload" not in reload_url.query_string.lower():
                reload_url = reload_url.update_query(sso_reload="true")
            if last_post is None:
                async with session.get(reload_url, allow_redirects=True) as response:
                    url, html = response.url, await response.text()
            else:
                async with session.post(reload_url, data=last_post[1], allow_redirects=True) as response:
                    url, html = response.url, await response.text()
            continue
        post_url = url.join(URL(str(config.get("urlPost") or ""), encoded=True))
        if page_id == "ConvergedSignIn":
            if last_post is not None:
                detail = _error_message(config)
                raise AuthenticationError(
                    "The username or password is wrong" + (f" ({detail})" if detail else ""), url=str(url), page=html
                )
            if config.get("urlFed") or config.get("sFedUrl"):
                raise AuthenticationError("This account signs in through another identity provider, which is not supported")
            data = _sign_in_fields(config, username, password)
        elif page_id == "KmsiInterrupt":
            data = {
                "LoginOptions": "1" if stay_signed_in else "3",
                "type": "28",
                "ctx": str(config.get("sCtx") or ""),
                "hpgrequestid": str(config.get("sessionId") or ""),
                "flowToken": str(config.get("sFT") or ""),
                "canary": str(config.get("canary") or ""),
                "i19": "1000",
            }
        elif page_id == "ConvergedTFA":
            data = await _second_factor(http, url, config, username, mfa)
            post_url = url.join(URL(str(config.get("urlPost") or "/common/SAS/ProcessAuth"), encoded=True))
        else:
            # Pages carry error codes even when nothing is wrong (50058 means "not signed in yet"), so they only
            # matter on a page this flow does not know.
            detail = _error_message(config)
            raise AuthenticationError(
                f"Unsupported sign-in step {page_id or 'unknown'!r} at {url.path}" + (f": {detail}" if detail else ""),
                url=str(url),
                page=html,
            )

        last_post = (post_url, data)
        async with session.post(post_url, data=data, allow_redirects=True) as response:
            url, html = response.url, await response.text()

    raise AuthenticationError("Sign-in did not finish", url=str(url), page=html)


def _error_message(config: dict[str, Any]) -> str | None:
    code = config.get("sErrorCode") or config.get("iErrorCode")
    if not code:
        return None
    message = config.get("strServiceExceptionMessage") or config.get("sErrTxt")
    return f"error {code}: {message}" if message else f"error {code}"


def _sign_in_fields(config: dict[str, Any], username: str, password: str) -> dict[str, str]:
    return {
        "i13": "0",
        "login": username,
        "loginfmt": username,
        "type": "11",
        "LoginOptions": "3",
        "passwd": password,
        "ps": "2",
        "canary": str(config.get("canary") or ""),
        "ctx": str(config.get("sCtx") or ""),
        "hpgrequestid": str(config.get("sessionId") or ""),
        "flowToken": str(config.get("sFT") or ""),
        "NewUser": "1",
        "fspost": "0",
        "i21": "0",
        "CookieDisclosure": "0",
        "IsFidoSupported": "0",
        "isSignupPost": "0",
        "i19": "10000",
    }


async def _second_factor(
    http: HTTPClient, url: URL, config: dict[str, Any], username: str, mfa: MFAHandler | None
) -> dict[str, str]:
    raw_proofs: list[Any] = config.get("arrUserProofs") or []
    proofs: list[dict[str, Any]] = [p for p in raw_proofs if isinstance(p, dict)]
    supported = [p for p in proofs if p.get("authMethodId") in {*_PUSH_METHODS, *_CODE_METHODS}]
    if not supported:
        raise AuthenticationError("None of this account's second-factor methods are supported")
    if mfa is None:
        raise MFARequiredError("A second factor is needed; pass an mfa handler or use login_with_browser()")
    proof = next((p for p in supported if p.get("isDefault")), supported[0])
    method = str(proof["authMethodId"])

    headers = {
        "canary": str(config.get("apiCanary") or ""),
        "hpgrequestid": str(config.get("sessionId") or ""),
        "client-request-id": str(config.get("correlationId") or ""),
        "hpgid": str(config.get("hpgid") or ""),
        "hpgact": str(config.get("hpgact") or ""),
        "Accept": "application/json",
    }
    begin_url = url.join(URL(str(config.get("urlBeginAuth") or "/common/SAS/BeginAuth"), encoded=True))
    end_url = url.join(URL(str(config.get("urlEndAuth") or "/common/SAS/EndAuth"), encoded=True))
    begin = await _json(
        http,
        begin_url,
        {"AuthMethodId": method, "Method": "BeginAuth", "ctx": config.get("sCtx"), "flowToken": config.get("sFT")},
        headers,
    )
    if not begin.get("Success"):
        raise AuthenticationError(f"Could not start the second factor: {begin.get('Message') or begin.get('ResultValue')}")

    is_push = method in _PUSH_METHODS
    prompt = MFAPrompt(
        method=method,
        kind="approve" if is_push else "code",
        display=str(proof.get("display")) if proof.get("display") else None,
        number=str(begin["Entropy"]) if begin.get("Entropy") else None,
    )
    code = await mfa(prompt)
    if not is_push and not code:
        raise MFARequiredError("No code was given")

    poll_start = int(time.time() * 1000)
    end: dict[str, Any] = {}
    for poll in range(1, _POLL_LIMIT + 1):
        payload: dict[str, Any] = {
            "Method": "EndAuth",
            "SessionId": begin.get("SessionId"),
            "FlowToken": begin.get("FlowToken"),
            "Ctx": begin.get("Ctx"),
            "AuthMethodId": method,
            "PollCount": poll,
        }
        if code and not is_push:
            payload["AdditionalAuthData"] = code
        end = await _json(http, end_url, payload, headers)
        if end.get("Success"):
            break
        if not is_push or end.get("ResultValue") not in {"AuthenticationPending", "NotProcessed", None}:
            raise AuthenticationError(f"The second factor failed: {end.get('Message') or end.get('ResultValue')}")
        await asyncio.sleep(_POLL_INTERVAL)
    else:
        raise AuthenticationError("The sign-in was not approved in time")

    return {
        "type": "19" if not is_push else "22",
        "request": str(end.get("Ctx") or begin.get("Ctx") or ""),
        "mfaLastPollStart": str(poll_start),
        "mfaLastPollEnd": str(int(time.time() * 1000)),
        "mfaAuthMethod": method,
        "otc": (code or "") if not is_push else "",
        "login": username,
        "flowToken": str(end.get("FlowToken") or ""),
        "hpgrequestid": str(config.get("sessionId") or ""),
        "sacxt": "",
        "hideSmsInMfaProofs": "false",
        "canary": str(config.get("canary") or ""),
        "i19": "10000",
    }


async def _json(http: HTTPClient, url: URL, payload: dict[str, Any], headers: dict[str, str]) -> dict[str, Any]:
    async with http.session.post(url, json=payload, headers=headers) as response:
        text = await response.text()
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise AuthenticationError(f"Unexpected answer from {url.host}: {text[:200]}") from exc
    return data if isinstance(data, dict) else {}  # pyright: ignore[reportUnknownVariableType]
