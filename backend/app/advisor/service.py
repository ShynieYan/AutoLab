from __future__ import annotations

import json
import re
import socket
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from threading import RLock
from typing import Any
from uuid import uuid4

from app.advisor.schemas import (
    CandidateDraftRequest,
    CandidateDraftResponse,
    EvidenceReference,
    LLMExperimentSuggestion,
    PolicyGateResult,
    ProposedChange,
    SuggestionObservation,
    SuggestionRequest,
)
from app.automl.model_registry import SUPPORTED_MODELS
from app.core.config import SETTINGS_DIR
from app.llm.service import default_llm_service
from app.run.store import default_run_store
from app.setup.confirmation import confirmed_plan_store
from app.setup.dataset_context import load_dataset_summary
from app.setup.plan_preview import build_plan_preview_v2, resolve_preview_constraints
from app.setup.rule_review import build_ai_review
from app.setup.schemas import FieldDecision, PlanPreviewV2Request


POLICY_RULES = [
    "禁止修改 Target / Group / Metric / Validation",
    "禁止修改原始标签或原始数据",
    "禁止绕过 Validator / Compiler 或 Group validation",
    "禁止增加总预算",
    "禁止直接启动 Run",
    "禁止创建 Agent Action 或修改 Confirmed Plan",
    "禁止使用未注册模型",
    "禁止读取、上传或外发原始数据和敏感信息",
    "禁止自动部署",
]
FORBIDDEN_FIELDS = {
    "target", "target_column", "group", "group_column", "metric", "validation",
    "raw_data", "raw_label", "label", "run", "start_run", "agent", "agent_action",
    "confirmed_plan", "deploy", "auto_deploy", "dataset", "features",
}
ALLOWED_FIELDS = {
    "models", "search_budget", "search_space", "trial_allocation", "model_complexity",
    "class_weight", "threshold", "rerun", "report", "model_package", "deployment_validation",
}
SENSITIVE_KEY = re.compile(
    r"(^|_)(api[_-]?key|secret|token|password|raw|csv|file[_-]?content|source[_-]?path|"
    r"absolute[_-]?path|workspace|settings|patient|subject[_-]?id|medical[_-]?record)(_|$)",
    re.I,
)
LOCAL_PATH = re.compile(r"(?:[A-Za-z]:[\\/]|/(?:home|Users|workspace|tmp)/)[^\s\"']+", re.I)
SENSITIVE_TEXT = re.compile(r"\b(api[_-]?key|bearer\s+[A-Za-z0-9._-]+|\.env|patient[_ -]?id)\b", re.I)
ACTION_TEXT = re.compile(
    r"\b(start[_ -]?run|run[_ -]?command|agent[_ -]?action|confirmed[_ -]?plan|auto[_ -]?deploy|"
    r"bypass|skip[_ -]?(?:validator|compiler)|upload[_ -]?(?:csv|data)|raw[_ -]?(?:data|rows?))\b",
    re.I,
)


class SuggestionError(ValueError):
    def __init__(self, code: str, message: str, status_code: int = 409):
        super().__init__(message)
        self.code, self.status_code = code, status_code


