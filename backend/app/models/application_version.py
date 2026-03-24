"""ApplicationVersion model — snapshot of resume state."""

from datetime import datetime
from typing import TYPE_CHECKING, Optional

from sqlalchemy import DateTime, Float, ForeignKey, Integer, String, Text, func
from sqlalchemy.dialects.sqlite import JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

if TYPE_CHECKING:
    from app.models.application import Application
    from app.models.selected_bullet import SelectedBullet
    from app.models.relevance_ranking import RelevanceRanking
    from app.models.hr_report import HRReport
    from app.models.qa_generator import QASession


class ApplicationVersion(Base):
    __tablename__ = "application_versions"

    version_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    application_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("applications.application_id"), nullable=False
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    trigger: Mapped[str] = mapped_column(String(32), nullable=False)  # generation | manual_save
    summary_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    competencies: Mapped[list] = mapped_column(JSON, default=list)  # [{category, skills, omitted}]
    role_display_modes: Mapped[dict] = mapped_column(JSON, default=dict)  # {company: expanded|condensed}
    condensed_lines: Mapped[dict] = mapped_column(JSON, default=dict)  # {company: one-liner}
    checker_results: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    nli_scores: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    ats_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    export_doc_url: Mapped[Optional[str]] = mapped_column(String(1024), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    application: Mapped["Application"] = relationship(
        "Application", back_populates="versions"
    )
    selected_bullets: Mapped[list["SelectedBullet"]] = relationship(
        "SelectedBullet",
        back_populates="version",
        cascade="all, delete-orphan",
        order_by="SelectedBullet.role_company, SelectedBullet.role_title",
    )
    relevance_rankings: Mapped[list["RelevanceRanking"]] = relationship(
        "RelevanceRanking",
        back_populates="version",
        cascade="all, delete-orphan",
    )
    hr_report: Mapped[Optional["HRReport"]] = relationship(
        "HRReport",
        back_populates="version",
        uselist=False,
        cascade="all, delete-orphan",
    )
    qa_sessions: Mapped[list["QASession"]] = relationship(
        "QASession",
        back_populates="version",
        cascade="all, delete-orphan",
        order_by="QASession.created_at",
    )
