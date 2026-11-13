from __future__ import annotations

import datetime as dt
import re
from decimal import Decimal
from typing import TYPE_CHECKING, Final

from selectolax.lexbor import LexborHTMLParser as HTMLParser

from ._parsing import (
    WEEKDAYS,
    clean,
    definition_dict,
    definition_list,
    lines,
    optional,
    parse_date,
    parse_decimal,
    parse_int,
    parse_times,
    text,
)
from .models import (
    AbsenceSummary,
    Appointment,
    AppointmentDetails,
    Attempt,
    AttendanceOverview,
    AttendanceRecord,
    AttendanceRecordDetails,
    AttendanceTotal,
    Document,
    DossierEntry,
    DossierItem,
    Elective,
    Grade,
    GradeDetails,
    Group,
    Lesson,
    LogbookDay,
    LogbookWeek,
    MatrixRow,
    PersonalDetails,
    Placement,
    PlacementInfo,
    Programme,
    ProgressRow,
    ResultSection,
    School,
    Subject,
    SubjectResult,
    SubjectResults,
    TestResult,
    WorklistItem,
)
from .wicket import wrap_fragment

if TYPE_CHECKING:
    from selectolax.lexbor import LexborNode as Node

__all__ = (
    "parse_absence_summary",
    "parse_agenda_list",
    "parse_appointment_details",
    "parse_attendance_overview",
    "parse_attendance_record_details",
    "parse_documents",
    "parse_dossier",
    "parse_dossier_item",
    "parse_electives",
    "parse_grade_details",
    "parse_groups",
    "parse_homework",
    "parse_lesson",
    "parse_logbook",
    "parse_matrix",
    "parse_personal_details",
    "parse_placement_info",
    "parse_placements",
    "parse_programmes",
    "parse_progress",
    "parse_result_sections",
    "parse_school",
    "parse_subject_results",
    "parse_subjects",
    "parse_table",
    "parse_worklist",
    "weekday_name",
)

_ZERO: Final = Decimal(0)
_HOURS_RE: Final = re.compile(r"\((\d+)\s*uur\)")
_DUTCH_DAYS: Final = ("maandag", "dinsdag", "woensdag", "donderdag", "vrijdag", "zaterdag", "zondag")
_DONUT_RE: Final = re.compile(r"(?:draw|update)ChartJsDonutChart\('(\w+)',\s*(?:\{.*?data:\s*)?\[([^\]]*)\]", re.DOTALL)
_WEEK_RE: Final = re.compile(r"Week\s+(\d+)")
_LESSON_ID_RE: Final = re.compile(r"/l-(\d+)")
_DOSSIER_META_RE: Final = re.compile(r"^(?P<date>.*?)\s+door\s+(?P<author>.+)$")
_PERIOD_RE: Final = re.compile(
    r"(?:Van|Actief vanaf)\s+(\d{1,2}-\d{1,2}-\d{4})(?:\s+tot\s+(\d{1,2}-\d{1,2}-\d{4}))?(?:\s+op\s+(.+?))?\.?$"
)


def _tree(html: str | HTMLParser) -> HTMLParser:
    if isinstance(html, HTMLParser):
        return html
    start = html.lstrip()[:7].lower()
    return HTMLParser(wrap_fragment(html) if start.startswith(("<tbody", "<tr")) else html)


def parse_table(node: Node | None, headings: list[str] | None = None) -> list[dict[str, str]]:
    """Read a table into one dictionary per row, keyed by the column headings.

    Rows that only say there are no results are skipped. Pass ``headings`` when ``node`` has no ``<thead>``.
    """
    if node is None:
        return []
    headings = headings or [text(th) for th in node.css("thead th")]
    rows: list[dict[str, str]] = []
    for tr in node.css("tbody tr"):
        cells = tr.css("td")
        if len(cells) == 1 and cells[0].attributes.get("colspan"):
            continue
        rows.append(
            {(headings[i] if i < len(headings) and headings[i] else str(i)): text(cell) for i, cell in enumerate(cells)}
        )
    return rows


