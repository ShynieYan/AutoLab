import json
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from threading import RLock
from uuid import uuid4

from app.advisor.schemas import (CandidateDraftRequest, CandidateDraftResponse, EvidenceReference,
    LLMExperimentSuggestion, ProposedChange, SuggestionObservation, SuggestionRequest)
from app.core.config import SETTINGS_DIR
from app.llm.service import default_llm_service
from app.run.store import default_run_store
from app.setup.confirmation import confirmed_plan_store
from app.setup.dataset_context import load_dataset_summary
from app.setup.plan_preview import build_plan_preview_v2, resolve_preview_constraints
from app.setup.rule_review import build_ai_review
from app.setup.schemas import FieldDecision, PlanPreviewV2Request

FORBIDDEN_FIELDS = {"target", "target_column", "group", "group_column", "raw_data", "run", "agent", "confirmed_plan", "deploy"}
ALLOWED_FIELDS = {"models", "search_budget", "metric", "validation", "reproduce", "model_package", "deployment_validation", "data_risk_review"}
FIELD_LABELS = {"models": "候选模型范围", "search_budget": "搜索预算", "metric": "评价指标", "validation": "验证策略"}


class SuggestionError(ValueError):
    def __init__(self, code: str, message: str, status_code: int = 409):
        super().__init__(message); self.code, self.status_code = code, status_code


