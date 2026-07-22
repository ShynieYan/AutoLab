import json
import re
from datetime import datetime, timezone
from pathlib import Path
from threading import RLock
from typing import Optional

from pydantic import BaseModel, ConfigDict

from app.planner.constraints import ResolvedExperimentConstraints
from app.schemas.p1 import ExperimentControl
from app.setup.schemas import (
    CapabilityCheck,
    ConfirmedPlan,
    DecisionField,
    FieldDecision,
    PlanPreviewV2,
    PlanStatus,
)


BACKEND_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_PLAN_STORE_DIR = BACKEND_ROOT / "workspace" / "plans"
_SAFE_PLAN_ID = re.compile(r"^[A-Za-z0-9_-]+$")


class PersistedPlanRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")

    plan_id: str
    revision: int
    status: PlanStatus
    preview: PlanPreviewV2
    experiment_control: ExperimentControl
    field_decisions: dict[DecisionField, FieldDecision]
    constraints: ResolvedExperimentConstraints
    confirmed_at: Optional[datetime] = None
    confirmed_by: Optional[str] = None
    review_completed_at: Optional[datetime] = None
    plan_generated_at: Optional[datetime] = None
    updated_at: datetime

    def to_confirmed_plan(self) -> Optional[ConfirmedPlan]:
        if self.confirmed_at is None or self.confirmed_by is None:
            return None
        capability = self.preview.capability_check
        if capability is None:
            return None
        return ConfirmedPlan(
            plan_id=self.plan_id,
            revision=self.revision,
            dataset_id=self.preview.dataset_id,
            experiment_control=self.experiment_control,
            field_decisions=self.field_decisions,
            experiment_plan=self.preview.plan,
            confirmed_at=self.confirmed_at,
            review_completed_at=self.review_completed_at,
            plan_generated_at=self.plan_generated_at,
            confirmed_by=self.confirmed_by,
            status=self.status,
            capability_check=capability,
            reproduction_of_run_id=self.preview.reproduction_of_run_id,
        )


class PersistentConfirmedPlanStore:
    """Atomic JSON persistence for plan metadata; dataset rows are never stored."""

    def __init__(self, root_dir: Optional[Path] = None) -> None:
        self.root_dir = root_dir or DEFAULT_PLAN_STORE_DIR
        self._lock = RLock()

    def save(self, record: PersistedPlanRecord) -> PersistedPlanRecord:
        with self._lock:
            path = self._record_path(record.plan_id, record.revision)
            path.parent.mkdir(parents=True, exist_ok=True)
            temp_path = path.with_suffix(".tmp")
            payload = record.model_dump(mode="json")
            temp_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
            temp_path.replace(path)
        return PersistedPlanRecord.model_validate(payload)

    def get(self, plan_id: str, revision: int) -> Optional[PersistedPlanRecord]:
        with self._lock:
            path = self._record_path(plan_id, revision)
            if not path.exists():
                return None
            return self._read(path)

    def get_latest(self, plan_id: str) -> Optional[PersistedPlanRecord]:
        with self._lock:
            directory = self._plan_dir(plan_id)
            if not directory.exists():
                return None
            candidates: list[tuple[int, Path]] = []
            for path in directory.glob("revision-*.json"):
                try:
                    revision = int(path.stem.removeprefix("revision-"))
                except ValueError:
                    continue
                candidates.append((revision, path))
            if not candidates:
                return None
            return self._read(max(candidates, key=lambda item: item[0])[1])

    def update_status(
        self,
        plan_id: str,
        revision: int,
        status: PlanStatus,
        expected_status: Optional[PlanStatus] = None,
    ) -> PersistedPlanRecord:
        with self._lock:
            record = self.get(plan_id, revision)
            if record is None:
                raise KeyError(f"Plan revision does not exist: {plan_id}@{revision}")
            if expected_status is not None and record.status != expected_status:
                raise RuntimeError(f"Plan status conflict: expected {expected_status}, found {record.status}")
            preview = record.preview.model_copy(update={"status": status})
            updated = record.model_copy(update={
                "status": status,
                "preview": preview,
                "updated_at": datetime.now(timezone.utc),
            })
            return self.save(updated)

    def clear(self) -> None:
        """Testing helper. Production code never clears persisted plans automatically."""
        with self._lock:
            if not self.root_dir.exists():
                return
            for path in self.root_dir.glob("*/revision-*.json"):
                path.unlink(missing_ok=True)
            for directory in self.root_dir.iterdir():
                if directory.is_dir() and not any(directory.iterdir()):
                    directory.rmdir()

    def _read(self, path: Path) -> PersistedPlanRecord:
        return PersistedPlanRecord.model_validate_json(path.read_text(encoding="utf-8"))

    def _plan_dir(self, plan_id: str) -> Path:
        if not _SAFE_PLAN_ID.fullmatch(plan_id):
            raise ValueError("Invalid plan_id.")
        return self.root_dir / plan_id

    def _record_path(self, plan_id: str, revision: int) -> Path:
        if revision < 1:
            raise ValueError("revision must be positive.")
        return self._plan_dir(plan_id) / f"revision-{revision}.json"