def parse_agenda_list(html: str | HTMLParser, *, year: int | None = None) -> list[Appointment]:
    """Parse the agenda in list view (``Lijst``)."""
    tree = _tree(html)
    appointments: list[Appointment] = []
    current: dt.date | None = None
    container = tree.css_first(".agenda-title")
    root = container.parent if container is not None else None
    if root is None:
        return []
    child = root.child
    while child is not None:
        classes = child.attributes.get("class") or ""
        if "agenda-title" in classes:
            current = parse_date(text(child), default_year=year)
        elif child.tag == "table" and current is not None:
            for row in child.css("tr"):
                item = row.css_first("td.agenda-item")
                if item is None:
                    continue
                start, end = parse_times(" ".join(text(span) for span in row.css("span.agenda-time")))
                teachers = text(row.css_first(".agenda-teacher"))
                appointments.append(
                    Appointment(
                        id=item.id if item.id and item.id.isdigit() else None,
                        date=current,
                        start=start,
                        end=end,
                        lesson_hours=optional(text(item)),
                        title=text(row.css_first(".agenda-class")),
                        teachers=[t.strip() for t in teachers.split(",") if t.strip()],
                        location=optional(text(row.css_first(".agenda-location"))),
                        homework=optional(text(row.css_first("td.agenda-homework"))),
                    )
                )
        child = child.next
    return appointments


def parse_appointment_details(html: str | HTMLParser) -> AppointmentDetails:
    """Parse the pop-up of an appointment in the week view."""
    tree = _tree(html)
    title = text(tree.css_first(".popover-header h2"))
    pairs = definition_list(tree.css_first(".popover-body dl"))
    values: dict[str, list[Node]] = {}
    for label, node in pairs:
        values.setdefault(label, []).append(node)

    def first(label: str) -> str | None:
        nodes = values.get(label)
        return optional(text(nodes[0])) if nodes else None

    participants = [text(span) for node in values.get("Met", []) for span in node.css("span") if text(span) not in {"", ","}]
    lesson_link = next((a for a in tree.css(".popover-footer a") if "/l-" in (a.attributes.get("href") or "")), None)
    lesson_match = _LESSON_ID_RE.search(lesson_link.attributes.get("href") or "") if lesson_link is not None else None
    return AppointmentDetails(
        title=title,
        subject=first("Vak"),
        location=first("Locatie"),
        time=first("Tijd"),
        participants=participants,
        description=first("Omschrijving"),
        attendance=[text(node) for node in values.get("Presentie", [])],
        lesson_id=lesson_match[1] if lesson_match else None,
    )


def parse_lesson(html: str | HTMLParser, lesson_id: str) -> Lesson:
    """Parse a lesson page (``/l-<id>``)."""
    tree = _tree(html)
    fields: dict[str, Node] = {}
    for block in tree.css(".course-content > div"):
        label = text(block.css_first(".course-header"))
        if label:
            fields[label] = block

    def value(label: str) -> str | None:
        block = fields.get(label)
        return optional(text(block.css_first("p"))) if block is not None else None

    def labels(label: str) -> list[str]:
        block = fields.get(label)
        return [text(span) for span in block.css(".label-block")] if block is not None else []

    start, end = parse_times(value("Tijd"))
    return Lesson(
        id=lesson_id,
        title=text(tree.css_first(".course-title")),
        description=value("Omschrijving"),
        location=value("Locatie"),
        start=start,
        end=end,
        lesson_hours=value("Lesuren"),
        subjects=labels("Vak"),
        groups=labels("Groep(en) en Student(en)"),
        teachers=labels("Docent(en)"),
    )


def parse_homework(html: str | HTMLParser) -> str | None:
    """Parse a lesson's homework page. Returns :data:`None` when there is no homework."""
    tree = _tree(html)
    content = tree.css_first("section.content-wrapper .content")
    if content is None or content.css_first(".page-is-empty") is not None or tree.css_first(".now--wrapper"):
        return None
    return optional("\n".join(lines(content)))


