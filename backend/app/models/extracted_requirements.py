"""ExtractedJDRequirements model — structured requirements from JD (Phase 1)."""

from datetime import datetime
from typing import TYPE_CHECKING, Optional

from sqlalchemy import DateTime, ForeignKey, String, func
from sqlalchemy.dialects.sqlite import JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

if TYPE_CHECKING:
    from app.models.application import Application


class ExtractedJDRequirements(Base):
    __tablename__ = "extracted_jd_requirements"

    extraction_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    application_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("applications.application_id"), nullable=False
    )
    explicit_requirements: Mapped[list] = mapped_column(JSON, default=list)
    implicit_requirements: Mapped[list] = mapped_column(JSON, default=list)
    key_skills: Mapped[list] = mapped_column(JSON, default=list)
    seniority_signals: Mapped[list] = mapped_column(JSON, default=list)
    valued_adjacent_capabilities: Mapped[list] = mapped_column(JSON, default=list, nullable=True)
    extracted_keywords: Mapped[list] = mapped_column(JSON, default=list)
    source_jd_hash: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    application: Mapped["Application"] = relationship(
        "Application", back_populates="extracted_requirements"
    )
