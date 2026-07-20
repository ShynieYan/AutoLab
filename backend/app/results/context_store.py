from dataclasses import dataclass
from typing import Optional
from app.planner.schemas import ExperimentPlan
from app.schemas.p0 import DatasetSummary

@dataclass(frozen=True)
class ResultsContext:
    plan: ExperimentPlan
    dataset_summary: Optional[DatasetSummary] = None

class InMemoryResultsContextStore:
    def __init__(self) -> None:
        self._contexts: dict[str, ResultsContext] = {}
    def set(self, run_id: str, plan: ExperimentPlan, dataset_summary: Optional[DatasetSummary] = None) -> None:
        self._contexts[run_id] = ResultsContext(plan=plan, dataset_summary=dataset_summary)
    def get(self, run_id: str) -> Optional[ResultsContext]:
        return self._contexts.get(run_id)

default_results_context_store = InMemoryResultsContextStore()