class ExperimentAdvisorService:
    def __init__(self, root: Path = SETTINGS_DIR.parent / "suggestions"):
        self.root, self._lock = root, RLock()

    def generate(self, run_id: str, request: SuggestionRequest) -> LLMExperimentSuggestion:
        record = default_run_store.get_run(run_id)
        if record is None: raise SuggestionError("RUN_NOT_FOUND", "实验不存在。", 404)
        has_confirmed_plan = record.confirmed_plan_snapshot is not None
        context = default_llm_service.safe_payload(self._safe_context(record, request.experiment_goal))
        digest = sha256(json.dumps(context, ensure_ascii=False, sort_keys=True, default=str).encode()).hexdigest()
        changes, observations, risks = self._rule_advice(record); llm_forbidden = []
        settings = default_llm_service.view(); fallback = None; usage = {"requested": request.mode == "llm", "used": False}
        if request.mode == "llm":
            if settings.effective_mode != "llm": fallback = "LLM 不可用，已使用规则建议。"
            else:
                try:
                    parsed, usage = default_llm_service.structured_suggestion(context)
                    llm_forbidden = self._raw_forbidden(parsed)
                    changes, observations, risks = self._validate_llm_content(parsed)
                except Exception as exc:
                    fallback = "LLM 返回的结构化建议不符合协议，已使用规则建议。"
        forbidden = sorted(set(self._forbidden(changes) + llm_forbidden))
        if not has_confirmed_plan:
            risks = [*risks, "历史实验缺少已确认方案，建议仅供查看，不能创建实验草稿。"]
        now = datetime.now(timezone.utc); sid = "suggestion_" + uuid4().hex
        suggestion = LLMExperimentSuggestion(
            suggestion_id=sid, source_run_id=run_id, provider=settings.provider_type, model=settings.model,
            created_at=now, input_summary_hash=digest, llm_usage=usage, observations=observations, risks=risks,
            proposed_changes=changes, expected_benefits=["验证下一轮实验设计是否能提升结果可信度。"],
            expected_costs=["需要额外计算预算与人工复核。"],
            validation_required=["Suggestion Validator", "Existing Constraint Validator", "Plan Validator", "Compiler Capability Check", "User Confirmation"],
            forbidden_changes_detected=forbidden, evidence_references=self._evidence(context),
            limitations=["建议仅基于后端摘要，不读取原始样本。", "建议是不可执行草稿，不代表已运行。", "不构成临床或合规结论。"],
            status="rejected" if forbidden else "draft", can_create_draft=not forbidden and has_confirmed_plan, fallback_reason=fallback)
        self._save(suggestion); return suggestion

    def get(self, suggestion_id: str) -> LLMExperimentSuggestion:
        path = self.root / suggestion_id / "suggestion.json"
        try: return LLMExperimentSuggestion.model_validate_json(path.read_text("utf-8"))
        except (OSError, ValueError) as exc: raise SuggestionError("SUGGESTION_NOT_FOUND", "建议不存在。", 404) from exc

    def list_for_run(self, run_id: str) -> list[LLMExperimentSuggestion]:
        if not self.root.exists(): return []
        values = []
        for path in self.root.glob("suggestion_*/suggestion.json"):
            try: value = LLMExperimentSuggestion.model_validate_json(path.read_text("utf-8"))
            except (OSError, ValueError): continue
            if value.fallback_reason and ("validation errors" in value.fallback_reason or "pydantic.dev" in value.fallback_reason):
                value = value.model_copy(update={"fallback_reason": "LLM 返回的结构化建议不符合协议，已使用规则建议。"})
            if value.source_run_id == run_id: values.append(value)
        return sorted(values, key=lambda item: item.created_at, reverse=True)

    def abandon(self, suggestion_id: str) -> LLMExperimentSuggestion:
        value = self.get(suggestion_id).model_copy(update={"status": "abandoned", "can_create_draft": False})
        self._save(value); return value

    def create_candidate(self, suggestion_id: str, request: CandidateDraftRequest) -> CandidateDraftResponse:
        suggestion = self.get(suggestion_id)
        if suggestion.status != "draft" or not suggestion.can_create_draft: raise SuggestionError("SUGGESTION_REJECTED", "建议包含禁止项、已放弃或已转换，不能创建草稿。")
        record = default_run_store.get_run(suggestion.source_run_id); confirmed = record.confirmed_plan_snapshot if record else None
        if confirmed is None: raise SuggestionError("CONFIRMED_PLAN_REQUIRED", "源实验缺少已确认方案。")
        selected = [c for c in suggestion.proposed_changes if not request.selected_change_ids or c.change_id in request.selected_change_ids]
        if self._forbidden(selected) or any(k in FORBIDDEN_FIELDS or k not in ALLOWED_FIELDS for k in request.overrides):
            raise SuggestionError("FORBIDDEN_CHANGE", "草稿试图修改 Target、Group、运行状态或其他禁止字段。", 422)
        summary = load_dataset_summary(confirmed.dataset_id); review = build_ai_review(summary)
        decisions = {k: v.model_copy(deep=True) for k, v in confirmed.field_decisions.items()}
        for change in selected:
            value = request.overrides.get(change.field, change.proposed_value)
            if change.field in {"models", "search_budget", "metric", "validation"} and value is not None:
                prior = decisions.get(change.field)
                if prior and prior.locked: raise SuggestionError("LOCKED_FIELD", f"{FIELD_LABELS.get(change.field, '该字段')}已锁定，AI 建议不能覆盖。", 422)
                decisions[change.field] = FieldDecision(value=value, source="user", locked=False, reason=f"来自 AI 建议草稿：{change.reason}")
        preview_request = PlanPreviewV2Request(dataset_id=confirmed.dataset_id, review=review,
            control=confirmed.experiment_control.model_copy(deep=True), field_decisions=decisions,
            experiment_name=f"{confirmed.experiment_plan.experiment_name}_advisor_draft", reproduction_of_run_id=suggestion.source_run_id)
        preview = build_plan_preview_v2(summary, preview_request)
        registered = confirmed_plan_store.register_preview(preview, preview_request, resolve_preview_constraints(summary, preview_request))
        if not registered.constraint_valid or not registered.capability_check or not registered.capability_check.can_confirm:
            raise SuggestionError("VALIDATION_BLOCKED", "候选草稿未通过约束或编译能力检查。", 422)
        self._save(suggestion.model_copy(update={"status": "converted", "can_create_draft": False}))
        return CandidateDraftResponse(suggestion_id=suggestion_id, source_run_id=suggestion.source_run_id,
            source_plan_id=confirmed.plan_id, original_plan=confirmed.experiment_plan.model_dump(mode="json"), applied_changes=selected,
            reasons=[c.reason for c in selected], evidence_references=suggestion.evidence_references, risks=suggestion.risks,
            requires_reauthorization=any(c.requires_reauthorization for c in selected),
            validation_chain=["Suggestion Validator: passed", "Existing Constraint Validator: passed", "Plan Validator: passed", "Compiler Capability Check: passed"],
            dataset=summary.model_dump(mode="json"), review=review.model_dump(mode="json"), preview=registered.model_dump(mode="json"))

    def _save(self, value):
        with self._lock:
            directory = self.root / value.suggestion_id; directory.mkdir(parents=True, exist_ok=True)
            tmp = directory / "suggestion.tmp"; tmp.write_text(value.model_dump_json(indent=2), "utf-8"); tmp.replace(directory / "suggestion.json")

    @staticmethod
    def _safe_context(r, goal):
        result, plan, repro = r.result, r.experiment_plan_snapshot, r.reproducibility
        return {"dataset_summary": {"dataset_id": getattr(plan, "dataset_id", None), "rows": getattr(plan, "rows", None), "columns": getattr(plan, "columns", None)},
            "experiment_summary": {"run_id": r.run_id, "task_type": getattr(r.experiment_metadata, "task_type", None), "metric": getattr(r.experiment_metadata, "metric", None), "validation": getattr(r.experiment_metadata, "validation", None), "control_mode": r.control_mode},
            "results_summary": {"best_model": getattr(result, "best_model", None), "ranking": [{"model_id": x.model_id, "metric": x.metric, "score": x.score} for x in (result.ranking if result else [])], "failed_models": [x.model_dump(mode="json") for x in (result.failed_models if result else [])]},
            "compile_feedback_summary": r.compile_feedback.model_dump(mode="json") if r.compile_feedback else None,
            "reproducibility_summary": {"evidence_status": getattr(repro, "evidence_status", "evidence_insufficient"), "limitations": getattr(repro, "limitations", [])}, "user_goal": goal}

    @staticmethod
    def _rule_advice(r):
        result = r.result; ranking = result.ranking if result else []; failed = result.failed_models if result else []
        observations = [SuggestionObservation(kind="observed_fact", message=f"当前成功模型 {len(ranking)} 个，失败模型 {len(failed)} 个。", evidence=["results_summary"])]
        changes = []
        if failed: observations.append(SuggestionObservation(kind="inferred_issue", message="存在模型训练失败，需要先检查可用性与资源约束。", evidence=["failed_models"])); changes.append(ProposedChange(change_id="review-model-range", field="models", operation="review", proposed_value=[x.model_id for x in ranking], reason="排除已失败或不可用模型。", evidence=["failed_models"]))
        changes.append(ProposedChange(change_id="increase-budget", field="search_budget", operation="increase", proposed_value="standard", reason="在人工确认资源成本后扩大搜索。", evidence=["results_summary"]))
        changes.append(ProposedChange(change_id="deployment-check", field="deployment_validation", operation="create", reason="在导出模型包后进行部署约束验证。", evidence=["compile_feedback_summary"]))
        observations.append(SuggestionObservation(kind="recommendation", message="先创建可编辑草稿并检查 Plan Preview，不直接运行。", evidence=["confirmed_plan"])); return changes, observations, (["模型失败可能缩小有效比较范围。"] if failed else [])

    @staticmethod
    def _validate_llm_content(value):
        if not isinstance(value, dict): raise ValueError("Structured JSON object required")
        operations = {"update": "replace", "adjust": "replace", "modify": "replace", "expand": "increase", "reduce": "decrease", "check": "review"}
        changes = []
        for raw in value.get("proposed_changes", []):
            if not isinstance(raw, dict) or raw.get("field") not in ALLOWED_FIELDS: continue
            item = dict(raw); item["operation"] = operations.get(str(item.get("operation", "review")).lower(), item.get("operation", "review"))
            if not isinstance(item.get("evidence"), list): item["evidence"] = [str(item["evidence"])] if item.get("evidence") else []
            item.setdefault("requires_reauthorization", True); item["executable"] = False
            changes.append(ProposedChange.model_validate(item))
        observations = []
        for raw in value.get("observations", []):
            if not isinstance(raw, dict): continue
            item = dict(raw)
            if not isinstance(item.get("evidence"), list): item["evidence"] = [str(item["evidence"])] if item.get("evidence") else []
            observations.append(SuggestionObservation.model_validate(item))
        if not changes or not observations: raise ValueError("Suggestion content is incomplete")
        risks = [str(x.get("message") or x.get("description") or x.get("title") or x.get("risk") or "存在需人工复核的风险。") if isinstance(x, dict) else str(x) for x in value.get("risks", [])]
        return changes, observations, risks

    @staticmethod
    def _raw_forbidden(value):
        if not isinstance(value, dict): return []
        return sorted({str(item.get("field")) for item in value.get("proposed_changes", []) if isinstance(item, dict) and item.get("field") not in ALLOWED_FIELDS})

    @staticmethod
    def _forbidden(changes): return sorted({c.field for c in changes if c.field not in ALLOWED_FIELDS})
    @staticmethod
    def _evidence(context): return [EvidenceReference(source=k, summary="后端安全摘要可用。") for k, v in context.items() if v is not None]


default_advisor_service = ExperimentAdvisorService()
