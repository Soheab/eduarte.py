from __future__ import annotations

from . import models, parsers
from .clients import (
    AgendaClient,
    AttendanceClient,
    AuthClient,
    Client,
    InternshipClient,
    ProfileClient,
    ResultsClient,
    StudyClient,
    WorklistClient,
)
from .errors import (
    AuthenticationError,
    EduarteError,
    HTTPError,
    MFARequiredError,
    NotLoggedInError,
    PageExpiredError,
    ParseError,
)
from .filters import (
    AbsencePeriod,
    AgendaView,
    AppointmentFilter,
    AttendanceStatus,
    AuthorisedFilter,
    DossierType,
    ResultType,
    SubjectsFilter,
    WorklistType,
)
from .http import DEFAULT_BASE_URL, HTTPClient, SessionCookie, SessionCookieData
from .login import MFAHandler, MFAPrompt

__all__ = (
    "DEFAULT_BASE_URL",
    "AbsencePeriod",
    "AgendaClient",
    "AgendaView",
    "AppointmentFilter",
    "AttendanceClient",
    "AttendanceStatus",
    "AuthClient",
    "AuthenticationError",
    "AuthorisedFilter",
    "Client",
    "DossierType",
    "EduarteError",
    "HTTPClient",
    "HTTPError",
    "InternshipClient",
    "MFAHandler",
    "MFAPrompt",
    "MFARequiredError",
    "NotLoggedInError",
    "PageExpiredError",
    "ParseError",
    "ProfileClient",
    "ResultType",
    "ResultsClient",
    "SessionCookie",
    "SessionCookieData",
    "StudyClient",
    "SubjectsFilter",
    "WorklistClient",
    "WorklistType",
    "models",
    "parsers",
)

__version__ = "0.1.0"
