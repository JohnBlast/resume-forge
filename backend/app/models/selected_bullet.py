"""SelectedBullet model — bullet chosen for a version with source and rewrite."""

from datetime import datetime
from typing import TYPE_CHECKING, Optional

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

if TYPE_CHECKING:
    from app.models.application_version import ApplicationVersion
    from app.models.bullet_bank import BulletBankEntry


class SelectedBullet(Base):
    __tablename__ = "selected_bullets"

    selected_bullet_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    version_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_versions.version_id"), nullable=False
    )
    source_bullet_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("bullet_bank_entries.bullet_id"), nullable=False
    )
    role_company: Mapped[str] = mapped_column(String(255), nullable=False)
    role_title: Mapped[str] = mapped_column(String(255), nullable=False)
    date_range: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    role_city: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    role_country: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    role_product: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    original_text: Mapped[str] = mapped_column(Text, nullable=False)
    rewritten_text: Mapped[str] = mapped_column(Text, nullable=False)
    display_mode: Mapped[str] = mapped_column(
        String(32), default="expanded"
    )  # expanded | condensed
    relevance_score: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    preserved: Mapped[Optional[bool]] = mapped_column(Boolean, nullable=True)
    checker_status: Mapped[Optional[str]] = mapped_column(
        String(32), nullable=True
    )  # pass | fail | dismissed
    checker_flag_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    nli_entailment_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    version: Mapped["ApplicationVersion"] = relationship(
        "ApplicationVersion", back_populates="selected_bullets"
    )
    source_bullet: Mapped["BulletBankEntry"] = relationship(
        "BulletBankEntry", back_populates="selected_bullets"
    )
