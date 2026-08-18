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
    ExperimentDesignSnapshot,
    ExperimentResultComparison,
    HistoryRuleInsight,
    TimelineItem,
    ReproducibilityManifest,
    HistoricalDraftResponse,
    ReproductionCheck,
    ReproductionComparisonResponse,
    ReproductionPreflightResponse,
)
from app.agent.store import AgentRoundStore, AgentSessionStore, default_round_store, default_session_store
from app.automl.model_registry import UnsupportedModelError, get_model_spec
from app.setup.confirmation import ConfirmedPlanStore, PlanConfirmationError, confirmed_plan_store
from app.setup.dataset_context import load_dataset_summary
from app.setup.plan_preview import build_plan_preview_v2, resolve_preview_constraints
from app.setup.rule_review import build_ai_review
from app.setup.schemas import PlanPreviewV2Request
from app.run.schemas import RunRecord
from app.run.store import PersistentRunStore
from app.delivery.reproducibility import file_sha256, runtime_environment
from app.delivery.schemas import ComparabilityAssessment


_TIMELINE_STEPS = [
    ("data_reviewed", "数据分析完成"),
    ("plan_generated", "实验方案生成"),
    ("plan_confirmed", "实验方案确认"),
    ("run_started", "实验启动"),
    ("training_completed", "训练完成"),
    ("result_generated", "结果生成"),
]


