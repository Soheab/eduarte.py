# Agent instructions for eduarte.py

An unofficial async Python client for the Eduarte student portal (Talnet, `*.educus.nl`). Read this before changing
anything.

## How the portal works

- It is a server-rendered Apache Wicket app. There is no JSON API: pages are HTML and partial updates are Wicket AJAX
  calls that answer with `<ajax-response>` XML (`<component>`, `<redirect>`, `<evaluate>`).
- Every page view gets a version (`/agenda?17`). Links and AJAX URLs only work for that version; a stale version gives
  403. Always load the page first and use the URLs it contains (`Page.behavior_url`, `Page.click_url`).
- Lists that load after the page (`Page.lazy_loaders`) need `methodName=onScroll` with the tbody id
  (`HTTPClient.load_lazy`). Without that body the portal answers with an empty `<ajax-response>`.
- Filters are remembered per session. Methods that change a view (such as the agenda's list view) switch it back.
- Sign-in is SAML through Microsoft Entra. `HTTPClient.follow_sso` submits automatic SAML forms.
- `captures/` (not committed) has notes from the network captures.

## Rules

- Only read. Never call anything that signs up for tests or electives, edits the logbook, changes contact details,
  sets up two-factor authentication, or logs out, as a test.
- Never log in with the owner's password yourself. Live checks use a session the owner provides.
- Models are `msgspec.Struct` with `frozen=True, kw_only=True`. Parsers in `eduarte/parsers.py` are pure functions.
- Sub-clients take `parent` positional-only and store the HTTP client as `self.__http`.
- Line length 125. numpy-style docstrings with Sphinx roles, as in mijndak.py. Dutch terms in italics at the end of
  attribute descriptions.
- Don't add dependencies without asking. Don't commit `tests/`, `captures/`, `.env` or session files.

## Checks

1. `uvx ruff check .` and `uvx ruff format --check .`
2. `uv run --with-editable . --with pyright --with playwright --with pytest pyright eduarte tests`
3. `pytest` on 3.12 to 3.15: `uv run --isolated --python 3.1X --with-editable . --with pytest --with pytest-asyncio pytest -q`