def parse_attendance_overview(html: str | HTMLParser) -> AttendanceOverview:
    """Parse the attendance overview (``/presentie/presentie.overzicht``)."""
    tree = _tree(html)
    heading = text(tree.css_first(".abstract-absentie-page .week-header h2"))
    dates = re.findall(r"\d{1,2}-\d{1,2}-\d{4}", heading)
    start = parse_date(dates[0]) if dates else None
    end = parse_date(dates[1]) if len(dates) > 1 else None

    totals: list[AttendanceTotal] = []
    for block in tree.css(".presence-total"):
        numbers = [parse_decimal(text(label)) for label in block.css(".presence-total--content-text label")]
        totals.append(
            AttendanceTotal(
                category=text(block.css_first(".presence-total--title")),
                lesson_hours=numbers[0] if numbers else None,
                hours=numbers[1] if len(numbers) > 1 else None,
            )
        )

    records: list[AttendanceRecord] = []
    for week_index, part in enumerate(tree.css(".content--part")):
        week_heading = text(part.css_first(".week-header"))
        week_start = parse_date(week_heading, default_year=start.year if start else None)
        for day_index, day in enumerate(part.css(".student-absence--day")):
            weekday = text(day.css_first(".student-absence--day-title")).lower()
            date = None
            if week_start is not None and weekday in WEEKDAYS:
                date = week_start + dt.timedelta(days=WEEKDAYS.index(weekday) - week_start.weekday())
            for hour_index, hour in enumerate(day.css(".student-absence--hour")):
                lesson_hour = parse_int(text(hour.css_first(".student-absence--hour-title")))
                for lesson_index, course in enumerate(hour.css(".student-absence--course")):
                    smalls = [
                        s for s in course.iter() if s.tag == "small" and "reported" not in (s.attributes.get("class") or "")
                    ]
                    description = text(smalls[0]) if smalls else ""
                    begin, finish = parse_times(description)
                    records.append(
                        AttendanceRecord(
                            date=date,
                            lesson_hour=lesson_hour,
                            status=text(course.css_first("strong")),
                            start=begin,
                            end=finish,
                            description=re.sub(r"^\d{1,2}:\d{2}\s*-\s*\d{1,2}:\d{2}\s*", "", description),
                            reported=optional(text(course.css_first(".student-absence--reported"))),
                            position=(week_index + 1, day_index, hour_index, lesson_index),
                        )
                    )
    return AttendanceOverview(start=start, end=end, totals=totals, records=records)


def parse_attendance_record_details(html: str | HTMLParser) -> AttendanceRecordDetails:
    """Parse the pop-up of one lesson period on the attendance overview."""
    tree = _tree(html)
    fields: dict[str, str] = {}
    for item in tree.css("li"):
        label = text(item.css_first("label"))
        if not label:
            continue
        fields[label] = text(item.css_first(".form--fields"))
    return AttendanceRecordDetails(
        start=fields.get("Begin datum tijd"),
        end=fields.get("Eind datum tijd"),
        entered_by=fields.get("Ingevoerd door"),
        status=fields.get("Waarneming soort"),
        fields=fields,
    )


def parse_absence_summary(scripts: str) -> AbsenceSummary:
    """Parse the absence charts from the scripts of ``/presentie/absentie`` or an update to them."""
    charts = [[parse_decimal(n) for n in values.split(",")] for _, values in _DONUT_RE.findall(scripts)]

    def pair(index: int) -> tuple[Decimal, Decimal]:
        values = charts[index] if index < len(charts) else []
        first = values[0] if values and values[0] is not None else _ZERO
        second = values[1] if len(values) > 1 and values[1] is not None else _ZERO
        return first, second

    notifications = pair(0)
    hours = pair(1)
    percentage = pair(2)
    return AbsenceSummary(
        notifications_authorised=notifications[0],
        notifications_unauthorised=notifications[1],
        hours_authorised=hours[0],
        hours_unauthorised=hours[1],
        percentage_authorised=percentage[0],
    )


