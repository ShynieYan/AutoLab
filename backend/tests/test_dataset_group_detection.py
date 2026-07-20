from pathlib import Path

import pandas as pd

from app.dataset.analyzer import analyze_dataset


def test_unique_row_id_is_not_group_but_repeated_subject_id_is(tmp_path: Path) -> None:
    path = tmp_path / "medical.csv"
    pd.DataFrame({
        "Id": range(1, 13),
        "subject_id": [f"S{index // 3}" for index in range(12)],
        "feature": range(12),
        "target": ["yes", "no"] * 6,
    }).to_csv(path, index=False)
    summary = analyze_dataset(path)
    assert "Id" not in summary.group_candidates
    assert summary.group_candidates == ["subject_id"]
