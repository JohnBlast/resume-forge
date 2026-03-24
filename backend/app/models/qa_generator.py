"""Q&A Generator — sessions and per-question results."""

from datetime import datetime
from typing import TYPE_CHECKING, Optional

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, String, Text, func
from sqlalchemy.dialects.sqlite import JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

if TYPE_CHECKING:
    from app.models.application_version import ApplicationVersion


class QASession(Base):
    __tablename__ = "qa_sessions"

    session_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    application_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("applications.application_id"), nullable=False
    )
    version_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("application_versions.version_id"), nullable=False, index=True
    )
    tone_source: Mapped[str] = mapped_column(String(32), nullable=False)  # writing_sample | preset
    tone_preset: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    writing_sample: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    tone_profile: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    version: Mapped["ApplicationVersion"] = relationship(
        "ApplicationVersion", back_populates="qa_sessions"
    )
    question_results: Mapped[list["QAQuestionResult"]] = relationship(
        "QAQuestionResult",
        back_populates="session",
        cascade="all, delete-orphan",
        order_by="QAQuestionResult.created_at",
    )


class QAQuestionResult(Base):
    __tablename__ = "qa_question_results"

    result_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    session_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("qa_sessions.session_id"), nullable=False, index=True
    )
    question_text: Mapped[str] = mapped_column(Text, nullable=False)
    question_type: Mapped[str] = mapped_column(String(32), nullable=False)
    answer_text: Mapped[str] = mapped_column(Text, nullable=False)
    answer_strategy: Mapped[str] = mapped_column(String(32), nullable=False)
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    evidence_bullets: Mapped[list] = mapped_column(JSON, default=list)
    gap_acknowledged: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    warnings: Mapped[list] = mapped_column(JSON, default=list)
    was_edited: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    was_copied: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    session: Mapped["QASession"] = relationship(
        "QASession", back_populates="question_results"
    )
