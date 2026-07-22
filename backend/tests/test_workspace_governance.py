from datetime import datetime, timezone
from pathlib import Path

from app.workspace.schemas import WorkspaceCleanupRequest
from app.workspace.service import WorkspaceService


def test_workspace_inventory_and_cleanup_are_scoped(tmp_path: Path):
    roots = {name: tmp_path / name for name in ("uploads", "plans", "experiments", "agent", "exports", "temporary")}
    roots["temporary"].mkdir(parents=True)
    target = roots["temporary"] / "old.tmp"
    target.write_text("temporary", encoding="utf-8")
    service = WorkspaceService(roots)
    inventory = service.inventory()
    assert inventory.total_file_count == 1
    plan = service.preview(WorkspaceCleanupRequest(categories=["temporary"], older_than_days=0))
    assert plan.deletable_file_count == 1
    result = service.execute(plan.cleanup_id)
    assert result.deleted_file_count == 1
    assert not target.exists()


def test_workspace_cleanup_protects_business_entity_categories(tmp_path: Path):
    roots = {name: tmp_path / name for name in ("uploads", "plans", "experiments", "agent", "exports", "temporary")}
    roots["experiments"].mkdir(parents=True)
    record = roots["experiments"] / "run-1.json"
    record.write_text("{}", encoding="utf-8")
    service = WorkspaceService(roots)
    plan = service.preview(WorkspaceCleanupRequest(categories=["experiments"], older_than_days=0))
    assert plan.deletable_file_count == 0
    service.execute(plan.cleanup_id)
    assert record.exists()
