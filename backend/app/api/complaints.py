
from uuid import uuid4, UUID
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.complaint import Complaint
from app.schemas.complaint import ComplaintCreate, ComplaintResponse


router = APIRouter(
    prefix="/api/v1/complaints",
    tags=["Complaints"]
)


class StatusUpdate(BaseModel):
    status: Literal["submitted", "in_progress", "resolved"]


def classify_complaint(description: str):
    text = description.lower()

    categories = {
        "road_damage": [
            "pothole", "road", "street damage", "broken road",
            "crack", "accident"
        ],
        "garbage": [
            "garbage", "waste", "rubbish", "trash", "dump"
        ],
        "water_supply": [
            "water", "drinking water", "water shortage", "leak"
        ],
        "drainage": [
            "drainage", "drain", "sewage", "flooding", "blocked drain"
        ],
        "streetlight": [
            "streetlight", "street light", "lamp", "dark road"
        ],
        "public_infrastructure": [
            "public building", "footpath", "bridge", "bus stop"
        ]
    }

    detected_category = "other"

    for category, keywords in categories.items():
        if any(word in text for word in keywords):
            detected_category = category
            break

    high_words = [
        "accident", "dangerous", "emergency", "school",
        "hospital", "flooding", "exposed wire", "injury"
    ]

    medium_words = [
        "large", "severe", "overflowing", "blocked",
        "damaged", "broken"
    ]

    if any(word in text for word in high_words):
        priority = "high"
    elif any(word in text for word in medium_words):
        priority = "medium"
    else:
        priority = "low"

    return detected_category, priority


@router.post("/", response_model=ComplaintResponse)
def create_complaint(
    payload: ComplaintCreate,
    db: Session = Depends(get_db)
):
    category, priority = classify_complaint(payload.description)

    complaint = Complaint(
        id=uuid4(),
        description=payload.description,
        category=category,
        location=payload.location,
        status="submitted"
    )

    db.add(complaint)
    db.commit()
    db.refresh(complaint)

    return {
        "id": complaint.id,
        "description": complaint.description,
        "category": complaint.category,
        "location": complaint.location,
        "status": complaint.status,
        "priority": priority
    }


@router.get("/")
def get_complaints(db: Session = Depends(get_db)):
    complaints = db.query(Complaint).order_by(
        Complaint.created_at.desc()
    ).all()

    results = []

    for complaint in complaints:
        _, priority = classify_complaint(complaint.description)

        results.append({
            "id": complaint.id,
            "description": complaint.description,
            "category": complaint.category,
            "location": complaint.location,
            "status": complaint.status,
            "priority": priority
        })

    return results


@router.patch("/{complaint_id}/status")
def update_complaint_status(
    complaint_id: UUID,
    payload: StatusUpdate,
    db: Session = Depends(get_db)
):
    complaint = db.query(Complaint).filter(
        Complaint.id == complaint_id
    ).first()

    if complaint is None:
        raise HTTPException(
            status_code=404,
            detail="Complaint not found"
        )

    complaint.status = payload.status
    db.commit()
    db.refresh(complaint)

    _, priority = classify_complaint(complaint.description)

    return {
        "id": complaint.id,
        "description": complaint.description,
        "category": complaint.category,
        "location": complaint.location,
        "status": complaint.status,
        "priority": priority
    }
