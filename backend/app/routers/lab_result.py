"""Lab results router for blood/lab value tracking and PDF report extraction."""
import io
import re
from typing import Any, Dict, List
from datetime import date, timedelta
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from pypdf import PdfReader
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.lab_result import LabResult
from app.schemas.lab_result import (
    LabResultCreate,
    LabResultUpdate,
    LabResultBatchCreate,
    LabResultResponse,
)
from app.auth import get_current_user
from app.models.user import User

router = APIRouter(prefix="/api/lab-results", tags=["Lab Results"])

BIOMARKER_SPECS = [
    {
        "test_name": "Hemoglobin",
        "patterns": [r"\b(?:hemoglobin|haemoglobin|hgb|hb)\b"],
        "default_unit": "g/dL",
        "default_ref": "12.1 - 17.2",
        "allowed_units": ["g/dL", "g/L", "mmol/L"],
    },
    {
        "test_name": "Ferritin",
        "patterns": [r"\b(?:serum\s+ferritin|ferritin)\b"],
        "default_unit": "ng/mL",
        "default_ref": "15 - 150",
        "allowed_units": ["ng/mL", "mcg/L", "ug/L", "µg/L"],
    },
    {
        "test_name": "Iron",
        "patterns": [r"\b(?:serum\s+iron|iron)\b"],
        "default_unit": "µg/dL",
        "default_ref": "60 - 170",
        "allowed_units": ["µg/dL", "ug/dL", "mcg/dL", "umol/L", "µmol/L"],
    },
    {
        "test_name": "Vitamin B12",
        "patterns": [r"\b(?:vitamin\s*b[- ]?12|vit\.?\s*b[- ]?12|cyanocobalamin|cobalamin|b12)\b"],
        "default_unit": "pg/mL",
        "default_ref": "200 - 900",
        "allowed_units": ["pg/mL", "pmol/L", "ng/L"],
    },
    {
        "test_name": "Vitamin D",
        "patterns": [r"\b(?:25[- ]?(?:oh|hydroxy)\s*vitamin\s*d3?|vitamin\s*d\s*total|vitamin\s*d3?|vit\.?\s*d3?)\b"],
        "default_unit": "ng/mL",
        "default_ref": "30 - 100",
        "allowed_units": ["ng/mL", "nmol/L"],
    },
    {
        "test_name": "Calcium",
        "patterns": [r"\b(?:serum\s+calcium|calcium)\b"],
        "default_unit": "mg/dL",
        "default_ref": "8.5 - 10.2",
        "allowed_units": ["mg/dL", "mmol/L"],
    },
]

UNIT_REGEX = r"(g/dL|g/L|ng/mL|pg/mL|mg/dL|mcg/dL|ug/dL|µg/dL|mcg/L|ug/L|µg/L|mmol/L|nmol/L|pmol/L|umol/L|µmol/L|ng/L)"


def _extract_biomarkers_from_text(text: str) -> List[Dict[str, Any]]:
    """Regex-parse supported biomarkers, values, and units from extracted PDF text (including multiline tables)."""
    extracted: List[Dict[str, Any]] = []
    lines = [line.strip() for line in text.splitlines() if line.strip()]

    for spec in BIOMARKER_SPECS:
        found = None
        for idx, line in enumerate(lines):
            for pat in spec["patterns"]:
                m = re.search(pat, line, re.IGNORECASE)
                if m:
                    # Look on the remainder of the current line plus the next 2 lines for multiline PDF tables
                    window = " ".join([line[m.end():]] + lines[idx + 1 : idx + 3])
                    val_match = re.search(
                        rf"[:\-\s]*([0-9]+(?:\.[0-9]+)?)\s*(?:{UNIT_REGEX})?",
                        window,
                        re.IGNORECASE,
                    )
                    if val_match:
                        val = float(val_match.group(1))
                        raw_unit = val_match.group(2)
                        unit = raw_unit if raw_unit else spec["default_unit"]
                        found = {
                            "test_name": spec["test_name"],
                            "result_value": val,
                            "unit": unit,
                            "reference_range": spec["default_ref"],
                            "notes": "",
                        }
                        break
            if found:
                break
        if found:
            extracted.append(found)

    return extracted


