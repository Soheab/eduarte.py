from __future__ import annotations

from ._agenda import AgendaClient
from ._attendance import AttendanceClient
from ._auth import AuthClient
from ._client import Client
from ._internship import InternshipClient
from ._profile import ProfileClient, WorklistClient
from ._results import ResultsClient
from ._study import StudyClient

__all__ = (
    "AgendaClient",
    "AttendanceClient",
    "AuthClient",
    "Client",
    "InternshipClient",
    "ProfileClient",
    "ResultsClient",
    "StudyClient",
    "WorklistClient",
)
