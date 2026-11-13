from __future__ import annotations

from .agenda import Appointment, AppointmentDetails, Lesson
from .attendance import AbsenceSummary, AttendanceOverview, AttendanceRecord, AttendanceRecordDetails, AttendanceTotal
from .internship import LogbookDay, LogbookWeek, Placement, PlacementInfo
from .profile import PersonalDetails, School, WorklistItem
from .results import (
    Attempt,
    Grade,
    GradeDetails,
    MatrixRow,
    ProgressRow,
    ResultSection,
    SubjectResult,
    SubjectResults,
    TestResult,
)
from .study import Document, DossierEntry, DossierItem, Elective, Group, Programme, Subject

__all__ = (
    "AbsenceSummary",
    "Appointment",
    "AppointmentDetails",
    "Attempt",
    "AttendanceOverview",
    "AttendanceRecord",
    "AttendanceRecordDetails",
    "AttendanceTotal",
    "Document",
    "DossierEntry",
    "DossierItem",
    "Elective",
    "Grade",
    "GradeDetails",
    "Group",
    "Lesson",
    "LogbookDay",
    "LogbookWeek",
    "MatrixRow",
    "PersonalDetails",
    "Placement",
    "PlacementInfo",
    "Programme",
    "ProgressRow",
    "ResultSection",
    "School",
    "Subject",
    "SubjectResult",
    "SubjectResults",
    "TestResult",
    "WorklistItem",
)
