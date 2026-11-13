from __future__ import annotations

import asyncio
import getpass
import json
import os
import pathlib
import sys

import eduarte

# Signs in with your school's Microsoft account and saves the session to session.json.
#
#   python examples/login.py              username/password (asks for anything not in the environment)
#   python examples/login.py --browser    sign in in a browser window instead
#
# Set EDUARTE_USERNAME (and optionally EDUARTE_PASSWORD) to skip the prompts. The password is only sent to Microsoft.

SESSION_FILE = pathlib.Path("session.json")


async def second_step(prompt: eduarte.MFAPrompt) -> str | None:
    if prompt.kind == "approve":
        if prompt.number:
            print(f"Open the Authenticator app and enter {prompt.number} to approve the sign-in.")
        else:
            print("Approve the sign-in in the Authenticator app.")
        return None
    where = f" (sent to {prompt.display})" if prompt.display else ""
    return await asyncio.to_thread(input, f"Verification code{where}: ")


def save_session(cookies: list[eduarte.SessionCookie]) -> None:
    SESSION_FILE.write_text(json.dumps([cookie.to_dict() for cookie in cookies]), encoding="utf-8")


USERNAME = os.environ.get("EDUARTE_USERNAME")
PASSWORD = os.environ.get("EDUARTE_PASSWORD")


async def main() -> None:
    async with eduarte.Client() as client:
        if "--browser" in sys.argv:
            await client.auth.login_with_browser(username=USERNAME)
        else:
            username = USERNAME or await asyncio.to_thread(input, "School account: ")
            password = PASSWORD or await asyncio.to_thread(getpass.getpass, "Password: ")
            await client.auth.login(username.strip(), password, mfa=second_step)

        if not await client.auth.is_logged_in():
            sys.exit("Signing in did not work.")
        await asyncio.to_thread(save_session, client.auth.export_session())
        print(await client.profile.greeting())
        print(f"Session saved to {SESSION_FILE}")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except eduarte.AuthenticationError as exc:
        if exc.page:
            pathlib.Path("signin-debug.html").write_text(exc.page, encoding="utf-8")
            print("Saved the page it stopped on to signin-debug.html")
        sys.exit(f"Signing in failed: {exc}")
