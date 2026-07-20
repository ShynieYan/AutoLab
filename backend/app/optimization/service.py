from app.evaluation.store import PersistentEvaluationArtifactStore
from app.optimization.rules import (
    evaluation_metric_rules, model_gap_rule, resource_rule,
    stability_rule, validation_history_rule,
)
from app.optimization.schemas import OptimizationInsight
from app.run.store import PersistentRunStore
from typing import Optional


class OptimizationAdvisorService:
    def __init__(self, run_store: PersistentRunStore, artifact_store: PersistentEvaluationArtifactStore):
        self.run_store = run_store
        self.artifact_store = artifact_store

    def get_insights(self, run_id: str) -> Optional[list[OptimizationInsight]]:
        record = self.run_store.get_run(run_id)
        if record is None:
            return None
        artifact = None
        if record.result and record.result.best_model:
            try:
                artifact = self.artifact_store.get_model_artifact(run_id, record.result.best_model)
            except Exception:
                artifact = None
        insights = [
            *evaluation_metric_rules(artifact),
            *validation_history_rule(record, self.run_store.list_runs()),
            *model_gap_rule(record),
            *stability_rule(record),
            *resource_rule(record),
        ]
        return sorted(insights, key=lambda item: ({"important": 0, "warning": 1, "info": 2}[item.severity], item.id))
