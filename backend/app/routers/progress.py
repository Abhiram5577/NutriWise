"""Longitudinal Progress Router (4, 8, and 12-week tracking)."""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.auth import get_current_user
from app.database import get_db
from app.models.user import User
from app.services.progress_service import compute_longitudinal_progress

router = APIRouter(prefix="/api/progress", tags=["Progress"])


@router.get("/longitudinal")
def get_longitudinal_progress(
    weeks: int = Query(12, description="Tracking horizon in weeks (4, 8, or 12)"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Return 4, 8, or 12-week deficiency risk trend, nutrient deltas, and plan adherence."""
    if weeks not in (4, 8, 12):
        raise HTTPException(status_code=400, detail="weeks must be 4, 8, or 12.")
    return compute_longitudinal_progress(db=db, user_id=current_user.id, weeks=weeks)