class ExperimentHistoryService:
    def __init__(
        self,
        run_store: PersistentRunStore,
        artifact_store: PersistentEvaluationArtifactStore,
        session_store: AgentSessionStore = default_session_store,
        round_store: AgentRoundStore = default_round_store,
        plan_store: ConfirmedPlanStore = confirmed_plan_store,
    ):
        self.run_store = run_store
        self.artifact_store = artifact_store
        self.session_store = session_store
        self.round_store = round_store
        self.plan_store = plan_store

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
        confirmed = self._resolve_confirmed_plan(record)
        source_path = Path(plan.source_path) if plan and plan.source_path else None
        evidence = record.reproducibility
        digest = evidence.dataset_sha256 if evidence else (self._file_sha256(source_path) if source_path and source_path.is_file() else None)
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
            evidence_status=evidence.evidence_status if evidence else "evidence_insufficient",
            confirmed_plan_sha256=evidence.confirmed_plan_sha256 if evidence else None,
            compiled_yaml_sha256=evidence.compiled_yaml_sha256 if evidence else None,
            random_seed=evidence.random_seed if evidence else None,
            split_fingerprint=evidence.split_fingerprint if evidence else None,
            split_fingerprint_kind=evidence.split_fingerprint_kind if evidence else None,
            model_capability_snapshot=evidence.model_capability_snapshot if evidence else {},
            reproduction_of_run_id=record.reproduction_of_run_id,
        )

    def build_design_snapshot(self, run_id: str) -> Optional[ExperimentDesignSnapshot]:
        record = self.run_store.get_run(run_id)
        if record is None:
            return None

        confirmed = self._resolve_confirmed_plan(record)
        plan = record.experiment_plan_snapshot or (confirmed.experiment_plan if confirmed else None)
        limitations: list[str] = []
        if confirmed is None:
            limitations.append("该历史实验未保存已确认方案，只能展示现有实验计划，字段来源与锁定信息不完整。")
        if plan is None:
            limitations.append("该历史实验未保存实验计划，无法恢复实验设计与详细方案。")

        session = None
        agent_match = "none"
        if record.plan_id:
            sessions = self.session_store.list_plan(record.plan_id)
            session = next((item for item in sessions if self._session_contains_run(item, run_id)), None)
            if session is not None:
                agent_match = "exact_run"
            elif sessions:
                session = sessions[0]
                agent_match = "plan_fallback"
                limitations.append("未找到精确包含该 Run 的 Agent 会话，当前展示同一确认方案的最近会话作为参考。")
        if record.execution_mode == "agent_optimization" and session is None:
            limitations.append("该自动优化实验未保存可关联的 Agent 会话，优化目标、预算和授权范围无法完整恢复。")

        return ExperimentDesignSnapshot(
            run_id=record.run_id,
            available=confirmed is not None and plan is not None,
            status=record.status.value.lower(),
            plan_id=record.plan_id,
            plan_revision=record.plan_revision,
            execution_mode=record.execution_mode,
            confirmed_plan=confirmed,
            experiment_plan=plan,
            agent_session=session,
            agent_match=agent_match,
            limitations=limitations,
        )

    def _resolve_confirmed_plan(self, record: RunRecord):
        if record.confirmed_plan_snapshot is not None:
            return record.confirmed_plan_snapshot
        if not record.plan_id or not record.plan_revision:
            return None
        try:
            return self.plan_store.get(record.plan_id, record.plan_revision).to_confirmed_plan()
        except (PlanConfirmationError, ValueError):
            return None

    def _session_contains_run(self, session, run_id: str) -> bool:
        if session.baseline_ref and session.baseline_ref.run_id == run_id:
            return True
        if session.current_best_ref and session.current_best_ref.run_id == run_id:
            return True
        return any(item.run_id == run_id for item in self.round_store.list_session(session.session_id))

    def reproduction_preflight(self, run_id: str) -> Optional[ReproductionPreflightResponse]:
        record = self.run_store.get_run(run_id)
        if record is None:
            return None
        evidence = record.reproducibility
        if evidence is None:
            return ReproductionPreflightResponse(source_run_id=run_id, overall_status="evidence_insufficient", limitations=["P1.6 历史实验没有持久化 P1.7 复现证据。"])
        plan = record.experiment_plan_snapshot
        path = Path(plan.source_path) if plan and plan.source_path else None
        current_hash = file_sha256(path)
        current_environment = runtime_environment()
        checks = [ReproductionCheck(
            field="dataset_sha256",
            status="match" if current_hash and current_hash == evidence.dataset_sha256 else "changed" if current_hash else "evidence_insufficient",
            expected=evidence.dataset_sha256, actual=current_hash,
            message="数据内容一致。" if current_hash and current_hash == evidence.dataset_sha256 else "数据内容已变化或文件不可访问。",
        )]
        for package, expected in evidence.runtime_environment.items():
            actual = current_environment.get(package)
            checks.append(ReproductionCheck(field=f"environment.{package}", status="match" if actual == expected else "changed", expected=expected, actual=actual, message="环境一致。" if actual == expected else "运行环境发生变化，需要重新确认。"))
        changed = any(item.status == "changed" for item in checks)
        insufficient = any(item.status == "evidence_insufficient" for item in checks)
        return ReproductionPreflightResponse(
            source_run_id=run_id,
            overall_status="confirmation_required" if changed else "evidence_insufficient" if insufficient else "ready",
            checks=checks, limitations=evidence.limitations,
        )

    def reproduction_comparison(self, source_run_id: str, candidate_run_id: str) -> Optional[ReproductionComparisonResponse]:
        source, candidate = self.run_store.get_run(source_run_id), self.run_store.get_run(candidate_run_id)
        if source is None or candidate is None:
            return None
        if candidate.reproduction_of_run_id != source_run_id:
            raise ValueError("候选实验不是指定源实验的受控复现实验。")
        a, b = source.reproducibility, candidate.reproducibility
        fields = ("dataset_sha256", "confirmed_plan_sha256", "compiled_yaml_sha256", "random_seed", "split_fingerprint")
        checks = []
        for field in fields:
            va, vb = getattr(a, field, None) if a else None, getattr(b, field, None) if b else None
            status = "evidence_insufficient" if va is None or vb is None else "match" if va == vb else "changed"
            checks.append(ReproductionCheck(field=field, status=status, expected=va, actual=vb, message="一致" if status == "match" else "证据缺失" if status == "evidence_insufficient" else "存在差异"))
        return ReproductionComparisonResponse(
            source_run_id=source_run_id, candidate_run_id=candidate_run_id,
            configuration_match=all(item.status == "match" for item in checks), checks=checks,
            result_comparison=self._result_comparison(source, candidate),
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
            reproduction_of_run_id=run_id,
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
        comparability = self._comparability(a, b)
        result = self._result_comparison(a, b, comparability)
        return ExperimentComparisonResponse(
            experiment_a=self._item(a), experiment_b=self._item(b),
            design_comparison=design, result_comparison=result,
            insights=self._insights(design, result),
            comparability=comparability,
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

    def _result_comparison(self, a: RunRecord, b: RunRecord, assessment: Optional[ComparabilityAssessment] = None) -> ExperimentResultComparison:
        best_a = self._best(a)
        best_b = self._best(b)
        metric_a = best_a.metric if best_a else None
        metric_b = best_b.metric if best_b else None
        assessment = assessment or self._comparability(a, b)
        comparable = bool(best_a and best_b and assessment.status == "comparable")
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

    def _comparability(self, a: RunRecord, b: RunRecord) -> ComparabilityAssessment:
        ma, mb = a.experiment_metadata, b.experiment_metadata
        pa, pb = a.experiment_plan_snapshot, b.experiment_plan_snapshot
        ea, eb = a.reproducibility, b.reproducibility
        checks = {
            "task": bool(ma and mb and ma.task_type == mb.task_type),
            "dataset_hash": bool(ea and eb and ea.dataset_sha256 and ea.dataset_sha256 == eb.dataset_sha256),
            "target": bool(ma and mb and ma.target == mb.target),
            "feature_schema": bool(pa and pb and pa.feature_columns == pb.feature_columns),
            "metric": bool(ma and mb and ma.metric == mb.metric),
            "metric_direction": bool(ma and mb and self._metric_direction(ma.metric) == self._metric_direction(mb.metric)),
            "validation": bool(ma and mb and ma.validation == mb.validation),
            "split": bool(ea and eb and ea.split_fingerprint and ea.split_fingerprint == eb.split_fingerprint),
            "evaluation": bool(a.result and b.result and a.result.best_model and b.result.best_model and self.artifact_store.get_model_artifact(a.run_id, a.result.best_model) and self.artifact_store.get_model_artifact(b.run_id, b.result.best_model)),
        }
        missing_evidence = any(value is None for value in (ea, eb, pa, pb)) or not ea or not eb or not ea.dataset_sha256 or not eb.dataset_sha256 or not ea.split_fingerprint or not eb.split_fingerprint
        reasons = [label for key, label in {
            "task": "任务类型不同或缺失", "dataset_hash": "数据内容指纹不同或缺失", "target": "目标变量不同或缺失",
            "feature_schema": "特征及顺序不同或缺失", "metric": "评价指标不同或缺失", "metric_direction": "指标方向不同或缺失",
            "validation": "验证策略不同或缺失", "split": "数据划分指纹不同或缺失", "evaluation": "扩展评估证据不可用",
        }.items() if not checks[key]]
        status = "comparable" if all(checks.values()) else "evidence_insufficient" if missing_evidence else "not_comparable"
        return ComparabilityAssessment(run_a=a.run_id, run_b=b.run_id, status=status, checks=checks, reasons=reasons)

    @staticmethod
    def _metric_direction(metric: Optional[str]) -> Optional[str]:
        if not metric:
            return None
        return "minimize" if metric.casefold() in {"rmse", "mae", "mse", "log_loss", "logloss"} else "maximize"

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
