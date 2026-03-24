"""Q&A Generator API routes."""

from __future__ import annotations

import logging

from anthropic import APIConnectionError, APIStatusError
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

log = logging.getLogger("resumeforge.qa")

from app.database import get_db
from app.models.qa_generator import QAQuestionResult, QASession
from app.schemas.qa_generator import (
    EvidenceBulletSchema,
    ExtractToneRequest,
    ExtractToneResponse,
    QAGenerateRequest,
    QAGenerateResponse,
    QAGetResponse,
    QAResultPatchRequest,
    QAQuestionResultResponse,
)
from app.services.tone_service import extract_tone_from_writing_sample
from app.services import qa_generator_service as qa_svc

router = APIRouter(prefix="/api/applications", tags=["qa_generator"])
tone_router = APIRouter(prefix="/api/qa", tags=["qa_generator"])


@router.post("/{application_id}/versions/{version_id}/qa/generate", response_model=QAGenerateResponse)
async def qa_generate(
    application_id: str,
    version_id: str,
    body: QAGenerateRequest,
    db: AsyncSession = Depends(get_db),
):
    try:
        out = await qa_svc.run_qa_generate(
            db,
            application_id,
            version_id,
            body.questions,
            max_words=body.max_words,
        )
        await db.commit()
        return out
    except ValueError as e:
        msg = str(e)
        code = 404 if "not found" in msg.lower() else 400
        raise HTTPException(status_code=code, detail=msg) from e
    except APIConnectionError:
        log.warning("Anthropic API connection error during Q&A generate for %s/%s", application_id, version_id)
        await db.rollback()
        raise HTTPException(status_code=502, detail="Could not connect to the AI service. Please check your connection and try again.")
    except APIStatusError as e:
        log.warning("Anthropic API error %d during Q&A generate for %s/%s", e.status_code, application_id, version_id)
        await db.rollback()
        raise HTTPException(status_code=502, detail=f"AI service error ({e.status_code}). Please try again.")
    except Exception as e:
        await db.rollback()
        raise HTTPException(status_code=500, detail=str(e)) from e


@router.delete("/{application_id}/versions/{version_id}/qa")
async def qa_delete(
    application_id: str,
    version_id: str,
    db: AsyncSession = Depends(get_db),
):
    """Clear all Q&A sessions and results for this version."""
    await db.execute(
        delete(QAQuestionResult).where(
            QAQuestionResult.session_id.in_(
                select(QASession.session_id).where(
                    QASession.application_id == application_id,
                    QASession.version_id == version_id,
                )
            )
        )
    )
    await db.execute(
        delete(QASession).where(
            QASession.application_id == application_id,
            QASession.version_id == version_id,
        )
    )
    await db.commit()
    return {"ok": True}


@router.get("/{application_id}/versions/{version_id}/qa", response_model=QAGetResponse)
async def qa_get(
    application_id: str,
    version_id: str,
    db: AsyncSession = Depends(get_db),
):
    data = await qa_svc.get_qa_session_for_version(db, application_id, version_id)
    if not data:
        raise HTTPException(status_code=404, detail="No Q&A session for this version.")
    return data


@router.post(
    "/{application_id}/versions/{version_id}/qa/regenerate/{result_id}",
    response_model=QAQuestionResultResponse,
)
async def qa_regenerate_one(
    application_id: str,
    version_id: str,
    result_id: str,
    db: AsyncSession = Depends(get_db),
):
    try:
        out = await qa_svc.regenerate_one(db, application_id, version_id, result_id)
        await db.commit()
        return out
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    except (APIConnectionError, APIStatusError):
        await db.rollback()
        raise HTTPException(status_code=502, detail="Could not connect to the AI service. Please try again.")
    except Exception as e:
        await db.rollback()
        raise HTTPException(status_code=500, detail=str(e)) from e


@router.patch(
    "/{application_id}/versions/{version_id}/qa/results/{result_id}",
    response_model=QAQuestionResultResponse,
)
async def qa_patch_result(
    application_id: str,
    version_id: str,
    result_id: str,
    body: QAResultPatchRequest,
    db: AsyncSession = Depends(get_db),
):
    r = await db.execute(
        select(QAQuestionResult)
        .join(QASession, QAQuestionResult.session_id == QASession.session_id)
        .where(
            QAQuestionResult.result_id == result_id,
            QASession.application_id == application_id,
            QASession.version_id == version_id,
        )
    )
    row = r.scalar_one_or_none()
    if not row:
        raise HTTPException(status_code=404, detail="Result not found")
    if body.answer_text is not None:
        row.answer_text = body.answer_text
    if body.was_edited is not None:
        row.was_edited = body.was_edited
    if body.was_copied is not None:
        row.was_copied = body.was_copied
    await db.flush()

    ev = [EvidenceBulletSchema.model_validate(x) for x in (row.evidence_bullets or [])]
    await db.commit()
    return QAQuestionResultResponse(
        result_id=row.result_id,
        question_text=row.question_text,
        question_type=row.question_type,
        answer_text=row.answer_text,
        answer_strategy=row.answer_strategy,
        confidence=row.confidence,
        evidence_bullets=ev,
        gap_acknowledged=row.gap_acknowledged,
        warnings=list(row.warnings or []),
        was_edited=bool(row.was_edited),
        was_copied=bool(row.was_copied),
    )


@tone_router.post("/extract-tone", response_model=ExtractToneResponse)
async def extract_tone_standalone(
    body: ExtractToneRequest,
    db: AsyncSession = Depends(get_db),
):
    try:
        prof = await extract_tone_from_writing_sample(db, body.writing_sample.strip())
        return ExtractToneResponse(tone_profile=prof)
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e)) from e
