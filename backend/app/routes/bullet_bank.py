"""Bullet bank API routes."""

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.schemas.bullet_bank import (
    BulletBankEntryCreate,
    BulletBankEntryResponse,
    BulletBankEntryUpdate,
    BulletBankImportResult,
    BulkAddRequest,
    BulkUpdateRequest,
    BulkDeleteRequest,
    GenerateSamplesRequest,
    GenerateSamplesResponse,
)
from app.services.bullet_bank_service import (
    bulk_update_role,
    bulk_delete,
    create_bullet,
    delete_bullet,
    get_bullet,
    get_bullets,
    import_from_csv,
    import_from_xlsx,
    update_bullet,
)
from app.services.bullet_sample_service import generate_and_add_sample_bullets

router = APIRouter(prefix="/api/bullet-bank", tags=["bullet-bank"])


@router.get("", response_model=list[BulletBankEntryResponse])
async def list_bullets(db: AsyncSession = Depends(get_db)):
    """List all bullet bank entries."""
    bullets = await get_bullets(db)
    return [BulletBankEntryResponse.model_validate(b) for b in bullets]


@router.get("/template")
async def download_template():
    """Return CSV template for bullet bank import. Date Range: 'Jan 2020 – Present' or 'Oct 2022 - June 2025'."""
    from fastapi.responses import StreamingResponse
    import io
    csv_content = (
        "Company,Job Title,Date Range,City,Country,Product,Bullet Text\n"
        "Example Corp,Product Manager,Jan 2020 – Present,London,UK,AI Platform,Led team of 5 to ship features.\n"
        "Another Corp,Senior Engineer,Oct 2022 - June 2025,Singapore,Singapore,Bond Recommender,Shipped 3 major features and reduced latency by 40%.\n"
    )
    return StreamingResponse(
        io.BytesIO(csv_content.encode("utf-8")),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": "attachment; filename=bullet_bank_template.csv"},
    )


@router.post("/import", response_model=BulletBankImportResult)
async def import_bullets(
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
):
    """Import bullets from CSV or XLSX. Row-level validation per PRD §4."""
    content = await file.read()
    filename = (file.filename or "").lower()
    if filename.endswith(".csv"):
        result = await import_from_csv(db, content, filename)
    elif filename.endswith(".xlsx") or filename.endswith(".xls"):
        result = await import_from_xlsx(db, content)
    else:
        raise HTTPException(
            status_code=400,
            detail="Unsupported format. Use CSV or XLSX.",
        )
    await db.commit()
    return result


@router.post("/generate-samples", response_model=GenerateSamplesResponse)
async def generate_samples(
    data: GenerateSamplesRequest,
    db: AsyncSession = Depends(get_db),
):
    """Generate sample bullets via LLM and add to bank. Testing helper — requires API key."""
    bullets = await generate_and_add_sample_bullets(
        db,
        company=data.company,
        job_title=data.job_title,
        date_range=data.date_range,
        count=data.count,
    )
    await db.commit()
    return GenerateSamplesResponse(bullets=bullets, created_count=len(bullets))


@router.post("/bulk-add")
async def bulk_add(
    data: BulkAddRequest,
    db: AsyncSession = Depends(get_db),
):
    """Add multiple bullets at once with shared company/title/date. One bullet per line."""
    start, end = None, None
    if data.date_range:
        for sep in ["–", "-", "—", " to "]:
            if sep in data.date_range:
                parts = data.date_range.split(sep, 2)
                start = (parts[0] or "").strip() or None
                end = (parts[1].strip() if len(parts) > 1 else None) or None
                break
        if start is None:
            start = data.date_range.strip()
    created = []
    for line in data.bullet_lines:
        text = line.strip()
        if not text:
            continue
        bullet = await create_bullet(db, BulletBankEntryCreate(
            company=data.company.strip(),
            job_title=data.job_title.strip(),
            date_range_start=start,
            date_range_end=end,
            bullet_text=text[:500],
            early_career=False,
            city=data.city,
            country=data.country,
            product=data.product,
            import_source="bulk_add",
        ))
        created.append(BulletBankEntryResponse.model_validate(bullet))
    await db.commit()
    return {"created": created, "count": len(created)}


@router.post("", response_model=BulletBankEntryResponse)
async def add_bullet(data: BulletBankEntryCreate, db: AsyncSession = Depends(get_db)):
    """Add a bullet manually."""
    bullet = await create_bullet(db, data)
    await db.commit()
    return BulletBankEntryResponse.model_validate(bullet)


# Bulk routes must come before /{bullet_id} so "bulk-update" is not matched as a bullet_id
@router.put("/bulk-update")
async def bulk_update_role_route(
    data: BulkUpdateRequest,
    db: AsyncSession = Depends(get_db),
):
    """Update role metadata (company, position, city, country, product) for multiple bullets."""
    count = await bulk_update_role(db, data)
    await db.commit()
    return {"updated": count}


@router.post("/bulk-delete")
async def bulk_delete_route(
    data: BulkDeleteRequest,
    db: AsyncSession = Depends(get_db),
):
    """Delete multiple bullets (e.g. an entire role)."""
    count = await bulk_delete(db, data)
    await db.commit()
    return {"deleted": count}


@router.get("/{bullet_id}", response_model=BulletBankEntryResponse)
async def read_bullet(bullet_id: str, db: AsyncSession = Depends(get_db)):
    """Get a single bullet."""
    bullet = await get_bullet(db, bullet_id)
    if not bullet:
        raise HTTPException(status_code=404, detail="Bullet not found")
    return BulletBankEntryResponse.model_validate(bullet)


@router.put("/{bullet_id}", response_model=BulletBankEntryResponse)
async def edit_bullet(
    bullet_id: str,
    data: BulletBankEntryUpdate,
    db: AsyncSession = Depends(get_db),
):
    """Update a bullet."""
    bullet = await update_bullet(db, bullet_id, data)
    if not bullet:
        raise HTTPException(status_code=404, detail="Bullet not found")
    await db.commit()
    return BulletBankEntryResponse.model_validate(bullet)


@router.delete("/{bullet_id}", status_code=204)
async def remove_bullet(bullet_id: str, db: AsyncSession = Depends(get_db)):
    """Delete a bullet."""
    ok = await delete_bullet(db, bullet_id)
    if not ok:
        raise HTTPException(status_code=404, detail="Bullet not found")
    await db.commit()
