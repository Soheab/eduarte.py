from __future__ import annotations

from enum import Enum, StrEnum

__all__ = (
    "AbsencePeriod",
    "AgendaView",
    "AppointmentFilter",
    "AttendanceStatus",
    "AuthorisedFilter",
    "DossierType",
    "ResultType",
    "SubjectsFilter",
    "WorklistType",
)


class AgendaView(StrEnum):
    """How the agenda is shown. The library reads the list view and switches back afterwards."""

    LIST = "Lijst"
    WORK_WEEK = "Werkweek"
    WEEK = "Week"


class AttendanceStatus(Enum):
    """Which registrations the attendance overview shows. (*waarneming soort*)"""

    ALL = ""
    PRESENT = "0"
    ABSENT = "1"
    NOT_APPLICABLE = "2"


class AuthorisedFilter(Enum):
    """Whether to show authorised absences, unauthorised ones or both. (*geoorloofd afwezig*)"""

    ALL = ""
    YES = "0"
    NO = "1"
    BOTH = "2"


class AbsencePeriod(Enum):
    """The period of the absence charts. (*periode*)"""

    SCHOOL_YEAR = "0"
    THIS_MONTH = "1"
    LAST_MONTH = "2"
    THIS_WEEK = "3"
    LAST_WEEK = "4"
    INTERNSHIP = "5"


class AppointmentFilter(Enum):
    """Which appointments the absence charts count. (*afspraken*)"""

    ALL = "0"
    WITH_SUBJECT = "1"
    WITHOUT_SUBJECT = "2"


class ResultType(Enum):
    """Which results the matrix shows. (*type resultaten*)"""

    ALL = ""
    TESTS = "0"
    EXAM = "1"


class SubjectsFilter(Enum):
    """Which subjects the results overview shows. (*vakken*)"""

    ALL = ""
    CURRENT = "true"
    HISTORICAL = "false"


class DossierType(Enum):
    """Kinds of dossier entries. (*type*)"""

    CONVERSATION = "0"
    NOTE = "1"
    LESSON_NOTE = "2"
    FORM = "4"


class WorklistType(Enum):
    """Kinds of worklist items."""

    HOMEWORK = "0"
    TEST = "1"
