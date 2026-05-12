from fastapi import APIRouter, Depends
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from datetime import datetime, timedelta

from app.db.base import get_db
from app.models.tender import Tender

router = APIRouter(prefix="/stats", tags=["stats"])


@router.get("")
async def get_stats(db: AsyncSession = Depends(get_db)):
    now = datetime.utcnow()
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    yesterday = now - timedelta(hours=24)

    total = (await db.execute(select(func.count(Tender.id)))).scalar_one()
    active = (await db.execute(
        select(func.count(Tender.id)).where(Tender.statut == "active", Tender.date_ouverture > now)
    )).scalar_one()
    closing_today = (await db.execute(
        select(func.count(Tender.id)).where(
            Tender.date_ouverture >= today_start,
            Tender.date_ouverture < today_start + timedelta(days=1),
        )
    )).scalar_one()
    new_24h = (await db.execute(
        select(func.count(Tender.id)).where(Tender.created_at >= yesterday)
    )).scalar_one()

    by_type = (await db.execute(
        select(Tender.type_marche, func.count(Tender.id))
        .group_by(Tender.type_marche)
        .order_by(func.count(Tender.id).desc())
    )).all()

    by_region = (await db.execute(
        select(Tender.region, func.count(Tender.id))
        .where(Tender.region != None)  # noqa: E711
        .group_by(Tender.region)
        .order_by(func.count(Tender.id).desc())
        .limit(12)
    )).all()

    return {
        "total": total,
        "active": active,
        "closing_today": closing_today,
        "new_24h": new_24h,
        "by_type": [{"type": t, "count": c} for t, c in by_type],
        "by_region": [{"region": r, "count": c} for r, c in by_region],
    }