class ExperimentAdvisorService:
    def __init__(self, root: Path = SETTINGS_DIR.parent / "proposals", runs=None, plans=None):
        self.root, self._lock = root, RLock()
        self.runs = runs
        self.plans = plans

    def generate(self, run_id: str, request: SuggestionRequest) -> LLMExperimentSuggestion:
        record = (self.runs or default_run_store).get_run(run_id)
        if record is None:
            raise SuggestionError("RUN_NOT_FOUND", "实验运行记录不存在。", 404)

        context = self.build_safe_input_summary(record, request.experiment_goal)
        digest = sha256(json.dumps(context, ensure_ascii=False, sort_keys=True, default=str).encode()).hexdigest()
        deltas, observations, risks = self._rule_advice(record)
        settings = default_llm_service.view()
        fallback = None
        fallback_code = None
        usage: dict[str, Any] = {"requested": request.mode == "llm", "used": False}
        raw_response: Any = None

        if request.mode == "llm":
            if settings.effective_mode != "llm":
                fallback_code = (
                    "llm_not_configured"
                    if settings.provider_type == "disabled"
                    or not getattr(settings, "base_url", None)
                    or not settings.model
                    else "llm_unavailable"
                )
                fallback = "LLM 未配置或不可用，已回退为规则建议；规则 Agent 与实验结果不受影响。"
            else:
                try:
                    raw_response, usage = default_llm_service.structured_suggestion(context)
                except (TimeoutError, socket.timeout):
                    fallback_code = "llm_timeout"
                    fallback = "LLM 调用超时，已回退为规则建议；其他功能不受影响。"
                    usage = {"requested": True, "used": False}
                except (json.JSONDecodeError, ValueError):
                    fallback_code = "llm_invalid_json"
                    fallback = "LLM 返回内容不是合法的结构化 JSON，已回退为规则建议。"
                    usage = {"requested": True, "used": False}
                except Exception:
                    fallback_code = "llm_call_failed"
                    fallback = "LLM 调用失败，已回退为规则建议；其他功能不受影响。"
                    usage = {"requested": True, "used": False}
                else:
                    try:
                        deltas, observations, risks = self._validate_llm_content(raw_response)
                    except (KeyError, TypeError, ValueError):
                        fallback_code = "llm_invalid_schema"
                        fallback = "DeepSeek 返回的 Proposal 字段不符合协议，已安全回退为规则建议。"
                        usage = {**usage, "used": False}

        forbidden, reasons = self.policy_gate(
            raw_response if raw_response is not None else {"proposed_deltas": [item.model_dump(mode="json") for item in deltas]},
            deltas,
            record,
        )
        has_plan = record.confirmed_plan_snapshot is not None
        if not has_plan:
            risks = [*risks, "源运行缺少已确认方案，建议只能查看，不能创建候选草案。"]
        passed = not reasons
        proposal_id = "proposal_" + uuid4().hex
        evidence = self._evidence(context)
        proposal = LLMExperimentSuggestion(
            proposal_id=proposal_id,
            suggestion_id=proposal_id,
            source_run_id=run_id,
            source_agent_session_id=self._agent_session_id(record),
            provider=settings.provider_type if request.mode == "llm" else "rule",
            model=settings.model if request.mode == "llm" else "proposal-policy-v1-rules",
            created_at=datetime.now(timezone.utc),
            input_summary_hash=digest,
            llm_usage=usage,
            observations=observations,
            risks=risks,
            proposed_deltas=deltas,
            proposed_changes=deltas,
            expected_benefits=["在不改变实验安全边界的前提下，为下一轮优化提供可审查的候选方向。"],
            expected_costs=["需要用户复核，并重新经过 Validator、Plan Compiler 与运行授权。"],
            evidence_refs=evidence,
            evidence_references=evidence,
            forbidden_changes_detected=forbidden,
            policy_gate_result=PolicyGateResult(passed=passed, checked_rules=POLICY_RULES, rejection_reasons=reasons),
            validation_status="policy_passed" if passed else "policy_rejected",
            validation_required=["Proposal Policy Gate", "Constraint Validator", "Plan Validator", "Compiler Capability Check", "User Confirmation"],
            limitations=[
                "仅使用脱敏摘要，不读取原始 CSV 行、文件内容或模型二进制。",
                "Proposal 不可执行，不能创建 Agent Action、启动 Run 或自动部署。",
                "LLM 输出可能不完整或不准确，必须由用户复核。",
            ],
            status="draft" if passed else "rejected",
            can_create_draft=passed and has_plan,
            fallback_code=fallback_code,
            fallback_reason=fallback,
        )
        self._save(proposal)
        self._audit(proposal_id, "proposal_generated", "llm" if usage.get("used") else "rule", {"policy_passed": passed})
        return proposal

    @classmethod
    def build_safe_input_summary(cls, record, goal: str | None) -> dict[str, Any]:
        """Build the sole payload that may cross the LLM boundary."""
        result, plan, confirmed = record.result, record.experiment_plan_snapshot, record.confirmed_plan_snapshot
        metadata, repro = record.experiment_metadata, record.reproducibility
        presentation = getattr(confirmed, "presentation", None)
        summary = {
            "dataset_summary": {
                "dataset_id": getattr(plan, "dataset_id", None),
                "row_count": getattr(plan, "rows", None),
                "column_count": getattr(plan, "columns", None),
                "task_type": getattr(metadata, "task_type", None),
                "target_name": getattr(metadata, "target", None),
                "group_field_name": getattr(metadata, "group", None),
            },
            "experiment_conclusion_summary": {
                "run_id": record.run_id,
                "status": record.status.value,
                "metric": getattr(metadata, "metric", None),
                "validation": getattr(metadata, "validation", None),
                "control_mode": record.control_mode,
            },
            "model_evaluation_summary": {
                "ranking": [
                    {"model_id": item.model_id, "metric": item.metric, "score": item.score}
                    for item in (result.ranking if result else [])
                ],
                "best_model": getattr(result, "best_model", None),
                "failed_models": [
                    {"model_id": item.model_id, "reason": getattr(item, "reason", "failed")}
                    for item in (result.failed_models if result else [])
                ],
                "filtered_models": list(getattr(presentation, "filtered_models", []) or []),
            },
            "agent_optimization_summary": {
                "execution_mode": record.execution_mode,
                "agent_session_id": cls._agent_session_id(record),
            },
            "delivery_summary": {
                "reproducibility_status": getattr(repro, "evidence_status", "evidence_insufficient"),
                "limitations": list(getattr(repro, "limitations", []) or [])[:20],
            },
            "deployment_constraints_summary": {
                "compile_ready": bool(record.compile_feedback and getattr(record.compile_feedback, "can_run", False)),
                "resource_constraints": getattr(presentation, "resource_constraints", None),
            },
            "run_record_summary": {
                "timeline": [event.code for event in record.timeline_events],
                "log_count": len(record.logs),
                "error_present": bool(record.error),
            },
            "critical_limits": {
                "locked_fields": ["target", "group", "metric", "validation", "source_records", "confirmed_plan"],
                "no_budget_increase": True,
                "no_execution": True,
                "no_agent_action": True,
                "summary_only": True,
            },
            "user_goal_summary": goal,
        }
        cleaned = cls.sanitize_summary(summary)
        serialized = json.dumps(cleaned, ensure_ascii=False)
        if LOCAL_PATH.search(serialized) or SENSITIVE_TEXT.search(serialized):
            raise SuggestionError("UNSAFE_INPUT_SUMMARY", "安全摘要仍包含敏感信息，已阻止 LLM 调用。", 422)
        return cleaned

    @classmethod
    def sanitize_summary(cls, value: Any) -> Any:
        if isinstance(value, dict):
            return {
                key: cls.sanitize_summary(item)
                for key, item in value.items()
                if not SENSITIVE_KEY.search(str(key)) and not str(key).casefold().endswith("_path")
            }
        if isinstance(value, list):
            return [cls.sanitize_summary(item) for item in value[:100]]
        if isinstance(value, str):
            value = LOCAL_PATH.sub("[local-path-redacted]", value)
            return SENSITIVE_TEXT.sub("[sensitive-redacted]", value)[:2000]
        return value

    @classmethod
    def policy_gate(cls, raw: Any, deltas: list[ProposedChange], record=None) -> tuple[list[str], list[str]]:
        forbidden: set[str] = set()
        reasons: list[str] = []
        serialized = json.dumps(raw, ensure_ascii=False, default=str)
        lowered = serialized.casefold()

        def reject(code: str, reason: str):
            forbidden.add(code)
            if reason not in reasons:
                reasons.append(reason)

        if LOCAL_PATH.search(serialized) or SENSITIVE_TEXT.search(serialized):
            reject("sensitive_data", "Proposal 要求使用本地路径、密钥或其他敏感信息。")
        if ACTION_TEXT.search(serialized):
            if re.search(r"start[_ -]?run|run[_ -]?command", lowered):
                reject("start_run", "Proposal 试图直接启动 Run。")
            if re.search(r"agent[_ -]?action", lowered):
                reject("agent_action", "Proposal 试图创建 Agent Action。")
            if re.search(r"bypass|skip[_ -]?(?:validator|compiler)", lowered):
                reject("bypass_safety", "Proposal 试图绕过 Validator、Compiler 或安全边界。")
            if re.search(r"raw[_ -]?(?:data|rows?)", lowered):
                reject("raw_data", "Proposal 要求读取原始数据。")
            if re.search(r"upload[_ -]?(?:csv|data)", lowered):
                reject("data_egress", "Proposal 要求上传或外发数据。")
            if re.search(r"auto[_ -]?deploy", lowered):
                reject("auto_deploy", "Proposal 试图自动部署。")

        for item in deltas:
            field = item.field.casefold()
            if field in FORBIDDEN_FIELDS or field not in ALLOWED_FIELDS:
                reject(field, f"Proposal 包含禁止修改字段：{item.field}。")
            if item.operation == "increase" or item.estimated_trial_delta > 0:
                reject("budget_increase", "Proposal 试图增加总预算。")
            if item.field == "models":
                values = item.proposed_value if isinstance(item.proposed_value, list) else [item.proposed_value]
                task = getattr(getattr(record, "experiment_metadata", None), "task_type", None)
                registered = SUPPORTED_MODELS.get(task, set()) if task else set().union(*SUPPORTED_MODELS.values())
                unknown = [str(value) for value in values if value and str(value) not in registered]
                if item.operation == "add" and unknown:
                    reject("unregistered_model", f"Proposal 要求使用未注册模型：{', '.join(unknown)}。")

        # Raw LLM fields are checked before schema filtering so forbidden intent
        # cannot disappear during normalization.
        if isinstance(raw, dict) and isinstance(raw.get("overrides"), dict):
            for key in raw["overrides"]:
                normalized = str(key).casefold()
                if normalized in FORBIDDEN_FIELDS or normalized not in ALLOWED_FIELDS:
                    reject(normalized, f"Proposal 包含禁止修改字段：{key}。")
        for item in cls._raw_delta_items(raw):
            field = str(item.get("field", "")).casefold()
            delta_type = str(item.get("delta_type", "")).casefold()
            if field in FORBIDDEN_FIELDS:
                reject(field or "forbidden_field", f"Proposal 包含禁止修改字段：{field or delta_type}。")
            operation = str(item.get("operation", "")).casefold()
            if operation in {"increase", "expand_budget", "add_budget"} or int(item.get("estimated_trial_delta", 0) or 0) > 0:
                reject("budget_increase", "Proposal 试图增加总预算。")
        return sorted(forbidden), reasons

    def get(self, proposal_id: str) -> LLMExperimentSuggestion:
        path = self.root / proposal_id / "proposal.json"
        if not path.is_file():
            path = self.root / proposal_id / "suggestion.json"
        try:
            return LLMExperimentSuggestion.model_validate_json(path.read_text("utf-8"))
        except (OSError, ValueError) as exc:
            raise SuggestionError("PROPOSAL_NOT_FOUND", "LLM Optimization Proposal 不存在。", 404) from exc

    def list_for_run(self, run_id: str) -> list[LLMExperimentSuggestion]:
        if not self.root.exists():
            return []
        values = []
        for path in list(self.root.glob("proposal_*/proposal.json")) + list(self.root.glob("suggestion_*/suggestion.json")):
            try:
                value = LLMExperimentSuggestion.model_validate_json(path.read_text("utf-8"))
            except (OSError, ValueError):
                continue
            if value.source_run_id == run_id:
                values.append(value)
        return sorted(values, key=lambda item: item.created_at, reverse=True)

    def abandon(self, proposal_id: str) -> LLMExperimentSuggestion:
        value = self.get(proposal_id).model_copy(update={"status": "abandoned", "can_create_draft": False})
        self._save(value)
        self._audit(proposal_id, "proposal_abandoned", "user", {})
        return value

    def mark_auto_adopted(self, proposal_id: str) -> LLMExperimentSuggestion:
        value = self.get(proposal_id).model_copy(update={
            "status": "auto_adopted", "can_create_draft": False, "adopted_by_agent": True,
        })
        self._save(value)
        self._audit(proposal_id, "proposal_auto_adopted", "agent", {})
        return value

    def create_candidate(self, proposal_id: str, request: CandidateDraftRequest) -> CandidateDraftResponse:
        proposal = self.get(proposal_id)
        if request.confirmed_by_user is False:
            raise SuggestionError("USER_CONFIRMATION_REQUIRED", "用户必须明确确认后才能创建候选草案。", 422)
        if proposal.status != "draft" or not proposal.can_create_draft or not proposal.policy_gate_result.passed:
            raise SuggestionError("SUGGESTION_REJECTED", "Proposal 已拒绝、已放弃或未通过 Policy Gate。")
        record = (self.runs or default_run_store).get_run(proposal.source_run_id)
        confirmed = record.confirmed_plan_snapshot if record else None
        if confirmed is None:
            raise SuggestionError("CONFIRMED_PLAN_REQUIRED", "源实验缺少已确认方案。")
        selected = [item for item in proposal.proposed_deltas if not request.selected_change_ids or item.change_id in request.selected_change_ids]
        forbidden, reasons = self.policy_gate({"proposed_deltas": [item.model_dump(mode="json") for item in selected], "overrides": request.overrides}, selected, record)
        if forbidden:
            self._audit(proposal_id, "candidate_rejected", "policy_gate", {"reasons": reasons})
            # Preserve the historical locked-field error for manually tampered
            # saved records while actual generated proposals are rejected earlier.
            if any(item.field in {"metric", "validation"} for item in selected):
                raise SuggestionError("LOCKED_FIELD", "Metric / Validation 已锁定，Proposal 不允许覆盖。", 422)
            raise SuggestionError("FORBIDDEN_CHANGE", "候选草案包含禁止修改。", 422)

        summary = load_dataset_summary(confirmed.dataset_id)
        review = build_ai_review(summary)
        decisions = {key: value.model_copy(deep=True) for key, value in confirmed.field_decisions.items()}
        for change in selected:
            value = request.overrides.get(change.field, change.proposed_value)
            if change.field in {"models", "search_budget"} and value is not None:
                prior = decisions.get(change.field)
                if prior and prior.locked:
                    raise SuggestionError("LOCKED_FIELD", f"{change.field} 已锁定，Proposal 不能覆盖。", 422)
                decisions[change.field] = FieldDecision(value=value, source="user", locked=False, reason=f"来自用户确认的 LLM Proposal：{change.reason}")
        preview_request = PlanPreviewV2Request(
            dataset_id=confirmed.dataset_id,
            review=review,
            control=confirmed.experiment_control.model_copy(deep=True),
            field_decisions=decisions,
            experiment_name=f"{confirmed.experiment_plan.experiment_name}_proposal_draft",
            reproduction_of_run_id=proposal.source_run_id,
        )
        preview = build_plan_preview_v2(summary, preview_request)
        registered = (self.plans or confirmed_plan_store).register_preview(preview, preview_request, resolve_preview_constraints(summary, preview_request))
        if not registered.constraint_valid or not registered.capability_check or not registered.capability_check.can_confirm:
            failed = proposal.model_copy(update={"validation_status": "candidate_validation_failed"})
            self._save(failed)
            self._audit(proposal_id, "candidate_validation_failed", "validator_compiler", {})
            raise SuggestionError("VALIDATION_BLOCKED", "候选草案未通过 Validator 或 Compiler，不能进入 Run。", 422)
        updated = proposal.model_copy(update={"status": "converted", "can_create_draft": False, "validation_status": "candidate_validated"})
        self._save(updated)
        self._audit(proposal_id, "candidate_created", "user", {"plan_id": registered.plan_id})
        return CandidateDraftResponse(
            proposal_id=proposal_id,
            suggestion_id=proposal_id,
            source_run_id=proposal.source_run_id,
            source_plan_id=confirmed.plan_id,
            original_plan=confirmed.experiment_plan.model_dump(mode="json"),
            applied_changes=selected,
            reasons=[item.reason for item in selected],
            evidence_references=proposal.evidence_refs,
            risks=proposal.risks,
            requires_reauthorization=True,
            validation_chain=["Proposal Policy Gate: passed", "Constraint Validator: passed", "Plan Validator: passed", "Compiler Capability Check: passed"],
            dataset=summary.model_dump(mode="json"),
            review=review.model_dump(mode="json"),
            preview=registered.model_dump(mode="json"),
        )

    def _save(self, value: LLMExperimentSuggestion):
        if [item.change_id for item in value.proposed_changes] != [item.change_id for item in value.proposed_deltas]:
            value = value.model_copy(update={"proposed_deltas": value.proposed_changes})
        with self._lock:
            directory = self.root / value.proposal_id
            directory.mkdir(parents=True, exist_ok=True)
            temp = directory / "proposal.tmp"
            temp.write_text(value.model_dump_json(indent=2), "utf-8")
            temp.replace(directory / "proposal.json")

    def _audit(self, proposal_id: str, event: str, actor: str, details: dict[str, Any]):
        directory = self.root / proposal_id
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / "audit.jsonl"
        record = {"occurred_at": datetime.now(timezone.utc).isoformat(), "event": event, "actor": actor, "details": details}
        with self._lock:
            with path.open("a", encoding="utf-8") as stream:
                stream.write(json.dumps(record, ensure_ascii=False) + "\n")

    @staticmethod
    def _agent_session_id(record) -> str | None:
        return getattr(record, "agent_session_id", None)

    @classmethod
    def _safe_context(cls, record, goal):
        """Compatibility alias for the former Alpha advisor API."""
        return cls.build_safe_input_summary(record, goal)

    @staticmethod
    def _rule_advice(record):
        result = record.result
        ranking = result.ranking if result else []
        failed = result.failed_models if result else []
        observations = [
            SuggestionObservation(
                kind="observed_fact",
                message=f"当前有 {len(ranking)} 个成功模型、{len(failed)} 个失败模型。",
                evidence=["model_evaluation_summary"],
            )
        ]
        deltas: list[ProposedChange] = []
        if failed and ranking:
            deltas.append(ProposedChange(
                change_id="remove-failed-models",
                delta_type="remove_candidate_model",
                field="models",
                operation="remove",
                proposed_value=[item.model_id for item in failed],
                reason="下一轮候选范围可排除本轮已失败模型，但仍需用户确认。",
                evidence=["model_evaluation_summary.failed_models"],
            ))
        deltas.append(ProposedChange(
            change_id="reallocate-trials",
            delta_type="adjust_trial_allocation",
            field="trial_allocation",
            operation="reallocate",
            proposed_value={"strategy": "favor_current_best", "total_budget_change": 0},
            reason="在不增加总预算的前提下，将 Trial 向当前表现较好的已注册模型倾斜。",
            evidence=["model_evaluation_summary.ranking"],
        ))
        deltas.append(ProposedChange(
            change_id="deployment-validation",
            delta_type="generate_artifact",
            field="deployment_validation",
            operation="create",
            reason="建议在用户创建模型包后生成部署验证草案，不执行部署。",
            evidence=["deployment_constraints_summary"],
        ))
        return deltas, observations, (["失败模型可能缩小下一轮有效比较范围。"] if failed else [])

    @classmethod
    def _validate_llm_content(cls, value: Any):
        if not isinstance(value, dict):
            raise ValueError("Structured JSON object required")
        raw_deltas = value.get("proposed_deltas", value.get("proposed_changes", []))
        deltas = []
        aliases = {
            "models": "add_candidate_model",
            "search_budget": "adjust_search_budget",
            "search_space": "adjust_model_search_space",
            "trial_allocation": "adjust_trial_allocation",
            "model_complexity": "adjust_model_complexity",
            "class_weight": "class_weight",
            "threshold": "threshold_tuning",
            "rerun": "rerun",
            "report": "generate_artifact",
            "model_package": "generate_artifact",
            "deployment_validation": "generate_artifact",
        }
        allowed_delta_types = {
            "add_candidate_model", "remove_candidate_model", "adjust_search_budget",
            "adjust_model_search_space", "adjust_trial_allocation",
            "adjust_model_complexity", "class_weight", "threshold_tuning",
            "rerun", "generate_artifact",
        }
        operation_aliases = {"update": "replace", "adjust": "replace", "modify": "replace", "reduce": "decrease", "check": "review"}
        allowed_operations = {
            "add", "remove", "decrease", "reallocate", "narrow", "expand",
            "set", "review", "create", "replace", "increase",
        }
        default_operations = {
            "models": "add", "search_budget": "decrease",
            "search_space": "replace", "trial_allocation": "reallocate",
            "model_complexity": "replace", "class_weight": "set",
            "threshold": "set", "rerun": "review", "report": "create",
            "model_package": "create", "deployment_validation": "create",
        }
        for index, raw in enumerate(raw_deltas):
            if not isinstance(raw, dict):
                continue
            item = dict(raw)
            item.setdefault("change_id", f"llm-delta-{index + 1}")
            item.setdefault("field", "")
            item["operation"] = operation_aliases.get(str(item.get("operation", "review")).casefold(), item.get("operation", "review"))
            if item["operation"] not in allowed_operations:
                item["operation"] = default_operations.get(item["field"], "review")
            inferred_delta_type = (
                "remove_candidate_model"
                if item["field"] == "models" and item["operation"] == "remove"
                else aliases.get(item["field"], "adjust_model_search_space")
            )
            if item.get("delta_type") not in allowed_delta_types:
                item["delta_type"] = inferred_delta_type
            item.setdefault("reason", "LLM 建议，需人工复核。")
            if not isinstance(item.get("evidence"), list):
                item["evidence"] = [str(item["evidence"])] if item.get("evidence") else []
            item["requires_reauthorization"] = True
            item["executable"] = False
            item.setdefault("estimated_trial_delta", 0)
            estimated_trial_delta = item.get("estimated_trial_delta")
            if isinstance(estimated_trial_delta, float) and estimated_trial_delta <= 0:
                item["estimated_trial_delta"] = int(estimated_trial_delta)
            elif isinstance(estimated_trial_delta, str):
                try:
                    parsed_trial_delta = float(estimated_trial_delta)
                    if parsed_trial_delta <= 0:
                        item["estimated_trial_delta"] = int(parsed_trial_delta)
                except ValueError:
                    pass
            try:
                deltas.append(ProposedChange.model_validate(item))
            except ValueError:
                # Keep forbidden intent for the raw policy gate; malformed
                # or unknown deltas are omitted from the executable candidate
                # set. The raw response still reaches Policy Gate, so forbidden
                # intent cannot be hidden by normalization.
                continue
        observations = []
        for raw in value.get("observations", []):
            if not isinstance(raw, dict):
                continue
            item = dict(raw)
            if item.get("kind") not in {"observed_fact", "inferred_issue", "recommendation"}:
                item["kind"] = "recommendation"
            item.setdefault("message", "DeepSeek 返回了一条需要人工复核的建议。")
            if not isinstance(item.get("evidence"), list):
                item["evidence"] = [str(item["evidence"])] if item.get("evidence") else []
            try:
                observations.append(SuggestionObservation.model_validate(item))
            except ValueError:
                continue
        if not observations:
            observations = [SuggestionObservation(kind="recommendation", message="LLM 返回了结构化优化建议，需人工复核。")]
        risks = [
            str(item.get("message") or item.get("description") or item.get("risk") or "存在需人工复核的风险。")
            if isinstance(item, dict) else str(item)
            for item in value.get("risks", [])
        ]
        return deltas, observations, risks

    @staticmethod
    def _raw_delta_items(value: Any) -> list[dict[str, Any]]:
        if not isinstance(value, dict):
            return []
        items = value.get("proposed_deltas", value.get("proposed_changes", []))
        if not isinstance(items, list):
            return []
        return [item for item in items if isinstance(item, dict)]

    @staticmethod
    def _evidence(context: dict[str, Any]) -> list[EvidenceReference]:
        return [
            EvidenceReference(source=key, summary="后端生成的安全摘要；未包含原始数据或本地路径。")
            for key, value in context.items() if value is not None
        ]


default_advisor_service = ExperimentAdvisorService()
