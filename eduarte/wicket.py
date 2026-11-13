from __future__ import annotations

import html as html_lib
import json
import re
import xml.etree.ElementTree as ET
from functools import cached_property
from typing import Final

from selectolax.lexbor import LexborHTMLParser as HTMLParser
from selectolax.lexbor import LexborNode as Node
from yarl import URL

from .errors import ParseError

__all__ = (
    "AjaxResponse",
    "Page",
    "ajax_clicks",
    "form_field",
    "location_clicks",
    "page_version",
    "sidebar_field",
    "wrap_fragment",
)


def sidebar_field(index: int, *, panel: int = 0) -> tuple[str, str]:
    """The component path and form name of field ``index`` in a sidebar filter form.

    Parameters
    ----------
    index: :class:`int`
        The field's position in the form.
    panel: :class:`int`
        The sidebar panel the form is on.

    Returns
    -------
    tuple[:class:`str`, :class:`str`]
        The component path (for :meth:`Page.behavior_url`) and the form field's name.
    """
    component = (
        f"sidebar-sidebarContent-{panel}-content-form-fieldset-fieldSetMarkup-inputFields-{index}"
        "-controlGroup-controlGroup_body-formField"
    )
    return component, form_field(index)


def form_field(index: int) -> str:
    """The form name of field ``index`` in a sidebar filter form.

    Parameters
    ----------
    index: :class:`int`
        The field's position in the form.

    Returns
    -------
    :class:`str`
        The field's name.
    """
    return f"fieldset:fieldSetMarkup:inputFields:{index}:controlGroup:controlGroup_body:formField"


_ATTRS_RE: Final = re.compile(r'\{"u":"(?P<u>[^"]+)"(?P<rest>(?:[^{}]|\{[^{}]*\})*)\}')
_ATTR_RE: Final = re.compile(r'"(?P<key>[a-z]{1,3})":(?P<value>"[^"]*"|true|false|\d+)')
_LOCATION_CLICK_RE: Final = re.compile(
    r"Wicket\.Event\.add\((?P<id>\w+), 'click',.*?window\.location\.href='(?P<u>[^']+)'", re.DOTALL
)
_HREF_RE: Final = re.compile(r'href="(\./[^"]+)"')


def wrap_fragment(html: str) -> str:
    """Wrap an HTML fragment so table rows survive parsing.

    Parameters
    ----------
    html: :class:`str`
        The fragment, such as a ``<tbody>`` from an AJAX response.

    Returns
    -------
    :class:`str`
        HTML that parses into the same elements.
    """
    start = html.lstrip()[:7].lower()
    if start.startswith(("<tbody", "<tr", "<thead")):
        return f"<table>{html}</table>"
    return f"<div>{html}</div>"


def location_clicks(script: str) -> dict[str, str]:
    """Find elements that load another page when clicked.

    Parameters
    ----------
    script: :class:`str`
        HTML or JavaScript that binds the click handlers.

    Returns
    -------
    dict[:class:`str`, :class:`str`]
        The URL each element loads, by element ``id``. The URLs are relative, as written.
    """
    return {match["id"]: html_lib.unescape(match["u"]) for match in _LOCATION_CLICK_RE.finditer(script)}


def ajax_clicks(script: str) -> dict[str, str]:
    """Find elements that make an AJAX call when clicked.

    Parameters
    ----------
    script: :class:`str`
        HTML or JavaScript that binds the click handlers.

    Returns
    -------
    dict[:class:`str`, :class:`str`]
        The AJAX URL of each element, by element ``id``. The URLs are relative, as written.
    """
    found: dict[str, str] = {}
    for match in _ATTRS_RE.finditer(script):
        rest = match["rest"]
        element = re.search(r'"c":"(\w+)"', rest)
        if element and '"e":"click"' in rest:
            found[element[1]] = match["u"]
    return found