def _grade(node: Node | None, *, position: tuple[int, int] | None = None) -> Grade | None:
    if node is None:
        return None
    classes = node.attributes.get("class") or ""
    value = text(node.css_first(".grade-structure--grade"))
    if not value:
        return None
    passing = True if "is-positive" in classes else False if "is-negative" in classes else None
    return Grade(value=value, is_passing=passing, is_average="is-average" in classes, position=position)


def parse_matrix(html: str | HTMLParser) -> list[MatrixRow]:
    """Parse the results matrix that ``/resultaten`` loads after the page is shown."""
    tree = _tree(html)
    rows: list[MatrixRow] = []
    for row_index, tr in enumerate(tree.css("table.result-overview--table tbody tr")):
        cells = tr.css("td")
        grades = [
            grade
            for col, node in enumerate(tr.css(".result-overview--carousel .result-overview--grade"))
            if (grade := _grade(node, position=(row_index, col))) is not None
        ]
        average = _grade(cells[-1].css_first(".result-overview--grade")) if len(cells) > 3 else None
        rows.append(MatrixRow(subject=text(tr.css_first(".result-overview--course")), grades=grades, average=average))
    return rows


def parse_grade_details(html: str | HTMLParser) -> GradeDetails:
    """Parse the pop-up of a grade."""
    tree = _tree(html)
    fields: dict[str, str] = {}
    attempts: list[Attempt] = []
    final_result: str | None = None
    for dl in tree.css(".popover-body dl"):
        classes = dl.attributes.get("class") or ""
        if "pogingen" in classes:
            attempts.extend(
                Attempt(name=text(dd.css_first(".poging-title")), result=text(dd.css_first(".poging-resultaat")))
                for dd in dl.css("dd")
            )
            continue
        for label, node in definition_list(dl):
            if label.startswith("Eindresultaat"):
                final_result = optional(text(node))
            fields[label] = text(node)
    return GradeDetails(
        title=text(tree.css_first(".popover-header h2")),
        final_result=final_result,
        test_code=fields.get("Toetscode"),
        weight=parse_decimal(fields.get("Weging")),
        achieved_on=parse_date(fields.get("Datum behaald")),
        test_type=fields.get("Toetssoort"),
        status=fields.get("Status"),
        attempts=attempts,
        fields=fields,
    )


def parse_result_sections(html: str | HTMLParser, click_urls: dict[str, str] | None = None) -> list[ResultSection]:
    """Parse the results overview (``/alleresultaten``)."""
    tree = _tree(html)
    sections: list[ResultSection] = []
    for structure in tree.css(".grade-structure"):
        title = ""
        subjects: list[SubjectResult] = []
        for node in structure.iter():
            if node.tag == "h2":
                if subjects or title:
                    sections.append(ResultSection(title=title, subjects=subjects))
                title, subjects = text(node), []
            elif node.tag == "ul":
                for li in node.iter():
                    if li.tag != "li":
                        continue
                    name = text(li.css_first(".results-item--link"))
                    if not name:
                        continue
                    subjects.append(
                        SubjectResult(
                            name=name,
                            average=optional(text(li.css_first(".student-progress--average"))),
                            status=optional(text(li.css_first(".student-progress--achieved-label"))),
                            url=(click_urls or {}).get(li.id or ""),
                        )
                    )
        if subjects or title:
            sections.append(ResultSection(title=title, subjects=subjects))
    return sections


def _tests(ul: Node) -> list[TestResult]:
    tests: list[TestResult] = []
    for li in ul.iter():
        if li.tag != "li":
            continue
        test = li.css_first(".result-structure--test")
        if test is None:
            continue
        name_node = test.css_first(".result-structure--name")
        child_list = li.css_first("ul.result-structure")
        index_attr = test.attributes.get("data-index")
        tests.append(
            TestResult(
                name=text(name_node.css_first("span")) if name_node is not None else text(test),
                attempts=optional(text(name_node.css_first("small"))) if name_node is not None else None,
                grade=_grade(test),
                children=_tests(child_list) if child_list is not None else [],
                index=int(index_attr) if index_attr and index_attr.isdigit() else None,
            )
        )
    return tests


