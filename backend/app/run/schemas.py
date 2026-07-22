from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any, Literal, Optional
from uuid import uuid4

from pydantic import BaseModel, Field

from app.automl.config_schema import ExperimentRunResult
from app.planner.schemas import CompileFeedback, ExperimentPlan, ValidationResult
from app.setup.schemas import ConfirmedPlan as SetupConfirmedPlan


class RunStatus(str, Enum):
    QUEUED = "QUEUED"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class ConfirmedPlan(BaseModel):
    plan: ExperimentPlan
    confirmed_at: datetime = Field(default_factory=datetime.utcnow)


class ExperimentMetadata(BaseModel):
    dataset_id: str
    task_type: str
    target: str
    group: Optional[str] = None
    metric: str
    validation: str
    models: list[str] = Field(default_factory=list)
    search_budget: str


class RunTimelineEvent(BaseModel):
    code: Literal[
        "data_reviewed",
        "plan_generated",
        "plan_confirmed",
        "run_started",
        "training_completed",
        "result_generated",
        "run_failed",
    ]
    label: str
    occurred_at: datetime
    source: str


class RunReproducibilityEvidence(BaseModel):
    schema_version: Literal["1.0"] = "1.0"
    evidence_status: Literal["complete", "evidence_insufficient"] = "evidence_insufficient"
    dataset_sha256: Optional[str] = None
    confirmed_plan_sha256: Optional[str] = None
    compiled_yaml_sha256: Optional[str] = None
    random_seed: Optional[int] = None
    split_fingerprint: Optional[str] = None
    split_fingerprint_kind: Literal["definition", "indices"] = "definition"
    model_capability_snapshot: dict[str, Any] = Field(default_factory=dict)
    runtime_environment: dict[str, str] = Field(default_factory=dict)
    limitations: list[str] = Field(default_factory=list)


class RunRecord(BaseModel):
    run_id: str = Field(default_factory=lambda: f"run-{uuid4().hex[:12]}")
    experiment_id: str
    plan_id: Optional[str] = None
    plan_revision: Optional[int] = None
    control_mode: Optional[str] = None
    execution_mode: Optional[Literal["single_run", "agent_optimization"]] = None
    confirmed_at: Optional[datetime] = None
    confirmed_plan_snapshot: Optional[SetupConfirmedPlan] = None
    experiment_plan_snapshot: Optional[ExperimentPlan] = None
    experiment_metadata: Optional[ExperimentMetadata] = None
    status: RunStatus = RunStatus.QUEUED
    experiment_yaml_path: Optional[Path] = None
    validation: Optional[ValidationResult] = None
    compile_feedback: Optional[CompileFeedback] = None
    result: Optional[ExperimentRunResult] = None
    error: Optional[str] = None
    logs: list[str] = Field(default_factory=list)
    timeline_events: list[RunTimelineEvent] = Field(default_factory=list)
    reproduction_of_run_id: Optional[str] = None
    reproducibility: Optional[RunReproducibilityEvidence] = None
    created_time: Optional[datetime] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
