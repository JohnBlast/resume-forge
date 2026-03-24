"""SQLAlchemy models. Import all for Alembic discovery."""

from app.database import Base
from app.models.profile import UserProfile
from app.models.bullet_bank import BulletBankEntry
from app.models.skills_bank import SkillsBankEntry
from app.models.few_shot_example import FewShotExample
from app.models.application import Application
from app.models.application_version import ApplicationVersion
from app.models.extracted_requirements import ExtractedJDRequirements
from app.models.selected_bullet import SelectedBullet
from app.models.relevance_ranking import RelevanceRanking
from app.models.hr_report import HRReport
from app.models.qa_generator import QASession, QAQuestionResult
from app.models.user_feedback import UserFeedbackEvent
from app.models.llm_usage_event import LlmUsageEvent

__all__ = [
    "Base",
    "UserProfile",
    "BulletBankEntry",
    "SkillsBankEntry",
    "FewShotExample",
    "Application",
    "ApplicationVersion",
    "ExtractedJDRequirements",
    "SelectedBullet",
    "RelevanceRanking",
    "HRReport",
    "QASession",
    "QAQuestionResult",
    "UserFeedbackEvent",
    "LlmUsageEvent",
]
