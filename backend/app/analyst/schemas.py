from typing import Optional

from pydantic import BaseModel, ConfigDict, Field

from app.automl.config_schema import ExperimentRunResult
from app.planner.schemas import CompileFeedback, ExperimentPlan
from app.schemas.p1 import DatasetSummaryV1, MetricDirection
from app.setup.schemas import ConfirmedPlan


class AnalystPolicy(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    small_dataset_rows: int = Field(default=200, ge=1)
    unstable_cv_std: float = Field(default=0.05, ge=0.0)
    severe_imbalance_minority_ratio: float = Field(default=0.10, ge=0.0, le=0.5)
    high_missing_rate: float = Field(default=0.20, ge=0.0, le=1.0)


class AnalystInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    run_id: str
    round_id: int = Field(default=1, ge=1)
    result: ExperimentRunResult
    dataset_summary: DatasetSummaryV1
    experiment_plan: ExperimentPlan
    compile_feedback: Optional[CompileFeedback] = None
    metric_direction: Optional[MetricDirection] = None
    confirmed_plan: Optional[ConfirmedPlan] = None
