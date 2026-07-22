from datetime import datetime, timezone
from pathlib import Path
from typing import Optional
from uuid import uuid4
from hashlib import sha256

from app.delivery.lineage import LineageService
from app.delivery.schemas import (
    EntityReference, EvidenceReference, ExperimentIntelligenceReport,
    IntelligenceStatement,
)
from app.evaluation.store import PersistentEvaluationArtifactStore
from app.history.service import ExperimentHistoryService
from app.run.store import PersistentRunStore


RULE_SET_VERSION = "p1.7-rules-1.0"


class ExperimentIntelligenceService:
    def __init__(self, run_store: PersistentRunStore, artifact_store: PersistentEvaluationArtifactStore, lineage: Optional[LineageService] = None):
        self.run_store, self.artifact_store = run_store, artifact_store
        self.history = ExperimentHistoryService(run_store, artifact_store)
        self.lineage = lineage or LineageService(run_store)

    def generate(self, run_id: str, baseline_run_id: Optional[str] = None) -> ExperimentIntelligenceReport:
        record = self.run_store.get_run(run_id)
        if record is None:
            raise KeyError(run_id)
        if record.result is None:
            raise ValueError("Experiment result is unavailable.")
        statements = []
        run_ref = EntityReference(entity_type="run", entity_id=run_id)
        best = self.history._best(record)
        if best:
            statements.append(self._statement("BEST_MODEL", "observation", f"最佳候选模型为 {record.result.best_model}，{best.metric}={best.score:.4f}。", run_ref, "result.best_model"))
            std = self.history._cv_std(record)
            if std is not None:
                severity = "warning" if std > .1 else "info"
                statements.append(self._statement("CV_STABILITY", "inference", f"交叉验证标准差为 {std:.4f}，" + ("结果波动较大。" if std > .1 else "当前规则未识别到高波动。"), run_ref, "result.best_fold_scores", severity))
        limitations = []
        comparability = None
        if baseline_run_id:
            baseline = self.run_store.get_run(baseline_run_id)
            if baseline is None:
                raise KeyError(baseline_run_id)
            comparability = self.history._comparability(baseline, record)
            if comparability.status == "comparable":
                before, after = self.history._best(baseline), best
                direction = self.history._metric_direction(after.metric) or "maximize"
                delta = after.score - before.score
                improved = delta > 0 if direction == "maximize" else delta < 0
                statements.append(self._statement("BASELINE_DELTA", "inference", f"在严格可比条件下，主指标相对基线{'改善' if improved else '未改善'} {abs(delta):.4f}。", run_ref, "comparison.score_delta", "info" if improved else "warning"))
            else:
                limitations.extend(comparability.reasons)
                statements.append(self._statement("NOT_COMPARABLE", "observation", "当前实验与基线不可直接比较，不输出提升或下降结论。", run_ref, "comparability.status", "warning"))
        artifact = self.artifact_store.get_model_artifact(run_id, record.result.best_model) if record.result.best_model else None
        if artifact:
            for warning in artifact.warnings:
                statements.append(self._statement(warning.code, "observation", warning.message, EntityReference(entity_type="evaluation", entity_id=f"{run_id}:{artifact.model_id}"), "warnings", "warning"))
        else:
            limitations.append("最佳模型缺少 Evaluation Artifact。")
        statements.append(self._statement("REVIEW_BEFORE_DELIVERY", "recommendation", "在模型交付前复核验证风险和目标设备待验证项。", run_ref, "result", "info"))
        report_key = f"{run_id}:{baseline_run_id or ''}:{RULE_SET_VERSION}"
        existing = self.get(run_id)
        report = ExperimentIntelligenceReport(
            report_id="intelligence_" + sha256(report_key.encode()).hexdigest()[:24],
            created_at=existing.created_at if existing and existing.baseline_run_id == baseline_run_id and existing.rule_set_version == RULE_SET_VERSION else datetime.now(timezone.utc),
            rule_set_version=RULE_SET_VERSION, source_run_id=run_id,
            baseline_run_id=baseline_run_id, comparability=comparability,
            statements=statements, limitations=limitations,
        )
        self._save(report)
        self.lineage._edge(run_ref, EntityReference(entity_type="intelligence", entity_id=report.report_id), "analyzed_by", f"Rule set {RULE_SET_VERSION}")
        return report

    def get(self, run_id: str) -> Optional[ExperimentIntelligenceReport]:
        path = self.run_store.run_dir(run_id) / "intelligence_report.json"
        if not path.is_file():
            return None
        try:
            return ExperimentIntelligenceReport.model_validate_json(path.read_text("utf-8"))
        except (OSError, ValueError):
            return None

    def _save(self, report):
        path = self.run_store.run_dir(report.source_run_id) / "intelligence_report.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        temp = path.with_suffix(".tmp")
        temp.write_text(report.model_dump_json(indent=2), "utf-8")
        temp.replace(path)

    @staticmethod
    def _statement(code, kind, message, source, field, severity="info"):
        key = f"{source.entity_id}:{kind}:{code}:{field}:{message}"
        return IntelligenceStatement(
            statement_id="statement_" + sha256(key.encode()).hexdigest()[:24], kind=kind, code=code,
            message=message, severity=severity,
            evidence=[EvidenceReference(source=source, field=field)],
        )