@router.get("/", response_model=List[LabResultResponse])
def list_lab_results(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """List all lab results for the current user."""
    results = (
        db.query(LabResult)
        .filter(LabResult.user_id == current_user.id)
        .order_by(LabResult.test_date.desc(), LabResult.id.desc())
        .all()
    )
    return results


@router.get("/date/{query_date}", response_model=List[LabResultResponse])
def get_lab_results_by_date(
    query_date: date,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Get lab results for a specific date."""
    results = (
        db.query(LabResult)
        .filter(LabResult.user_id == current_user.id, LabResult.test_date == query_date)
        .order_by(LabResult.id.desc())
        .all()
    )
    return results


@router.post("/parse-pdf")
async def parse_lab_report_pdf(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
):
    """Extract biomarker values and units from an uploaded PDF lab report without saving."""
    filename = file.filename or "report.pdf"
    if not filename.lower().endswith(".pdf"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only PDF files are supported.",
        )

    content = await file.read()
    if not content:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded PDF file is empty.",
        )
    if len(content) > 10 * 1024 * 1024:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail="PDF file exceeds the 10 MB size limit.",
        )
    if not content[:5].startswith(b"%PDF-"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid PDF file format.",
        )

    try:
        reader = PdfReader(io.BytesIO(content))
        full_text = "\n".join((page.extract_text() or "") for page in reader.pages)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Failed to read PDF file: {str(exc)}",
        )

    if not full_text.strip():
        return {
            "pdf_filename": filename,
            "extracted_results": [],
            "is_scanned": True,
            "warning": "This PDF appears to contain scanned images without selectable text. Please use Manual Entry.",
        }

    extracted = _extract_biomarkers_from_text(full_text)
    return {
        "pdf_filename": filename,
        "extracted_results": extracted,
        "is_scanned": False,
    }


def _validate_test_date(test_date: date, current_user: User) -> None:
    today = date.today()
    min_historical = today - timedelta(days=365 * 5)
    if test_date > today:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Test date cannot be in the future (today is {today}).",
        )
    if test_date < min_historical:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Test date cannot be older than 5 years ({min_historical}).",
        )


@router.post("/batch", response_model=List[LabResultResponse], status_code=status.HTTP_201_CREATED)
def batch_create_lab_results(
    data: LabResultBatchCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Save multiple confirmed blood test biomarkers for a test_date in one transaction."""
    _validate_test_date(data.test_date, current_user)
    if not data.items:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="At least one biomarker result is required.",
        )

    records: List[LabResult] = []
    try:
        for item in data.items:
            rec = LabResult(
                user_id=current_user.id,
                test_name=item.test_name.strip(),
                result_value=item.result_value,
                unit=item.unit.strip(),
                reference_range=item.reference_range.strip() if item.reference_range else None,
                test_date=data.test_date,
                notes=item.notes.strip() if item.notes else None,
                source=(data.source or "manual").strip(),
                pdf_filename=data.pdf_filename,
            )
            db.add(rec)
            records.append(rec)
        db.commit()
        for rec in records:
            db.refresh(rec)
        return records
    except Exception as exc:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Failed to save lab results: {str(exc)}")


@router.post("/", response_model=LabResultResponse, status_code=status.HTTP_201_CREATED)
def create_lab_result(
    data: LabResultCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Record new lab/blood test results."""
    _validate_test_date(data.test_date, current_user)

    result = LabResult(user_id=current_user.id, **data.model_dump())
    try:
        db.add(result)
        db.commit()
        db.refresh(result)
        return result
    except Exception as exc:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Failed to record lab result: {str(exc)}")


@router.put("/{result_id}", response_model=LabResultResponse)
def update_lab_result(
    result_id: int,
    data: LabResultUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Update an existing lab result (value, unit, test_date, reference_range, or notes)."""
    result = (
        db.query(LabResult)
        .filter(LabResult.id == result_id, LabResult.user_id == current_user.id)
        .first()
    )
    if not result:
        raise HTTPException(status_code=404, detail="Lab result not found")

    if data.test_date is not None:
        _validate_test_date(data.test_date, current_user)
    if data.result_value is not None and data.result_value < 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Result value cannot be negative.",
        )

    allowed_fields = {"result_value", "unit", "test_date", "reference_range", "notes"}
    update_data = data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        if field in allowed_fields:
            if isinstance(value, str):
                value = value.strip() or None
                if field == "unit" and not value:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail="Unit cannot be empty.",
                    )
            setattr(result, field, value)

    try:
        db.commit()
        db.refresh(result)
        return result
    except Exception as exc:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Failed to update lab result: {str(exc)}")


@router.delete("/{result_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_lab_result(
    result_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Delete a lab result record (allowed for today's records only)."""
    today = date.today()
    result = (
        db.query(LabResult)
        .filter(LabResult.id == result_id, LabResult.user_id == current_user.id)
        .first()
    )
    if not result:
        raise HTTPException(status_code=404, detail="Lab result not found")

    if abs((today - result.test_date).days) > 1:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only today's blood test records can be deleted.",
        )
    try:
        db.delete(result)
        db.commit()
    except Exception as exc:
        db.rollback()
        raise HTTPException(status_code=500, detail=f"Failed to delete lab result: {str(exc)}")
