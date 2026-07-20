from datetime import datetime, timezone
from hashlib import sha256
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
from platform import python_version
from statistics import pstdev
from typing import Optional

from app.evaluation.store import PersistentEvaluationArtifactStore
from app.history.schemas import (
    ComparisonValue,
    ExperimentComparisonResponse,
    ExperimentHistoryDetail,
    ExperimentHistoryItem,
    ExperimentHistoryResponse,
    ExperimentResultComparison,
    HistoryRuleInsight,
    TimelineItem,
    ReproducibilityManifest,
    HistoricalDraftResponse,
)
from app.automl.model_registry import UnsupportedModelError, get_model_spec
from app.setup.confirmation import confirmed_plan_store
from app.setup.dataset_context import load_dataset_summary
from app.setup.plan_preview import build_plan_preview_v2, resolve_preview_constraints
from app.setup.rule_review import build_ai_review
from app.setup.schemas import PlanPreviewV2Request
from app.run.schemas import RunRecord
from app.run.store import PersistentRunStore


_TIMELINE_STEPS = [
    ("data_reviewed", "数据分析完成"),
    ("plan_generated", "实验方案生成"),
    ("plan_confirmed", "实验方案确认"),
    ("run_started", "实验启动"),
    ("training_completed", "训练完成"),
    ("result_generated", "结果生成"),
]


