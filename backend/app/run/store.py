from datetime import datetime
from pathlib import Path
import re
from threading import RLock
from typing import Optional

from app.automl.config_schema import ExperimentRunResult
from app.planner.schemas import CompileFeedback, ValidationResult
from app.run.schemas import ExperimentMetadata, RunRecord, RunReproducibilityEvidence, RunStatus, RunTimelineEvent
from app.planner.schemas import ExperimentPlan
from app.setup.schemas import ConfirmedPlan as SetupConfirmedPlan


BACKEND_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_RUN_STORE_DIR = BACKEND_ROOT / "workspace" / "experiments"
_SAFE_RUN_ID = re.compile(r"^[A-Za-z0-9_-]+$")


class PersistentRunStore:
    def __init__(self, root_dir: Optional[Path] = None):
        self.root_dir = root_dir or DEFAULT_RUN_STORE_DIR
        self._records: dict[str, RunRecord] = {}
        self._lock = RLock()

    def create_run(
        self,
        experiment_id: str,
        plan_id: Optional[str] = None,
        plan_revision: Optional[int] = None,
        control_mode: Optional[str] = None,
        execution_mode: Optional[str] = None,
        confirmed_at: Optional[datetime] = None,
        confirmed_plan_snapshot: Optional[SetupConfirmedPlan] = None,
        experiment_plan_snapshot: Optional[ExperimentPlan] = None,
        experiment_metadata: Optional[ExperimentMetadata] = None,
        reproduction_of_run_id: Optional[str] = None,
    ) -> RunRecord:
        with self._lock:
            created_time = datetime.utcnow()
            record = RunRecord(
                experiment_id=experiment_id,
                plan_id=plan_id,
                plan_revision=plan_revision,
                control_mode=control_mode,
                execution_mode=execution_mode,
                confirmed_at=confirmed_at,
                confirmed_plan_snapshot=confirmed_plan_snapshot,
                experiment_plan_snapshot=experiment_plan_snapshot,
                experiment_metadata=experiment_metadata,
                created_time=created_time,
                created_at=created_time,
                updated_at=created_time,
                timeline_events=self._initial_timeline(
                    created_time, confirmed_at, confirmed_plan_snapshot
                ),
                reproduction_of_run_id=reproduction_of_run_id,
            )
            self._records[record.run_id] = record
            self.run_dir(record.run_id).mkdir(parents=True, exist_ok=True)
            self._save(record)
            return record

    def get_run(self, run_id: str) -> Optional[RunRecord]:
        with self._lock:
            record = self._records.get(run_id)
            if record is not None:
                return record
            if not _SAFE_RUN_ID.fullmatch(run_id):
                return None
            path = self.run_dir(run_id) / "run_record.json"
            if not path.exists():
                return None
            try:
                record = RunRecord.model_validate_json(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                return None
            self._records[run_id] = record
            return record

    def list_runs(self) -> list[RunRecord]:
        """Return every readable run, newest first, including records not cached yet."""
        with self._lock:
            if self.root_dir.exists():
                for directory in self.root_dir.iterdir():
                    if directory.is_dir() and _SAFE_RUN_ID.fullmatch(directory.name):
                        self.get_run(directory.name)
            return sorted(
                (record.model_copy(deep=True) for record in self._records.values()),
                key=lambda item: item.created_time or item.created_at,
                reverse=True,
            )

    def set_status(self, run_id: str, status: RunStatus, log: Optional[str] = None) -> RunRecord:
        with self._lock:
            record = self._require(run_id)
            record.status = status
            if log:
                record.logs.append(log)
            record.updated_at = datetime.utcnow()
            if status == RunStatus.RUNNING:
                self._append_event(record, "run_started", "实验启动", record.updated_at, "Run Service")
            self._save(record)
            return record

    def set_validation(self, run_id: str, validation: ValidationResult) -> RunRecord:
        with self._lock:
            record = self._require(run_id)
            record.validation = validation
            record.updated_at = datetime.utcnow()
            self._save(record)
            return record

    def set_experiment_yaml_path(self, run_id: str, path: Path) -> RunRecord:
        with self._lock:
            record = self._require(run_id)
            record.experiment_yaml_path = path
            record.updated_at = datetime.utcnow()
            self._save(record)
            return record

    def set_reproducibility(self, run_id: str, evidence: RunReproducibilityEvidence) -> RunRecord:
        with self._lock:
            record = self._require(run_id)
            record.reproducibility = evidence
            record.updated_at = datetime.utcnow()
            self._save(record)
            path = self.run_dir(run_id) / "reproducibility_manifest.json"
            temp = path.with_suffix(".tmp")
            temp.write_text(evidence.model_dump_json(indent=2), encoding="utf-8")
            temp.replace(path)
            return record

    def set_compile_feedback(self, run_id: str, feedback: CompileFeedback) -> RunRecord:
        with self._lock:
            record = self._require(run_id)
            record.compile_feedback = feedback
            record.updated_at = datetime.utcnow()
            self._save(record)
            return record

    def set_result(self, run_id: str, result: ExperimentRunResult) -> RunRecord:
        with self._lock:
            record = self._require(run_id)
            record.result = result
            record.status = RunStatus.COMPLETED if result.status == "completed" else RunStatus.FAILED
            record.logs.extend(result.logs)
            record.updated_at = datetime.utcnow()
            if result.status == "completed":
                self._append_event(record, "training_completed", "训练完成", record.updated_at, "AutoML Engine")
                self._append_event(record, "result_generated", "结果生成", record.updated_at, "Run Service")
            else:
                self._append_event(record, "run_failed", "实验失败", record.updated_at, "Run Service")
            self._save(record)
            return record

    def set_failed(self, run_id: str, error: str) -> RunRecord:
        with self._lock:
            record = self._require(run_id)
            record.status = RunStatus.FAILED
            record.error = error
            record.logs.append(error)
            record.updated_at = datetime.utcnow()
            self._append_event(record, "run_failed", "实验失败", record.updated_at, "Run Service")
            self._save(record)
            return record

    def run_dir(self, run_id: str) -> Path:
        return self.root_dir / run_id

    def _require(self, run_id: str) -> RunRecord:
        record = self.get_run(run_id)
        if record is None:
            raise KeyError(f"Run record does not exist: {run_id}")
        return record

    def _save(self, record: RunRecord) -> None:
        with self._lock:
            directory = self.run_dir(record.run_id)
            directory.mkdir(parents=True, exist_ok=True)
            path = directory / "run_record.json"
            temp_path = directory / "run_record.tmp"
            temp_path.write_text(record.model_dump_json(indent=2), encoding="utf-8")
            temp_path.replace(path)

    @staticmethod
    def _append_event(record: RunRecord, code: str, label: str, occurred_at: datetime, source: str) -> None:
        if any(event.code == code for event in record.timeline_events):
            return
        record.timeline_events.append(RunTimelineEvent(
            code=code, label=label, occurred_at=occurred_at, source=source
        ))

    @classmethod
    def _initial_timeline(cls, created_time, confirmed_at, confirmed_plan_snapshot):
        events: list[RunTimelineEvent] = []
        if confirmed_plan_snapshot is not None:
            if confirmed_plan_snapshot.review_completed_at is not None:
                events.append(RunTimelineEvent(
                    code="data_reviewed", label="数据分析完成",
                    occurred_at=confirmed_plan_snapshot.review_completed_at,
                    source="Setup V2 Rule Review",
                ))
            checked_at = confirmed_plan_snapshot.plan_generated_at or confirmed_plan_snapshot.capability_check.checked_at
            events.append(RunTimelineEvent(
                code="plan_generated",
                label="方案生成",
                occurred_at=checked_at,
                source="Plan Preview V2",
            ))
        if confirmed_at is not None:
            events.append(RunTimelineEvent(
                code="plan_confirmed",
                label="方案确认",
                occurred_at=confirmed_at,
                source="Confirmed Plan",
            ))
        return events


# Backward-compatible import name retained for P0.5 callers and tests.
InMemoryRunStore = PersistentRunStore


default_run_store = PersistentRunStore()
