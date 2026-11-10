"""
Progress Router.
Endpoints for longitudinal nutrient adherence and deficiency risk trajectories.
"""

from datetime import date
from typing import Any, Dict, Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.user import User
from app.auth import get_current_user
from app.services.progress_service import compute_longitudinal_progress

router = APIRouter(prefix="/progress", tags=["Longitudinal Progress"])


@router.get("/me", response_model=Dict[str, Any])
@router.get("/api/progress/me", response_model=Dict[str, Any])
def get_user_progress(
    as_of: Optional[date] = Query(None, description="End date for calculation window"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Retrieve multi-week progress tracking over 4, 8, and 12-week adherence windows."""
    return compute_longitudinal_progress(user_id=current_user.id, db=db, as_of_date=as_of)

