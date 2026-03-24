"""BulletBankEntry model — verified experience bullets."""

from datetime import datetime
from typing import TYPE_CHECKING, Optional

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

if TYPE_CHECKING:
    from app.models.profile import UserProfile
    from app.models.selected_bullet import SelectedBullet
    from app.models.relevance_ranking import RelevanceRanking


class BulletBankEntry(Base):
    __tablename__ = "bullet_bank_entries"

    bullet_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    profile_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("user_profiles.profile_id"), nullable=False
    )
    company: Mapped[str] = mapped_column(String(255), nullable=False)
    job_title: Mapped[str] = mapped_column(String(255), nullable=False)
    date_range_start: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    date_range_end: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    start_month: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)  # 1-12
    start_year: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    end_month: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)  # 1-12, null = Present
    end_year: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    bullet_text: Mapped[str] = mapped_column(Text, nullable=False)
    early_career: Mapped[bool] = mapped_column(Boolean, default=False)
    city: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    country: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    product: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    import_source: Mapped[str] = mapped_column(
        String(32), default="manual"
    )  # manual | excel | resume_parse
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    profile: Mapped["UserProfile"] = relationship("UserProfile", back_populates="bullet_bank_entries")
    selected_bullets: Mapped[list["SelectedBullet"]] = relationship(
        "SelectedBullet", back_populates="source_bullet", cascade="all, delete-orphan"
    )
    relevance_rankings: Mapped[list["RelevanceRanking"]] = relationship(
        "RelevanceRanking", back_populates="bullet", cascade="all, delete-orphan"
    )
