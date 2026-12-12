
from pathlib import Path
from uuid import UUID

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.complaint import Complaint


router = APIRouter(
    prefix="/api/v1/complaints",
    tags=["Complaint Photos"]
)

UPLOAD_DIR = Path(__file__).resolve().parents[2] / "uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

MAX_FILE_SIZE = 5 * 1024 * 1024  # 5 MB


@router.post("/{complaint_id}/photo")
async def upload_complaint_photo(
    complaint_id: UUID,
    photo: UploadFile = File(...),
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

    if photo.content_type not in [
        "image/jpeg",
        "image/png"
    ]:
        raise HTTPException(
            status_code=400,
            detail="Only JPG and PNG images are allowed"
        )

    content = await photo.read(MAX_FILE_SIZE + 1)

    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=400,
            detail="Image must be smaller than 5 MB"
        )

    if content.startswith(b"\xff\xd8\xff"):
        extension = ".jpg"
    elif content.startswith(b"\x89PNG\r\n\x1a\n"):
        extension = ".png"
    else:
        raise HTTPException(
            status_code=400,
            detail="Invalid image file"
        )

    filename = f"complaint_{complaint_id}{extension}"
    file_path = UPLOAD_DIR / filename

    # Keep only one photograph per complaint.
    for old_file in UPLOAD_DIR.glob(
        f"complaint_{complaint_id}.*"
    ):
        old_file.unlink()

    file_path.write_bytes(content)

    return {
        "message": "Photograph uploaded successfully",
        "filename": filename
    }


@router.get("/{complaint_id}/photo")
def get_complaint_photo(
    complaint_id: UUID,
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

    matching_files = list(
        UPLOAD_DIR.glob(f"complaint_{complaint_id}.*")
    )

    if not matching_files:
        raise HTTPException(
            status_code=404,
            detail="No photograph found"
        )

    return FileResponse(matching_files[0])