def parse_subject_results(html: str | HTMLParser, url: str | None = None) -> SubjectResults:
    """Parse a subject's results page (``/alleresultaten/v-<id>/rs-<id>``)."""
    tree = _tree(html)
    top = tree.css_first("ul.result-structure.is-first")
    tests = _tests(top) if top is not None else []
    flat: list[TestResult] = []

    def number(items: list[TestResult]) -> list[TestResult]:
        numbered: list[TestResult] = []
        for item in items:
            children = number(item.children)
            numbered_item = TestResult(
                name=item.name, attempts=item.attempts, grade=item.grade, children=children, index=len(flat)
            )
            flat.append(numbered_item)
            numbered.append(numbered_item)
        return numbered

    return SubjectResults(
        title=text(tree.css_first(".container-card-header h2")),
        average=optional(text(tree.css_first(".student-progress--average"))),
        status=optional(text(tree.css_first(".student-progress--achieved-label"))),
        tests=number(tests),
        url=url,
    )


def parse_progress(html: str | HTMLParser, headings: list[str]) -> list[ProgressRow]:
    """Parse the rows the study progress page (``/studievoortgang``) loads after the page is shown."""
    tree = _tree(html)
    rows: list[ProgressRow] = []
    for tr in tree.css("tr"):
        cells = [text(td) for td in tr.css("td")]
        if not cells:
            continue
        columns = {(headings[i] if i < len(headings) and headings[i] else str(i)): cells[i] for i in range(1, len(cells))}
        rows.append(ProgressRow(subject=cells[0], columns=columns))
    return rows


def parse_programmes(html: str | HTMLParser) -> list[Programme]:
    """Parse the programmes page (``/studie/opleiding``)."""
    tree = _tree(html)
    programmes: list[Programme] = []
    for card in tree.css(".study-card"):
        infos = [text(span) for span in card.css(".study--info")]
        code = next((info for info in infos if info.isdigit()), None)
        track = next((info for info in infos if info in {"BOL", "BBL"}), None)
        level = next((info for info in infos if info.lower().startswith("niveau")), None)
        intensity = next((info for info in infos if info.lower() in {"voltijd", "deeltijd"}), None)
        start = end = None
        location = None
        for info in infos:
            if match := _PERIOD_RE.search(info):
                start, end, location = parse_date(match[1]), parse_date(match[2]), match[3]
        programmes.append(
            Programme(
                name=text(card.css_first("h2")),
                code=code,
                status=optional(text(card.css_first(".badge"))),
                track=track,
                level=level,
                intensity=intensity,
                start=start,
                end=end,
                location=location,
            )
        )
    return programmes


def parse_groups(html: str | HTMLParser) -> list[Group]:
    """Parse the groups page (``/studie/groepen``)."""
    tree = _tree(html)
    return [
        Group(
            name=text(task.css_first(".popout--toggle")),
            size=parse_int(text(task.css_first(".group--count, .task--overview"))),
            members=[text(span) for span in task.css(".popout span") if text(span)],
        )
        for task in tree.css(".students-list-body .task")
    ]


def parse_electives(html: str | HTMLParser) -> list[Elective]:
    """Parse the chosen electives on ``/studie/keuzevakken``."""
    tree = _tree(html)
    return [Elective(columns=row) for row in parse_table(tree.css_first("table"))]


def parse_subjects(html: str | HTMLParser) -> list[Subject]:
    """Parse the subject rows ``/studie/archief`` loads after the page is shown."""
    tree = _tree(html)
    subjects: list[Subject] = []
    for tr in tree.css("tr"):
        cells = [text(td) for td in tr.css("td")]
        if len(cells) < 2:
            continue
        subjects.append(
            Subject(
                name=cells[0],
                code=optional(cells[1]),
                start=parse_date(cells[3]) if len(cells) > 3 else None,
                end=parse_date(cells[4]) if len(cells) > 4 else None,
            )
        )
    return subjects


