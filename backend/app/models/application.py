"""Application model — workspace for a single job application."""

from datetime import datetime
from typing import TYPE_CHECKING, Optional

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, JSON, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

if TYPE_CHECKING:
    from app.models.profile import UserProfile
    from app.models.application_version import ApplicationVersion
    from app.models.extracted_requirements import ExtractedJDRequirements
    from app.models.llm_usage_event import LlmUsageEvent


class Application(Base):
    __tablename__ = "applications"

    application_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    profile_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("user_profiles.profile_id"), nullable=False
    )
    company_name: Mapped[str] = mapped_column(String(255), nullable=False)
    role_title: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), default="Preparing"
    )  # Preparing | Applied | Interview | Rejected
    is_archived: Mapped[bool] = mapped_column(Boolean, default=False)
    include_early_careers: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    resume_excluded_positions: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)
    jd_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    dynamic_prompt: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    company_profile: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    latest_hr_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    latest_ats_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
    status_updated_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True
    )  # Set when status changes; used for "when applied" display
    use_baseline_comparison: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    baseline_hr_report: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    baseline_comparison_snapshot: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    selected_resume_source: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)

    profile: Mapped["UserProfile"] = relationship("UserProfile", back_populates="applications")
    versions: Mapped[list["ApplicationVersion"]] = relationship(
        "ApplicationVersion",
        back_populates="application",
        cascade="all, delete-orphan",
        order_by="ApplicationVersion.version_number",
    )
    extracted_requirements: Mapped[Optional["ExtractedJDRequirements"]] = relationship(
        "ExtractedJDRequirements",
        back_populates="application",
        uselist=False,
        cascade="all, delete-orphan",
    )
    llm_usage_events: Mapped[list["LlmUsageEvent"]] = relationship(
        "LlmUsageEvent",
        back_populates="application",
        cascade="all, delete-orphan",
    )
