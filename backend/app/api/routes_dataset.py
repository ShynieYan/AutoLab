from pathlib import Path
from typing import Optional
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Query, UploadFile

from app.dataset.loader import DatasetLoadError
from app.dataset.analyzer import analyze_dataset, build_full_preview
from app.schemas.p0 import DatasetSummary, FullDatasetPreview

router = APIRouter()

BACKEND_ROOT = Path(__file__).resolve().parents[2]
DATASET_STORAGE_DIR = BACKEND_ROOT / "workspace" / "datasets"


@router.post("/preview", response_model=DatasetSummary)
async def preview_dataset(file: UploadFile) -> DatasetSummary:
    filename = file.filename or "uploaded_dataset.csv"
    suffix = Path(filename).suffix
    if not suffix:
        raise HTTPException(status_code=400, detail="Uploaded dataset must have a .csv or .xlsx extension.")

    DATASET_STORAGE_DIR.mkdir(parents=True, exist_ok=True)
    safe_name = Path(filename).name
    stored_path = DATASET_STORAGE_DIR / f"{uuid4().hex[:12]}_{safe_name}"
    stored_path.write_bytes(await file.read())

    try:
        return analyze_dataset(stored_path, filename=filename)
    except DatasetLoadError as exc:
        stored_path.unlink(missing_ok=True)
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/{dataset_id}/full-preview", response_model=FullDatasetPreview)
def full_dataset_preview(dataset_id: str, source_path: Optional[str] = Query(default=None)) -> FullDatasetPreview:
    if not dataset_id.startswith("dataset-"):
        raise HTTPException(status_code=400, detail="Invalid dataset_id.")

    storage_prefix = dataset_id.removeprefix("dataset-")
    matches = sorted(DATASET_STORAGE_DIR.glob(f"{storage_prefix}_*"))
    if matches:
        path = matches[0]
    elif source_path:
        path = Path(source_path)
        if not path.exists() or not _is_allowed_dataset_path(path):
            raise HTTPException(status_code=404, detail="Dataset file was not found for this session.")
    else:
        raise HTTPException(status_code=404, detail="Dataset file was not found for this session.")

    try:
        data = build_full_preview(path)
    except DatasetLoadError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    columns = len(data[0]) if data else 0
    return FullDatasetPreview(
        dataset_id=dataset_id,
        filename=path.name.split("_", 1)[1] if "_" in path.name else path.name,
        rows=len(data),
        columns=columns,
        data=data,
    )


def _is_allowed_dataset_path(path: Path) -> bool:
    try:
        resolved_path = path.resolve()
        resolved_storage = DATASET_STORAGE_DIR.resolve()
        return resolved_path.is_file() and resolved_storage in resolved_path.parents
    except OSError:
        return False
