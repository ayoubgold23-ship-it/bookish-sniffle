from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.deps import get_current_user
from app.db.base import get_db
from app.models.user import Bookmark, User
from app.models.tender import Tender
from app.schemas.tender import TenderListItem

router = APIRouter(prefix="/bookmarks", tags=["bookmarks"])


@router.get("", response_model=list[TenderListItem])
async def get_bookmarks(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(Tender)
        .join(Bookmark, Bookmark.tender_id == Tender.id)
        .where(Bookmark.user_id == current_user.id)
        .order_by(Bookmark.created_at.desc())
    )
    return result.scalars().all()


@router.post("/{tender_id}", status_code=201)
async def add_bookmark(
    tender_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    tender = await db.get(Tender, tender_id)
    if not tender:
        raise HTTPException(status_code=404, detail="Tender not found")

    existing = await db.execute(
        select(Bookmark).where(Bookmark.user_id == current_user.id, Bookmark.tender_id == tender_id)
    )
    if existing.scalar_one_or_none():
        return {"detail": "already bookmarked"}

    db.add(Bookmark(user_id=current_user.id, tender_id=tender_id))
    await db.commit()
    return {"detail": "bookmarked"}


@router.delete("/{tender_id}", status_code=204)
async def remove_bookmark(
    tender_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(Bookmark).where(Bookmark.user_id == current_user.id, Bookmark.tender_id == tender_id)
    )
    bm = result.scalar_one_or_none()
    if not bm:
        raise HTTPException(status_code=404, detail="Bookmark not found")
    await db.delete(bm)
    await db.commit()
