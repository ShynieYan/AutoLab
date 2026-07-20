from pathlib import Path
from typing import Union
from zipfile import BadZipFile

import pandas as pd


class DatasetLoadError(ValueError):
    pass


SUPPORTED_EXTENSIONS = {".csv", ".xlsx"}


def load_dataset(file_path: Union[str, Path]) -> pd.DataFrame:
    path = Path(file_path)
    if not path.exists():
        raise DatasetLoadError(f"Dataset file does not exist: {path}")

    extension = path.suffix.lower()
    if extension not in SUPPORTED_EXTENSIONS:
        supported = ", ".join(sorted(SUPPORTED_EXTENSIONS))
        raise DatasetLoadError(f"Unsupported dataset format '{extension}'. Supported formats: {supported}")

    try:
        if extension == ".csv":
            return pd.read_csv(path)
        return pd.read_excel(path, engine="openpyxl")
    except pd.errors.EmptyDataError as exc:
        raise DatasetLoadError("Dataset file is empty or has no readable columns.") from exc
    except pd.errors.ParserError as exc:
        raise DatasetLoadError(f"Dataset file could not be parsed: {exc}") from exc
    except UnicodeDecodeError as exc:
        raise DatasetLoadError(f"Dataset file encoding error: {exc}") from exc
    except BadZipFile as exc:
        raise DatasetLoadError("Dataset file is not a valid XLSX workbook.") from exc
    except ValueError as exc:
        raise DatasetLoadError(f"Dataset file format error: {exc}") from exc