def page_version(url: URL) -> int | None:
    """Get the Wicket page version from a page URL.

    Wicket puts it first in the query string, as in ``/agenda?17`` or ``/l-123?14&op=13``.

    Parameters
    ----------
    url: :class:`yarl.URL`
        The URL of a page.

    Returns
    -------
    :class:`int` | :data:`None`
        The page version, or :data:`None` if the URL has none.
    """
    first = url.raw_query_string.split("&", 1)[0]
    head = first.split("-", 1)[0]
    return int(head) if head.isdigit() else None


class Page:
    """A page of the portal as the server rendered it.

    Every page view gets a version number (``N`` in ``/agenda?N``). Links and AJAX calls on the page only work with that
    version, so the page keeps track of it.

    Parameters
    ----------
    url: :class:`yarl.URL`
        The URL the page was loaded from, after redirects.
    html: :class:`str`
        The page's HTML.
    base_url: :class:`yarl.URL`
        The portal's base URL.

    Attributes
    ----------
    url: :class:`yarl.URL`
        The URL the page was loaded from, after redirects.
    html: :class:`str`
        The page's HTML.
    version: :class:`int`
        The page version.
    """

    def __init__(self, url: URL, html: str, base_url: URL) -> None:
        version = page_version(url)
        if version is None:
            raise ParseError(f"{url} has no page version")
        self.url: Final = url
        self.html: Final = html
        self.version: Final = version
        self._base_url = base_url

    @cached_property
    def tree(self) -> HTMLParser:
        """The parsed HTML.

        Returns
        -------
        :class:`selectolax.lexbor.LexborHTMLParser`
            The parsed document.
        """
        return HTMLParser(self.html)

    @property
    def path(self) -> str:
        """The page's path relative to the portal root, such as ``studie/dossier``.

        Returns
        -------
        :class:`str`
            The path without a leading slash.
        """
        base = self._base_url.path.rstrip("/")
        return self.url.path.removeprefix(base).lstrip("/")

    @property
    def ajax_base(self) -> str:
        """The value of the ``Wicket-Ajax-BaseURL`` header for requests made on this page.

        Returns
        -------
        :class:`str`
            The path and page version, such as ``agenda?17``.
        """
        return f"{self.path}?{self.version}"

    def resolve(self, relative: str) -> URL:
        """Resolve a URL written in the page, such as ``./agenda?17-1.0-filter-datum&op=17``.

        Parameters
        ----------
        relative: :class:`str`
            The URL as it appears in the page.

        Returns
        -------
        :class:`yarl.URL`
            The absolute URL.
        """
        return self.url.join(URL(html_lib.unescape(relative), encoded=True))

    @cached_property
    def _behaviors(self) -> list[tuple[str, dict[str, object]]]:
        found: list[tuple[str, dict[str, object]]] = []
        for match in _ATTRS_RE.finditer(self.html):
            attrs: dict[str, object] = {"u": match["u"]}
            for attr in _ATTR_RE.finditer(match["rest"]):
                attrs.setdefault(attr["key"], json.loads(attr["value"]))
            if '"dep":' in match["rest"]:
                attrs["dep"] = True
            found.append((match["u"], attrs))
        return found

    def behavior_url(self, component: str) -> URL | None:
        """Find the AJAX URL of a component on this page.

        Parameters
        ----------
        component: :class:`str`
            The end of the component path, such as ``filter-datum`` or ``voortgangCont-studievoortgang``.

        Returns
        -------
        :class:`yarl.URL` | :data:`None`
            The URL, or :data:`None` if the page has no such component.
        """
        pattern = re.compile(rf"\?\d+-\d+\.\d*-{re.escape(component)}&")
        for url, _ in self._behaviors:
            if pattern.search(url):
                return self.resolve(url)
        for href in _HREF_RE.findall(self.html):
            if pattern.search(html_lib.unescape(href)):
                return self.resolve(href)
        return None

    def build_url(self, component: str, *, render: str = "1.0") -> URL:
        """Build the URL of a component that the page does not list, such as an item in a lazily loaded panel.

        Parameters
        ----------
        component: :class:`str`
            The component path.
        render: :class:`str`
            The render count and behaviour index, such as ``1.0``.

        Returns
        -------
        :class:`yarl.URL`
            The URL.
        """
        name = self.url.path.rsplit("/", 1)[-1]
        return self.resolve(f"./{name}?{self.version}-{render}-{component}&op={self.version}")

    def require_behavior(self, component: str) -> URL:
        """Like :meth:`behavior_url`, but raise when the component is missing.

        Parameters
        ----------
        component: :class:`str`
            The end of the component path.

        Returns
        -------
        :class:`yarl.URL`
            The URL.

        Raises
        ------
        :class:`ParseError`
            The page has no such component.
        """
        url = self.behavior_url(component)
        if url is None:
            raise ParseError(f"{self.path} has no component {component!r}")
        return url

    def click_url(self, element_id: str) -> tuple[URL, bool] | None:
        """Find what happens when an element is clicked.

        Parameters
        ----------
        element_id: :class:`str`
            The ``id`` of the element.

        Returns
        -------
        tuple[:class:`yarl.URL`, :class:`bool`] | :data:`None`
            The URL and whether it is an AJAX call (:data:`True`) or a normal page load (:data:`False`), or
            :data:`None` if the element has no click handler.
        """
        for url, attrs in self._behaviors:
            if attrs.get("c") == element_id and attrs.get("e") == "click":
                return self.resolve(url), True
        for match in _LOCATION_CLICK_RE.finditer(self.html):
            if match["id"] == element_id:
                return self.resolve(match["u"]), False
        return None

    def lazy_loaders(self) -> list[tuple[URL, str]]:
        """Find the panels that load their content after the page is shown.

        Returns
        -------
        list[tuple[:class:`yarl.URL`, :class:`str`]]
            The AJAX URL and container element ``id`` of each panel.
        """
        loaders: list[tuple[URL, str]] = []
        for url, attrs in self._behaviors:
            if attrs.get("m") == "POST" and not ({"e", "f", "dep"} & attrs.keys()) and isinstance(attrs.get("c"), str):
                loaders.append((self.resolve(url), str(attrs["c"])))
        return loaders

    def css(self, selector: str) -> list[Node]:
        """Select elements in the page.

        Parameters
        ----------
        selector: :class:`str`
            A CSS selector.

        Returns
        -------
        list[:class:`selectolax.lexbor.LexborNode`]
            The matching elements.
        """
        return self.tree.css(selector)


