# eduarte.py

An unofficial Python library for the **Eduarte student portal** (Studentenportaal), the website ROC colleges such as
Talnet (ROC van Amsterdam / ROC Flevoland) use for timetables, attendance, grades and internships. Read your agenda,
attendance, results, dossier and internship logbook, all from Python.

It's async, fully typed, returns [msgspec](https://jcristharif.com/msgspec/) structs, and works with Python 3.12 and later.

> [!WARNING]
> The portal has no official API. This library reads the same pages your browser does, so it can break when the
> portal changes. It only reads: it never signs up for tests, edits your logbook or changes your profile.

## Installation

```bash
pip install "eduarte.py @ git+https://github.com/Soheab/eduarte.py"
```

Optional extras:

- `speedups` makes requests a little faster.
- `browser` adds Playwright for `login_with_browser()` (run `playwright install chromium` afterwards, or use an
  installed Chrome or Edge with `channel=`).

## Getting started

```python
import asyncio

import eduarte


async def main() -> None:
    async with eduarte.Client() as client:
        await client.auth.login_with_browser()

        for appointment in await client.agenda.week():
            print(appointment.date, appointment.start, appointment.title, appointment.location)


asyncio.run(main())
```

The client uses Talnet's portal by default. Other schools on Eduarte have their own address:

```python
client = eduarte.Client(base_url="https://myschool-student.educus.nl")
```

## Logging in: `client.auth`

You sign in to the portal with your school's Microsoft account, usually with a second step in the Authenticator app.
There are three ways to log in.

**1. In a browser window** (recommended). This opens a browser, you sign in as usual, and the session is copied
into the client. Your password never passes through this library.

```python
await client.auth.login_with_browser(username="123456@talnet.nl", channel="msedge")
```

**2. With a saved session.** Save the session once and reuse it later, so you don't have to sign in every time.
Anyone with these cookies can use your account, so keep them safe.

```python
import json

cookies = client.auth.export_session()
data = json.dumps([cookie.to_dict() for cookie in cookies])

# later
client.auth.restore_session([eduarte.SessionCookie.from_dict(item) for item in json.loads(data)])
print(await client.auth.is_logged_in())
```

You can also paste the `Cookie` header from your browser's developer tools (Network tab, any request to the portal):

```python
client.auth.restore_cookie_header("JSESSIONID=...; ...")
```

When the portal session expires but Microsoft still remembers you, the client signs in again on its own.

**3. With a username and password** (experimental). This fills in Microsoft's sign-in pages for you. Pass an `mfa`
function to handle the second step:

```python
async def second_step(prompt: eduarte.MFAPrompt) -> str | None:
    if prompt.kind == "approve":
        print("Approve the sign-in in the Authenticator app.", prompt.number or "")
        return None
    return input(f"Code sent to {prompt.display}: ")


await client.auth.login("123456@talnet.nl", "my-password", mfa=second_step)
```

## What you can do

The client groups its methods the same way as the portal's menu.

### Agenda: `client.agenda`

```python
week = await client.agenda.week()  # this week; pass a date for another week
today = await client.agenda.today()
term = await client.agenda.between(datetime.date(2026, 9, 1), datetime.date(2026, 10, 31))

lesson = await client.agenda.lesson(week[0])  # teachers, groups and homework
print(lesson.teachers, lesson.homework)
```

### Attendance: `client.attendance`

```python
overview = await client.attendance.overview(datetime.date(2026, 9, 1), datetime.date(2026, 11, 13))
for total in overview.totals:
    print(total.category, total.hours)
for record in overview.records:
    print(record.date, record.lesson_hour, record.status)

details = await client.attendance.record_details(overview.records[0])  # who registered it

absence = await client.attendance.absence(period=eduarte.AbsencePeriod.SCHOOL_YEAR)
print(absence.hours_absent, absence.percentage_authorised)
```

### Results: `client.results`

```python
for row in await client.results.matrix():
    print(row.subject, [grade.value for grade in row.grades], row.average)

details = await client.results.grade_details(row.grades[0])  # weight, date and attempts

for section in await client.results.overview():
    for subject in section.subjects:
        print(section.title, subject.name, subject.average, subject.status)

nederlands = await client.results.subject("Nederlands")
for test in nederlands.tests:
    print(test.name, test.grade)

progress = await client.results.progress()
```

### Study: `client.study`

```python
programmes = await client.study.programmes()
groups = await client.study.groups()
subjects = await client.study.subjects()
electives = await client.study.electives()

documents = await client.study.documents()
content, filename = await client.study.download_document(documents[0])

for entry in await client.study.dossier():
    item = await client.study.dossier_item(entry)
    print(entry.date, entry.title, item.fields.get("Samenvatting"))
```

### Internships: `client.internships`

```python
for placement in await client.internships.placements():
    print(placement.company, placement.status, placement.hours)

info = await client.internships.info(placement)
logbook = await client.internships.logbook(placement)
for week in logbook:
    for day in week.days:
        if not day.is_empty:
            print(day.date, day.hours, day.status)
```

### Worklist and profile

```python
items = await client.worklist.items()
details = await client.profile.personal_details()
school = await client.profile.school()
```

## Errors

Every error inherits from `eduarte.EduarteError`:

- `NotLoggedInError`: the session expired and Microsoft wants you to sign in again.
- `AuthenticationError` / `MFARequiredError`: logging in failed or needs a second step.
- `HTTPError`: the portal answered with an error status.
- `PageExpiredError`: the portal forgot the page a request was made on.
- `ParseError`: a page looked different than expected, which usually means the portal changed.

## License

MIT
