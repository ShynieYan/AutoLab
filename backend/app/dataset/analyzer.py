from pathlib import Path
from typing import Any, Optional, Union
from uuid import uuid4

import pandas as pd

from app.dataset.loader import load_dataset
from app.schemas.p0 import ColumnSummary, DatasetSummary


TARGET_KEYWORDS = {"target", "label", "class", "outcome", "y"}
GROUP_KEYWORDS = {"subject", "patient", "user", "group", "device", "participant"}


def analyze_dataset(file_path: Union[str, Path], filename: Optional[str] = None, preview_rows: Optional[int] = None) -> DatasetSummary:
    path = Path(file_path)
    dataframe = load_dataset(path)
    rows, columns = dataframe.shape

    column_summaries = [_summarize_column(dataframe, column) for column in dataframe.columns]
    group_candidates = _find_group_candidates(dataframe)
    target_candidates = _find_target_candidates(dataframe, group_candidates)

    for summary in column_summaries:
        if summary.name in target_candidates:
            summary.role_hint = "target"
        elif summary.name in group_candidates:
            summary.role_hint = "group"

    return DatasetSummary(
        dataset_id=_build_dataset_id(path),
        filename=filename or path.name,
        source_path=str(path.resolve()),
        file_size_bytes=path.stat().st_size,
        format=path.suffix.lower().lstrip("."),
        rows=rows,
        columns=columns,
        preview=_build_preview(dataframe, preview_rows),
        column_summaries=column_summaries,
        target_candidates=target_candidates,
        group_candidates=group_candidates,
    )


def _summarize_column(dataframe: pd.DataFrame, column: Any) -> ColumnSummary:
    series = dataframe[column]
    missing_count = int(series.isna().sum())
    row_count = len(series)
    return ColumnSummary(
        name=str(column),
        dtype=_normalize_dtype(series),
        missing_count=missing_count,
        missing_ratio=round(missing_count / row_count, 6) if row_count else 0,
        unique_count=int(series.nunique(dropna=True)),
    )


def _normalize_dtype(series: pd.Series) -> str:
    if pd.api.types.is_bool_dtype(series):
        return "bool"
    if pd.api.types.is_integer_dtype(series):
        return "int"
    if pd.api.types.is_float_dtype(series):
        return "float"
    if pd.api.types.is_datetime64_any_dtype(series):
        return "datetime"
    if pd.api.types.is_categorical_dtype(series):
        return "category"
    return "string"


def _build_preview(dataframe: pd.DataFrame, preview_rows: Optional[int]) -> list[dict[str, Any]]:
    preview = dataframe if preview_rows is None else dataframe.head(preview_rows)
    records: list[dict[str, Any]] = []
    for row in preview.to_dict(orient="records"):
        records.append({str(key): _to_json_value(value) for key, value in row.items()})
    return records


def build_full_preview(file_path: Union[str, Path]) -> list[dict[str, Any]]:
    dataframe = load_dataset(Path(file_path))
    return _build_preview(dataframe, None)


def _build_dataset_id(path: Path) -> str:
    prefix = path.name.split("_", 1)[0]
    if len(prefix) == 12 and all(char in "0123456789abcdef" for char in prefix.lower()):
        return f"dataset-{prefix}"
    return f"dataset-{uuid4().hex[:12]}"


def _to_json_value(value: Any) -> Any:
    if pd.isna(value):
        return None
    if hasattr(value, "item"):
        value = value.item()
    if hasattr(value, "isoformat"):
        return value.isoformat()
    return value


def _find_target_candidates(dataframe: pd.DataFrame, group_candidates: list[str]) -> list[str]:
    keyword_matches: list[str] = []
    feature_matches: list[str] = []
    group_set = set(group_candidates)

    for column in dataframe.columns:
        column_name = str(column)
        if column_name in group_set:
            continue

        normalized = _normalize_name(column_name)
        if _matches_keywords(normalized, TARGET_KEYWORDS):
            keyword_matches.append(column_name)
        elif _looks_like_low_unique_target(dataframe[column]):
            feature_matches.append(column_name)

    return _dedupe(keyword_matches + feature_matches)


def _find_group_candidates(dataframe: pd.DataFrame) -> list[str]:
    candidates: list[str] = []
    row_count = len(dataframe)

    for column in dataframe.columns:
        column_name = str(column)
        normalized = _normalize_name(column_name)
        unique_count = int(dataframe[column].nunique(dropna=True))
        if _matches_keywords(normalized, GROUP_KEYWORDS) and _has_reasonable_group_cardinality(unique_count, row_count):
            candidates.append(column_name)

    return candidates


def _looks_like_low_unique_target(series: pd.Series) -> bool:
    row_count = len(series)
    unique_count = int(series.nunique(dropna=True))
    if unique_count < 2 or row_count == 0:
        return False

    if pd.api.types.is_bool_dtype(series):
        return True

    if pd.api.types.is_object_dtype(series) or pd.api.types.is_categorical_dtype(series):
        max_unique = min(20, max(3, int(row_count * 0.5)))
        return unique_count <= max_unique

    max_unique = min(10, max(2, int(row_count * 0.2)))
    return unique_count <= max_unique


def _has_reasonable_group_cardinality(unique_count: int, row_count: int) -> bool:
    if row_count == 0:
        return False
    # A useful group must repeat. A fully unique Id is normally a row identifier,
    # not evidence that multiple records belong to the same subject.
    return 1 < unique_count < row_count


def _normalize_name(name: str) -> str:
    return name.strip().lower().replace("-", "_").replace(" ", "_")


def _matches_keywords(normalized_name: str, keywords: set[str]) -> bool:
    tokens = {token for token in normalized_name.split("_") if token}
    return any(keyword in tokens or normalized_name.endswith(f"_{keyword}") for keyword in keywords)


def _dedupe(values: list[str]) -> list[str]:
    seen: set[str] = set()
    result: list[str] = []
    for value in values:
        if value in seen:
            continue
        seen.add(value)
        result.append(value)
    return result