class AjaxResponse:
    """The answer to a Wicket AJAX request.

    Parameters
    ----------
    text: :class:`str`
        The XML body of the response.

    Attributes
    ----------
    components: dict[:class:`str`, :class:`str`]
        The new HTML for each replaced element, by element ``id``.
    redirect: :class:`str` | :data:`None`
        The URL the portal wants the browser to go to, if any.
    scripts: list[:class:`str`]
        The JavaScript the portal wants the browser to run.
    """

    def __init__(self, text: str) -> None:
        self.components: dict[str, str] = {}
        self.redirect: str | None = None
        self.scripts: list[str] = []
        try:
            root = ET.fromstring(text)
        except ET.ParseError as exc:
            raise ParseError(f"Invalid AJAX response: {text[:200]}") from exc
        for element in root:
            body = element.text or ""
            if element.tag == "component":
                self.components[element.get("id", "")] = body
            elif element.tag == "redirect":
                self.redirect = body.strip()
            elif element.tag in {"evaluate", "priority-evaluate"}:
                self.scripts.append(body)

    @property
    def html(self) -> str:
        """All replaced HTML joined together.

        Returns
        -------
        :class:`str`
            The HTML of every component, in order.
        """
        return "".join(self.components.values())

    @property
    def tree(self) -> HTMLParser:
        """The replaced HTML, parsed.

        Returns
        -------
        :class:`selectolax.lexbor.LexborHTMLParser`
            The parsed HTML of every component.
        """
        return HTMLParser(wrap_fragment(self.html))
