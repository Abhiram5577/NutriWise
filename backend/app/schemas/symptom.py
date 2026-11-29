"""Pydantic schemas for symptom tracking."""
from datetime import date
from typing import List, Optional
from pydantic import BaseModel, field_validator


VALID_SEVERITIES = ("none", "mild", "moderate", "severe")


def _validate_severity(v: str) -> str:
    cleaned = v.strip().lower()
    if cleaned not in VALID_SEVERITIES:
        raise ValueError(f"Severity must be one of {list(VALID_SEVERITIES)}")
    return cleaned


class SymptomCreate(BaseModel):
    symptom_name: str
    severity: str
    symptom_date: date
    notes: Optional[str] = None

    @field_validator("severity")
    @classmethod
    def severity_must_be_valid(cls, v: str) -> str:
        return _validate_severity(v)


class SymptomUpdate(BaseModel):
    symptom_name: Optional[str] = None
    severity: Optional[str] = None
    symptom_date: Optional[date] = None
    notes: Optional[str] = None

    @field_validator("severity")
    @classmethod
    def severity_must_be_valid(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return v
        return _validate_severity(v)


class SymptomBatchItem(BaseModel):
    symptom_name: str
    severity: str
    notes: Optional[str] = None

    @field_validator("severity")
    @classmethod
    def severity_must_be_valid(cls, v: str) -> str:
        return _validate_severity(v)


class SymptomBatchCreate(BaseModel):
    symptom_date: date
    items: List[SymptomBatchItem]


class SymptomResponse(BaseModel):
    id: int
    user_id: int
    symptom_name: str
    severity: str
    symptom_date: date
    notes: Optional[str] = None

    class Config:
        from_attributes = True
