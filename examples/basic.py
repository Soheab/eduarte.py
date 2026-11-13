from __future__ import annotations

import asyncio
import json
import pathlib

import eduarte

SESSION_FILE = pathlib.Path("session.json")


def load_session() -> list[eduarte.SessionCookie]:
    if not SESSION_FILE.exists():
        return []
    saved: list[eduarte.SessionCookieData] = json.loads(SESSION_FILE.read_text(encoding="utf-8"))
    return [eduarte.SessionCookie.from_dict(item) for item in saved]


def save_session(cookies: list[eduarte.SessionCookie]) -> None:
    SESSION_FILE.write_text(json.dumps([cookie.to_dict() for cookie in cookies]), encoding="utf-8")


async def main() -> None:
    async with eduarte.Client() as client:
        client.auth.restore_session(await asyncio.to_thread(load_session))
        if not await client.auth.is_logged_in():
            await client.auth.login_with_browser()
        await asyncio.to_thread(save_session, client.auth.export_session())

        print(await client.profile.greeting())
        for appointment in await client.agenda.week():
            print(f"  {appointment.date} {appointment.start}-{appointment.end}  {appointment.title}  {appointment.location}")

        for row in await client.results.matrix():
            print(f"  {row.subject:<40} {' '.join(grade.value for grade in row.grades)}")


if __name__ == "__main__":
    asyncio.run(main())
