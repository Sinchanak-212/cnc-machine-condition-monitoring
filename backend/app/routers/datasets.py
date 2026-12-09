from __future__ import annotations

from fastapi import APIRouter, Depends, File, Form, Request, UploadFile
from sqlalchemy.orm import Session

from app.routers.health import get_db_session
from app.schemas.ml import DatasetsResponse, DatasetUploadResponse
from app.services.dataset_service import (
    MAX_DATASET_BYTES,
    list_datasets,
    save_and_validate_dataset,
)

router = APIRouter(tags=["datasets"])


@router.get("/datasets", response_model=DatasetsResponse)
def get_datasets(db: Session = Depends(get_db_session)) -> DatasetsResponse:
    return DatasetsResponse(items=list_datasets(db))


@router.post("/datasets/upload", response_model=DatasetUploadResponse)
async def upload_dataset(
    request: Request,
    file: UploadFile = File(...),
    name: str = Form(...),
    description: str | None = Form(default=None),
    db: Session = Depends(get_db_session),
) -> DatasetUploadResponse:
    raw_bytes = await file.read(MAX_DATASET_BYTES + 1)
    settings = request.app.state.settings
    return save_and_validate_dataset(
        session=db,
        datasets_dir=settings.datasets_dir,
        filename=file.filename or "dataset.csv",
        raw_bytes=raw_bytes,
        name=name,
        description=description,
    )

