"""HRReport model — HR reviewer output for a version."""

from datetime import datetime
from typing import TYPE_CHECKING, Optional

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, func
from sqlalchemy.dialects.sqlite import JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

if TYPE_CHECKING:
    from app.models.application_version import ApplicationVersion


class HRReport(Base):
    __tablename__ = "hr_reports"

    report_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    version_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_versions.version_id"), nullable=False
    )
    overall_score: Mapped[float] = mapped_column(Float, nullable=False)  # 0-100
    category_scores: Mapped[dict] = mapped_column(JSON, default=dict)
    gaps: Mapped[list] = mapped_column(JSON, default=list)
    recommendations: Mapped[list] = mapped_column(JSON, default=list)
    overall_recommendation: Mapped[str] = mapped_column(
        String(64), nullable=False
    )  # apply_as_is | apply_with_revisions | significant_gaps
    recommendation_rationale: Mapped[Optional[str]] = mapped_column(String(1024), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    version: Mapped["ApplicationVersion"] = relationship(
        "ApplicationVersion", back_populates="hr_report"
    )