class ExperimentHistoryService:
    def __init__(self, run_store: PersistentRunStore, artifact_store: PersistentEvaluationArtifactStore):
        self.run_store = run_store
        self.artifact_store = artifact_store

    def list_history(self, *, query: Optional[str] = None, status: Optional[str] = None,
                     task_type: Optional[str] = None, sort: str = "created_desc",
                     page: int = 1, page_size: int = 20) -> ExperimentHistoryResponse:
        items = [self._item(record) for record in self.run_store.list_runs()]
        if query:
            needle = query.casefold()
            items = [item for item in items if needle in " ".join(filter(None, [item.experiment_name, item.dataset_name, item.dataset_id, item.run_id])).casefold()]
        if status:
            items = [item for item in items if item.status == status]
        if task_type:
            items = [item for item in items if item.task_type == task_type]
        reverse = sort != "created_asc"
        items.sort(key=lambda item: item.created_time, reverse=reverse)
        total = len(items)
        start = (page - 1) * page_size
        return ExperimentHistoryResponse(items=items[start:start + page_size], total=total, page=page, page_size=page_size)

    def build_manifest(self, run_id: str) -> Optional[ReproducibilityManifest]:
        record = self.run_store.get_run(run_id)
        if record is None:
            return None
        plan = record.experiment_plan_snapshot
        confirmed = record.confirmed_plan_snapshot
        source_path = Path(plan.source_path) if plan and plan.source_path else None
        digest = self._file_sha256(source_path) if source_path and source_path.is_file() else None
        status = self.artifact_store.get_status(run_id)
        best = self._best(record)
        limitations = []
        if digest is None:
            limitations.append("原始数据文件不可访问，未生成内容哈希；复现时需重新选择同一数据文件。")
        if confirmed is None:
            limitations.append("该历史实验未保存已确认方案，字段来源与锁定信息不完整。")
        return ReproducibilityManifest(
            generated_at=datetime.now(timezone.utc), run_id=record.run_id,
            experiment_id=record.experiment_id, status=record.status.value.lower(),
            dataset_id=getattr(plan, "dataset_id", None) or getattr(record.experiment_metadata, "dataset_id", None),
            dataset_name=getattr(plan, "filename", None), dataset_sha256=digest,
            plan_id=record.plan_id, plan_revision=record.plan_revision,
            control_mode=record.control_mode, confirmed_at=record.confirmed_at,
            experiment_plan=plan.model_dump(mode="json") if plan else None,
            field_decisions={key: value.model_dump(mode="json") for key, value in confirmed.field_decisions.items()} if confirmed else {},
            compile_feedback=record.compile_feedback.model_dump(mode="json") if record.compile_feedback else None,
            result_summary={"best_model": record.result.best_model if record.result else None, "best_score": best.score if best else None, "metric": best.metric if best else None},
            evaluation_artifact_models=list(status.available_models),
            runtime_environment=self._runtime_environment(), limitations=limitations,
        )

    def create_draft_from_history(self, run_id: str) -> Optional[HistoricalDraftResponse]:
        record = self.run_store.get_run(run_id)
        if record is None:
            return None
        confirmed = record.confirmed_plan_snapshot
        if confirmed is None:
            raise ValueError("该历史实验没有可复用的已确认方案。")
        summary = load_dataset_summary(confirmed.dataset_id)
        review = build_ai_review(summary)
        request = PlanPreviewV2Request(
            dataset_id=confirmed.dataset_id,
            review=review,
            control=confirmed.experiment_control.model_copy(deep=True),
            field_decisions={key: value.model_copy(deep=True) for key, value in confirmed.field_decisions.items()},
            experiment_name=f"{confirmed.experiment_plan.experiment_name}_复现草案",
        )
        preview = build_plan_preview_v2(summary, request)
        registered = confirmed_plan_store.register_preview(preview, request, resolve_preview_constraints(summary, request))
        return HistoricalDraftResponse(source_run_id=run_id, source_plan_id=confirmed.plan_id, dataset=summary, review=review, preview=registered)

    def get_detail(self, run_id: str) -> Optional[ExperimentHistoryDetail]:
        record = self.run_store.get_run(run_id)
        if record is None:
            return None
        events = {event.code: event for event in record.timeline_events}
        timeline = []
        for code, label in _TIMELINE_STEPS:
            event = events.get(code)
            timeline.append(TimelineItem(
                code=code,
                label=label,
                status="recorded" if event else "unavailable",
                occurred_at=event.occurred_at if event else None,
                source=event.source if event else None,
            ))
        failure = events.get("run_failed")
        if failure:
            timeline.append(TimelineItem(
                code=failure.code, label=failure.label, status="recorded",
                occurred_at=failure.occurred_at, source=failure.source,
            ))
        return ExperimentHistoryDetail(experiment=self._item(record), timeline=timeline)

    def compare(self, run_a: str, run_b: str) -> Optional[ExperimentComparisonResponse]:
        a, b = self.run_store.get_run(run_a), self.run_store.get_run(run_b)
        if a is None or b is None:
            return None
        if a.status.value != "COMPLETED" or b.status.value != "COMPLETED":
            raise ValueError("Only completed experiments can be compared.")
        design = self._design_comparison(a, b)
        result = self._result_comparison(a, b)
        return ExperimentComparisonResponse(
            experiment_a=self._item(a), experiment_b=self._item(b),
            design_comparison=design, result_comparison=result,
            insights=self._insights(design, result),
        )

    def _item(self, record: RunRecord) -> ExperimentHistoryItem:
        metadata = record.experiment_metadata
        plan = record.experiment_plan_snapshot
        ranking = record.result.ranking if record.result else []
        best = next((item for item in ranking if item.model_id == record.result.best_model), ranking[0] if ranking else None)
        status = self.artifact_store.get_status(record.run_id)
        model_name = record.result.best_model if record.result else None
        display_name = model_name
        if model_name:
            try:
                display_name = get_model_spec(model_name).display_name_cn
            except (KeyError, UnsupportedModelError):
                pass
        return ExperimentHistoryItem(
            run_id=record.run_id,
            experiment_name=record.experiment_id,
            dataset_id=metadata.dataset_id if metadata else (plan.dataset_id if plan else None),
            dataset_name=plan.filename if plan else None,
            created_time=record.created_time or record.created_at,
            status=record.status.value.lower(),
            task_type=metadata.task_type if metadata else (plan.task.task_type if plan else None),
            best_model=record.result.best_model if record.result else None,
            best_model_display_name=display_name,
            best_score=best.score if best else None,
            metric=best.metric if best else (metadata.metric if metadata else None),
            control_mode=record.control_mode,
            plan_id=record.plan_id,
            plan_revision=record.plan_revision,
            artifact_available=bool(status.available_models),
        )

    @staticmethod
    def _file_sha256(path: Path) -> str:
        digest = sha256()
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(chunk)
        return digest.hexdigest()

    @staticmethod
    def _runtime_environment() -> dict[str, str]:
        values = {"python": python_version()}
        for package in ("numpy", "pandas", "scikit-learn", "xgboost"):
            try:
                values[package] = version(package)
            except PackageNotFoundError:
                values[package] = "未安装"
        return values

    def _design_comparison(self, a: RunRecord, b: RunRecord) -> list[ComparisonValue]:
        ma, mb = a.experiment_metadata, b.experiment_metadata
        values = [
            ("metric", "评价指标", ma.metric if ma else None, mb.metric if mb else None),
            ("validation", "验证策略", ma.validation if ma else None, mb.validation if mb else None),
            ("models", "模型范围", ma.models if ma else [], mb.models if mb else []),
            ("search_budget", "搜索预算", ma.search_budget if ma else None, mb.search_budget if mb else None),
            ("control_mode", "实验控制模式", a.control_mode, b.control_mode),
        ]
        return [ComparisonValue(
            field=field, label=label, experiment_a=va, experiment_b=vb,
            changed=va != vb, source="Confirmed Plan" if a.confirmed_plan_snapshot or b.confirmed_plan_snapshot else "Run Record",
        ) for field, label, va, vb in values]

    def _result_comparison(self, a: RunRecord, b: RunRecord) -> ExperimentResultComparison:
        best_a = self._best(a)
        best_b = self._best(b)
        metric_a = best_a.metric if best_a else None
        metric_b = best_b.metric if best_b else None
        same_dataset = bool(a.experiment_metadata and b.experiment_metadata and a.experiment_metadata.dataset_id == b.experiment_metadata.dataset_id)
        comparable = bool(best_a and best_b and metric_a == metric_b and same_dataset)
        artifact_a = self.artifact_store.get_model_artifact(a.run_id, a.result.best_model) if a.result and a.result.best_model else None
        artifact_b = self.artifact_store.get_model_artifact(b.run_id, b.result.best_model) if b.result and b.result.best_model else None
        return ExperimentResultComparison(
            best_model_a=a.result.best_model if a.result else None,
            best_model_b=b.result.best_model if b.result else None,
            best_score_a=best_a.score if best_a else None,
            best_score_b=best_b.score if best_b else None,
            metric_a=metric_a, metric_b=metric_b,
            score_delta=(best_b.score - best_a.score) if comparable else None,
            directly_comparable=comparable,
            cv_std_a=self._cv_std(a), cv_std_b=self._cv_std(b),
            evaluation_metrics_a=dict(artifact_a.scalar_metrics) if artifact_a else {},
            evaluation_metrics_b=dict(artifact_b.scalar_metrics) if artifact_b else {},
            ranking_a=[item.model_dump(mode="json") for item in (a.result.ranking if a.result else [])],
            ranking_b=[item.model_dump(mode="json") for item in (b.result.ranking if b.result else [])],
            warning_codes_a=[item.code for item in artifact_a.warnings] if artifact_a else [],
            warning_codes_b=[item.code for item in artifact_b.warnings] if artifact_b else [],
        )

    @staticmethod
    def _best(record):
        if not record.result or not record.result.ranking:
            return None
        return next((item for item in record.result.ranking if item.model_id == record.result.best_model), record.result.ranking[0])

    @staticmethod
    def _cv_std(record) -> Optional[float]:
        if not record.result or not record.result.best_model:
            return None
        details = record.result.metrics.get(record.result.best_model, {})
        scores = details.get("best_fold_scores")
        if not isinstance(scores, list) or len(scores) < 2:
            return None
        numeric = [float(value) for value in scores if isinstance(value, (int, float))]
        return pstdev(numeric) if len(numeric) >= 2 else None

    @staticmethod
    def _insights(design, result) -> list[HistoryRuleInsight]:
        insights: list[HistoryRuleInsight] = []
        changed = [item.label for item in design if item.changed]
        if changed:
            insights.append(HistoryRuleInsight(
                code="DESIGN_CHANGED",
                message=f"两个实验在{'、'.join(changed)}方面存在差异；这些差异可作为后续复现实验的核对依据。",
            ))
        if result.directly_comparable and result.score_delta is not None:
            direction = "提高" if result.score_delta > 0 else "下降" if result.score_delta < 0 else "持平"
            insights.append(HistoryRuleInsight(
                code="SCORE_DELTA",
                message=f"在相同评价指标下，实验B相对实验A的最佳分数{direction} {abs(result.score_delta):.4f}。该结果仅表示相关差异，不直接证明配置变化是原因。",
            ))
        else:
            insights.append(HistoryRuleInsight(
                code="METRIC_NOT_COMPARABLE",
                message="两个实验的评价指标不同或结果不完整，最佳分数不适合直接比较。",
            ))
        if result.cv_std_a is not None and result.cv_std_b is not None:
            text = "更稳定" if result.cv_std_b < result.cv_std_a else "波动更大" if result.cv_std_b > result.cv_std_a else "稳定性相近"
            insights.append(HistoryRuleInsight(code="CV_STABILITY", message=f"按交叉验证标准差观察，实验B{text}。"))
        added = sorted(set(result.warning_codes_b) - set(result.warning_codes_a))
        resolved = sorted(set(result.warning_codes_a) - set(result.warning_codes_b))
        if added or resolved:
            insights.append(HistoryRuleInsight(
                code="RISK_CHANGE",
                message=f"评估风险变化：新增 {('、'.join(added) or '无')}；消除 {('、'.join(resolved) or '无')}。",
            ))
        return insights
