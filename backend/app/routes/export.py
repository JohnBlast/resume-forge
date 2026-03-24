"""Export application version to Google Docs."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import HTMLResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.schemas.export import ExportToDocsResponse
from app.services.resume_writer_service import export_version_to_google_docs, html_preview_for_version

router = APIRouter(prefix="/api/applications", tags=["export"])


@router.get(
    "/{application_id}/versions/{version_id}/export-preview",
    response_class=HTMLResponse,
)
async def export_preview_html(
    application_id: str,
    version_id: str,
    skills_mode: str = Query(
        "keep",
        description="Skills section: 'keep' (omit curated block in preview/plain), 'fill' (show competencies), 'skip' (omit)",
    ),
    db: AsyncSession = Depends(get_db),
):
    """
    Print-friendly HTML preview of the resume (same assembly as Google Docs export).
    Open in the browser, then Print → Save as PDF — no Google account required.
    """
    try:
        html = await html_preview_for_version(
            db, application_id, version_id, skills_mode=skills_mode
        )
        return HTMLResponse(content=html)
    except LookupError as e:
        raise HTTPException(status_code=404, detail=str(e)) from e
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e


@router.post(
    "/{application_id}/versions/{version_id}/export-to-docs",
    response_model=ExportToDocsResponse,
)
async def export_version_to_docs(
    application_id: str,
    version_id: str,
    skills_mode: str = Query("keep", description="Skills section: 'keep' (template), 'fill' (AI-generated), 'skip' (remove)"),
    db: AsyncSession = Depends(get_db),
):
    """
    Assemble the current version (summary, bullets, skills) from saved data and create a Google Doc.
    Requires Google OAuth (Settings → Integrations) and credentials.json on the server.
    """
    try:
        return await export_version_to_google_docs(db, application_id, version_id, skills_mode=skills_mode)
    except LookupError as e:
        raise HTTPException(status_code=404, detail=str(e)) from e
    except ValueError as e:
        msg = str(e)
        if "not connected" in msg.lower():
            raise HTTPException(
                status_code=400,
                detail=msg,
            ) from e
        raise HTTPException(status_code=400, detail=msg) from e
    except FileNotFoundError as e:
        raise HTTPException(status_code=503, detail=str(e)) from e
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Export failed: {e!s}",
        ) from e
