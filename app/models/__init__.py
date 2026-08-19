"""
ORM models package.

Every model module is imported here so that ``Base.metadata`` is fully
populated the moment ``app.models`` is imported — this is what allows
Alembic's autogenerate to see every table, and what allows
``Base.metadata.create_all()`` (used in tests) to create the full schema.
"""

from app.models.institution import Institution
from app.models.eligible_student import EligibleStudent
from app.models.student import Student
from app.models.supervisor import Supervisor
from app.models.clinical_center import ClinicalCenter
from app.models.unit import Unit
from app.models.logbook import Logbook, LogbookType, LogbookStatus
from app.models.logbook_entry import LogbookEntry
from app.models.verification_link import VerificationLink

__all__ = [
    "Institution",
    "EligibleStudent",
    "Student",
    "Supervisor",
    "ClinicalCenter",
    "Unit",
    "Logbook",
    "LogbookType",
    "LogbookStatus",
    "LogbookEntry",
    "VerificationLink",
]
