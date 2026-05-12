from datetime import datetime
from math import ceil

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select, func, or_, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.base import get_db
from app.models.tender import Tender
from app.schemas.tender import TenderRead, TenderListItem, PaginatedTenders

router = APIRouter(prefix="/tenders", tags=["tenders"])


def _apply_filters(stmt, keyword, organisme, region, type_marche, procedure, statut, source,
                   date_pub_from, date_pub_to, date_ouv_from, date_ouv_to,
                   montant_min, montant_max):
    if keyword:
        stmt = stmt.where(
            or_(
                Tender.objet.ilike(f"%{keyword}%"),
                Tender.organisme.ilike(f"%{keyword}%"),
                Tender.wilaya.ilike(f"%{keyword}%"),
                Tender.type_marche.ilike(f"%{keyword}%"),
            )
        )
    if organisme:
        stmt = stmt.where(Tender.organisme.ilike(f"%{organisme}%"))
    if region:
        stmt = stmt.where(Tender.region == region)
    if type_marche:
        stmt = stmt.where(Tender.type_marche == type_marche)
    if procedure:
        stmt = stmt.where(Tender.procedure == procedure)
    if statut:
        stmt = stmt.where(Tender.statut == statut)
    if source:
        stmt = stmt.where(Tender.source == source)
    if date_pub_from:
        stmt = stmt.where(Tender.date_publication >= date_pub_from)
    if date_pub_to:
        stmt = stmt.where(Tender.date_publication <= date_pub_to)
    if date_ouv_from:
        stmt = stmt.where(Tender.date_ouverture >= date_ouv_from)
    if date_ouv_to:
        stmt = stmt.where(Tender.date_ouverture <= date_ouv_to)
    if montant_min is not None:
        stmt = stmt.where(Tender.montant_estime >= montant_min)
    if montant_max is not None:
        stmt = stmt.where(Tender.montant_estime <= montant_max)
    return stmt


@router.get("", response_model=PaginatedTenders)
async def list_tenders(
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
    keyword: str | None = None,
    organisme: str | None = None,
    region: str | None = None,
    type_marche: str | None = None,
    procedure: str | None = None,
    statut: str | None = None,
    source: str | None = None,
    date_pub_from: datetime | None = None,
    date_pub_to: datetime | None = None,
    date_ouv_from: datetime | None = None,
    date_ouv_to: datetime | None = None,
    montant_min: float | None = None,
    montant_max: float | None = None,
    sort_by: str = Query("date_publication", enum=["date_publication", "date_ouverture", "montant_estime"]),
    db: AsyncSession = Depends(get_db),
):
    base = select(Tender)
    base = _apply_filters(
        base, keyword, organisme, region, type_marche, procedure, statut, source,
        date_pub_from, date_pub_to, date_ouv_from, date_ouv_to, montant_min, montant_max,
    )

    count_stmt = select(func.count()).select_from(base.subquery())
    total = (await db.execute(count_stmt)).scalar_one()

    sort_col = getattr(Tender, sort_by, Tender.date_publication)
    items_stmt = base.order_by(sort_col.desc().nullslast()).offset((page - 1) * size).limit(size)
    items = (await db.execute(items_stmt)).scalars().all()

    return PaginatedTenders(
        items=[TenderListItem.model_validate(t) for t in items],
        total=total,
        page=page,
        size=size,
        pages=ceil(total / size) if total else 0,
    )


@router.get("/active", response_model=PaginatedTenders)
async def active_tenders(
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    now = datetime.utcnow()
    stmt = select(Tender).where(Tender.date_ouverture > now, Tender.statut == "active")
    count_stmt = select(func.count()).select_from(stmt.subquery())
    total = (await db.execute(count_stmt)).scalar_one()
    items = (await db.execute(stmt.order_by(Tender.date_ouverture.asc()).offset((page - 1) * size).limit(size))).scalars().all()

    return PaginatedTenders(
        items=[TenderListItem.model_validate(t) for t in items],
        total=total, page=page, size=size, pages=ceil(total / size) if total else 0,
    )


@router.get("/search", response_model=PaginatedTenders)
async def search_tenders(
    q: str,
    page: int = Query(1, ge=1),
    size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    stmt = select(Tender).where(
        or_(
            Tender.objet.ilike(f"%{q}%"),
            Tender.organisme.ilike(f"%{q}%"),
            Tender.wilaya.ilike(f"%{q}%"),
            Tender.type_marche.ilike(f"%{q}%"),
        )
    )
    count_stmt = select(func.count()).select_from(stmt.subquery())
    total = (await db.execute(count_stmt)).scalar_one()
    items = (await db.execute(stmt.order_by(Tender.date_publication.desc()).offset((page - 1) * size).limit(size))).scalars().all()

    return PaginatedTenders(
        items=[TenderListItem.model_validate(t) for t in items],
        total=total, page=page, size=size, pages=ceil(total / size) if total else 0,
    )


@router.get("/{tender_id}", response_model=TenderRead)
async def get_tender(tender_id: int, db: AsyncSession = Depends(get_db)):
    from fastapi import HTTPException
    result = await db.get(Tender, tender_id)
    if not result:
        raise HTTPException(status_code=404, detail="Tender not found")
    return TenderRead.model_validate(result)