def parse_documents(html: str | HTMLParser) -> list[Document]:
    """Parse the document rows ``/studie/documenten`` loads after the page is shown."""
    tree = _tree(html)
    documents: list[Document] = []
    for index, tr in enumerate(tree.css("tr")):
        cells = tr.css("td")
        if len(cells) < 3:
            continue
        documents.append(
            Document(
                category=text(cells[0]),
                date=parse_date(text(cells[1])),
                filename=optional(text(cells[2].css_first("a span") or cells[2])),
                index=index + 1,
            )
        )
    return documents


def parse_dossier(html: str | HTMLParser) -> list[DossierEntry]:
    """Parse the dossier cards ``/studie/dossier`` loads after the page is shown."""
    tree = _tree(html)
    entries: list[DossierEntry] = []
    for index, card in enumerate(tree.css(".dossier-card")):
        description = text(card.css_first(".dossier-card--text"))
        match = _DOSSIER_META_RE.match(description)
        entries.append(
            DossierEntry(
                title=text(card.css_first(".dossier-card--title")),
                description=description,
                date=parse_date(match["date"]) if match else parse_date(description),
                author=match["author"] if match else None,
                index=index + 1,
            )
        )
    return entries


def parse_dossier_item(html: str | HTMLParser, item_id: str) -> DossierItem:
    """Parse a dossier entry's page (``/studie/dossier/g-<id>``)."""
    tree = _tree(html)
    wrapper = tree.css_first("section.content-wrapper") or tree.body
    header = wrapper.css_first("h2") if wrapper is not None else None
    smalls = [text(node) for node in (wrapper.css("small") if wrapper is not None else []) if text(node)]
    fields: dict[str, str] = {}
    for item in tree.css("ul.form li"):
        label = text(item.css_first("label"))
        body = item.css_first(".form--fields")
        if label and body is not None:
            fields[label] = "\n".join(lines(body))
    return DossierItem(
        id=item_id,
        title=text(header),
        category=smalls[0] if smalls else None,
        when=smalls[1] if len(smalls) > 1 else None,
        fields=fields,
    )


def parse_placements(html: str | HTMLParser) -> list[Placement]:
    """Parse the internship page (``/stage``)."""
    tree = _tree(html)
    placements: list[Placement] = []
    for card in tree.css(".stage-card"):
        link = card.css_first(".stage-card-header--title")
        href = (link.attributes.get("href") or "") if link is not None else ""
        match = re.search(r"/b-(\d+)", href)
        items = [text(node) for node in card.css(".stage-info--item")]
        qualification = items[0] if items else None
        start = end = None
        school = workplace = None
        for item in items[1:]:
            if item.startswith("Onderwijsbegeleider:"):
                school = clean(item.split(":", 1)[1])
            elif item.startswith("Praktijkbegeleider:"):
                workplace = clean(item.split(":", 1)[1])
            elif period := _PERIOD_RE.search(item):
                start, end = parse_date(period[1]), parse_date(period[2])
        placements.append(
            Placement(
                id=match[1] if match else "",
                company=text(link),
                status=optional(text(card.css_first(".badge"))),
                qualification=qualification,
                hours=int(hours_match[1]) if (hours_match := _HOURS_RE.search(qualification or "")) else None,
                start=start,
                end=end,
                school_supervisor=school,
                workplace_supervisor=workplace,
            )
        )
    return placements


def parse_placement_info(html: str | HTMLParser) -> PlacementInfo:
    """Parse a placement's info page (``/stage/b-<id>/info``)."""
    tree = _tree(html)
    sections: dict[str, dict[str, str]] = {}
    for dl in tree.css("dl.panel--stage"):
        pairs = definition_list(dl)
        if not pairs:
            continue
        first_label, first_value = pairs[0]
        heading = first_label
        values: dict[str, str] = {}
        if first_label in {"Naam", "Praktijkbegeleider", "Contactpersoon"}:
            heading = first_label if first_label != "Naam" else "Bedrijf"
            values["Naam"] = text(first_value)
            pairs = pairs[1:]
        else:
            block = dl.parent
            while block is not None and block.css_first("h2") is None:
                block = block.parent
            heading = text(block.css_first("h2")) if block is not None else heading
        for label, node in pairs:
            if label:
                values.setdefault(label, "\n".join(lines(node)))
        name = heading
        suffix = 2
        while name in sections:
            name, suffix = f"{heading} ({suffix})", suffix + 1
        sections[name] = values
    flat = {label: value for values in sections.values() for label, value in values.items()}
    return PlacementInfo(
        sections=sections,
        expected_hours=parse_int(flat.get("Verwacht aantal uren")),
        approved_hours=parse_int(flat.get("Goedgekeurd aantal uren")),
    )


