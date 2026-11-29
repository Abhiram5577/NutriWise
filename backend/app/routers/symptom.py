"""Symptom tracking router."""
from typing import List, Dict, Any
from datetime import date, timedelta
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.symptom import Symptom
from app.schemas.symptom import (
    SymptomCreate,
    SymptomUpdate,
    SymptomBatchCreate,
    SymptomResponse,
)
from app.auth import get_current_user
from app.models.user import User

router = APIRouter(prefix="/api/symptoms", tags=["Symptoms"])


def _get_signup_date(user: User) -> date:
    return user.created_at.date() if user.created_at else date.today()


@router.get("/", response_model=List[SymptomResponse])
def list_symptoms(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List all symptom records for the current user, newest first."""
    symptoms = (
        db.query(Symptom)
        .filter(Symptom.user_id == current_user.id)
        .order_by(Symptom.symptom_date.desc(), Symptom.id.desc())
        .all()
    )
    return symptoms


@router.get("/trends")
def get_symptom_trends(
    days: int = Query(30, ge=1, le=365),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> List[Dict[str, Any]]:
    """Return symptom frequency counts over the last N days for the logged-in user."""
    since_date = date.today() - timedelta(days=days - 1)
    rows = (
        db.query(Symptom.symptom_name, func.count(Symptom.id).label("count"))
        .filter(
            Symptom.user_id == current_user.id,
            Symptom.symptom_date >= since_date,
            Symptom.symptom_date <= date.today(),
        )
        .group_by(Symptom.symptom_name)
        .order_by(func.count(Symptom.id).desc(), Symptom.symptom_name.asc())
        .all()
    )
    return [{"symptom_name": row.symptom_name, "count": int(row.count)} for row in rows]


@router.get("/date/{query_date}", response_model=List[SymptomResponse])
def get_symptoms_by_date(
    query_date: date,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get symptom records for a specific date within [signup_date, today]."""
    today = date.today()
    signup_date = _get_signup_date(current_user)
    if query_date < signup_date or query_date > today:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Date must be between {signup_date} and {today}.",
        )

    symptoms = (
        db.query(Symptom)
        .filter(Symptom.user_id == current_user.id, Symptom.symptom_date == query_date)
        .order_by(Symptom.id.desc())
        .all()
    )
    return symptoms


@router.post("/", response_model=SymptomResponse, status_code=status.HTTP_201_CREATED)
def create_symptom(
    data: SymptomCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Record or upsert a symptom (today or past date, future dates disallowed)."""
    today = date.today()
    if data.symptom_date > today:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot log symptoms for a future date.",
        )

    clean_name = data.symptom_name.strip()
    existing = (
        db.query(Symptom)
        .filter(
            Symptom.user_id == current_user.id,
            Symptom.symptom_date == data.symptom_date,
            func.lower(func.trim(Symptom.symptom_name)) == clean_name.lower(),
        )
        .first()
    )
    try:
        if existing:
            existing.severity = data.severity
            if data.notes is not None:
                existing.notes = data.notes.strip() or None
            db.commit()
            db.refresh(existing)
            return existing

        symptom = Symptom(
            user_id=current_user.id,
            symptom_name=clean_name,
            severity=data.severity,
            symptom_date=data.symptom_date,
            notes=data.notes.strip() if data.notes else None,
        )
        db.add(symptom)
        db.commit()
        db.refresh(symptom)
        return symptom
    except Exception as exc:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Failed to record symptom: {str(exc)}")


@router.post("/batch", response_model=List[SymptomResponse], status_code=status.HTTP_201_CREATED)
def batch_save_symptoms(
    data: SymptomBatchCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Batch save/upsert experienced symptoms and delete deselected ('none') ones for a date <= today."""
    today = date.today()
    if data.symptom_date > today:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot log symptoms for a future date.",
        )

    saved_records: List[Symptom] = []
    seen_names = set()

    try:
        for item in data.items:
            clean_name = item.symptom_name.strip()
            if not clean_name:
                continue
            name_key = clean_name.lower()
            if name_key in seen_names:
                continue
            seen_names.add(name_key)

            existing_matches = (
                db.query(Symptom)
                .filter(
                    Symptom.user_id == current_user.id,
                    Symptom.symptom_date == data.symptom_date,
                    func.lower(func.trim(Symptom.symptom_name)) == name_key,
                )
                .order_by(Symptom.id.asc())
                .all()
            )

            if item.severity == "none":
                for dup in existing_matches:
                    db.delete(dup)
                continue

            if existing_matches:
                primary = existing_matches[0]
                primary.severity = item.severity
                if item.notes is not None:
                    primary.notes = item.notes.strip() or None
                for dup in existing_matches[1:]:
                    db.delete(dup)
                saved_records.append(primary)
            else:
                record = Symptom(
                    user_id=current_user.id,
                    symptom_name=clean_name,
                    severity=item.severity,
                    symptom_date=data.symptom_date,
                    notes=item.notes.strip() if item.notes else None,
                )
                db.add(record)
                saved_records.append(record)

        db.commit()
        for rec in saved_records:
            db.refresh(rec)
        return saved_records
    except Exception as exc:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Failed to batch save symptoms: {str(exc)}")


@router.put("/{symptom_id}", response_model=SymptomResponse)
def update_symptom(
    symptom_id: int,
    data: SymptomUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Update an existing symptom (future dates disallowed)."""
    today = date.today()
    symptom = (
        db.query(Symptom)
        .filter(Symptom.id == symptom_id, Symptom.user_id == current_user.id)
        .first()
    )
    if not symptom:
        raise HTTPException(status_code=404, detail="Symptom not found")

    if data.symptom_date is not None and data.symptom_date > today:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Symptom date cannot be in the future.",
        )

    update_data = data.model_dump(exclude_unset=True)
    target_name = (update_data.get("symptom_name") or symptom.symptom_name).strip()
    target_date = update_data.get("symptom_date") or symptom.symptom_date

    duplicate = (
        db.query(Symptom)
        .filter(
            Symptom.user_id == current_user.id,
            Symptom.id != symptom.id,
            Symptom.symptom_date == target_date,
            func.lower(func.trim(Symptom.symptom_name)) == target_name.lower(),
        )
        .first()
    )
    if duplicate:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"'{target_name}' is already logged for {target_date}.",
        )

    for field, value in update_data.items():
        setattr(symptom, field, value.strip() if isinstance(value, str) and field == "symptom_name" else value)

    try:
        db.commit()
        db.refresh(symptom)
        return symptom
    except Exception as exc:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Failed to update symptom: {str(exc)}")


@router.delete("/{symptom_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_symptom(
    symptom_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Delete any symptom record belonging to the current user."""
    symptom = (
        db.query(Symptom)
        .filter(Symptom.id == symptom_id, Symptom.user_id == current_user.id)
        .first()
    )
    if not symptom:
        raise HTTPException(status_code=404, detail="Symptom not found")

    try:
        db.delete(symptom)
        db.commit()
    except Exception as exc:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Failed to delete symptom: {str(exc)}")
