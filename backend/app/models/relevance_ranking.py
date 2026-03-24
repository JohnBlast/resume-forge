"""RelevanceRanking model — JD relevance scores per bank bullet."""

from typing import TYPE_CHECKING

from sqlalchemy import Boolean, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

if TYPE_CHECKING:
    from app.models.application_version import ApplicationVersion
    from app.models.bullet_bank import BulletBankEntry


class RelevanceRanking(Base):
    __tablename__ = "relevance_rankings"

    ranking_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    version_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_versions.version_id"), nullable=False
    )
    bullet_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("bullet_bank_entries.bullet_id"), nullable=False
    )
    relevance_score: Mapped[int] = mapped_column(Integer, nullable=False)  # 0-100
    selected_by_ai: Mapped[bool] = mapped_column(Boolean, default=False)

    version: Mapped["ApplicationVersion"] = relationship(
        "ApplicationVersion", back_populates="relevance_rankings"
    )
    bullet: Mapped["BulletBankEntry"] = relationship(
        "BulletBankEntry", back_populates="relevance_rankings"
    )