def parse_logbook(html: str | HTMLParser) -> list[LogbookWeek]:
    """Parse an internship logbook (``/stage/b-<id>/logboek``)."""
    tree = _tree(html)
    weeks: list[LogbookWeek] = []
    for part in tree.css(".content--part"):
        header = part.css_first(".week-header")
        if header is None:
            continue
        title = text(header)
        week_match = _WEEK_RE.search(title)
        week_number = int(week_match[1]) if week_match else None
        start = parse_date(title)
        if start is not None and week_number is not None and start.isocalendar().week != week_number:
            start = parse_date(title, default_year=start.year + (1 if start.isocalendar().week > week_number else -1))
        days: list[LogbookDay] = []
        for plan in part.css(".week-plan"):
            weekday = text(plan.css_first(".week-plan--title")).lower()
            day = plan.css_first(".week-plan-day")
            empty = day is None or "day--empty" in (day.attributes.get("class") or "")
            mood = None
            if day is not None and (emotion := day.css_first(".popout--emotion")) is not None:
                mood = next(
                    (c.removeprefix("is-") for c in (emotion.attributes.get("class") or "").split() if c.startswith("is-")),
                    None,
                )
            summary = day.css_first(".task--summary > p") if day is not None else None
            days.append(
                LogbookDay(
                    weekday=weekday,
                    date=start + dt.timedelta(days=WEEKDAYS.index(weekday)) if start and weekday in WEEKDAYS else None,
                    hours=optional(text(day.css_first(".week-day--summary-meta span"))) if day and not empty else None,
                    status=optional(text(day.css_first(".badge"))) if day and not empty else None,
                    mood=mood,
                    text=None if empty else optional(text(summary)),
                )
            )
        weeks.append(LogbookWeek(title=title, week_number=week_number, start=start, days=days))
    return weeks


def parse_worklist(html: str | HTMLParser, headings: list[str] | None = None) -> list[WorklistItem]:
    """Parse the worklist table (``/werklijst``), or the rows it loads after the page is shown."""
    tree = _tree(html)
    node = tree.css_first("table") or tree.body
    return [WorklistItem(columns=row) for row in parse_table(node, headings)]


def parse_personal_details(html: str | HTMLParser) -> PersonalDetails:
    """Parse the personal details page (``/personalia``)."""
    tree = _tree(html)
    lists = tree.css("dl.panel")
    details = definition_dict(lists[0]) if lists else {}
    contact: dict[str, list[str]] = {}
    for label, node in definition_list(lists[1]) if len(lists) > 1 else []:
        contact.setdefault(label, []).append(text(node))
    addresses = [", ".join(lines(node)) for _, node in definition_list(lists[2])] if len(lists) > 2 else []
    return PersonalDetails(
        name=details.get("Naam"),
        date_of_birth=parse_date(details.get("Geboortedatum")),
        student_number=details.get("Studentnummer"),
        contact=contact,
        addresses=addresses,
    )


def parse_school(html: str | HTMLParser) -> School:
    """Parse the school page (``/school``)."""
    tree = _tree(html)
    fields: dict[str, list[str]] = {}
    for label, node in definition_list(tree.css_first("dl.panel")):
        fields.setdefault(label, []).append(", ".join(lines(node)))
    return School(name=text(tree.css_first(".content h2")), fields=fields)


def weekday_name(value: dt.date) -> str:
    """The Dutch name of a date's weekday."""
    return _DUTCH_DAYS[value.weekday()]
