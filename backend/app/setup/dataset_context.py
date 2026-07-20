from pathlib import Path

from app.dataset.analyzer import analyze_dataset
from app.schemas.p0 import DatasetSummary


BACKEND_ROOT = Path(__file__).resolve().parents[2]
DATASET_STORAGE_DIR = BACKEND_ROOT / "workspace" / "datasets"


class DatasetContextNotFoundError(LookupError):
    pass


def load_dataset_summary(dataset_id: str) -> DatasetSummary:
    prefix = _dataset_prefix(dataset_id)
    matches = sorted(DATASET_STORAGE_DIR.glob(f"{prefix}_*"))
    if not matches:
        raise DatasetContextNotFoundError(f"未找到数据集：{dataset_id}")
    path = matches[0]
    filename = path.name.split("_", 1)[1] if "_" in path.name else path.name
    return analyze_dataset(path, filename=filename)


def _dataset_prefix(dataset_id: str) -> str:
    if not dataset_id.startswith("dataset-"):
        raise DatasetContextNotFoundError("数据集标识格式不正确。")
    prefix = dataset_id.removeprefix("dataset-")
    if len(prefix) != 12 or any(char not in "0123456789abcdef" for char in prefix.lower()):
        raise DatasetContextNotFoundError("数据集标识格式不正确。")
    return prefix

