from datetime import datetime, timezone
from uuid import uuid4

from app.planner.constraint_validator import validate_plan_constraints
from app.planner.constraints import ResolvedExperimentConstraints
from app.planner.plan_compiler import PlanCompilationError, compile_plan
from app.automl.search_space import iter_param_grid
from app.planner.plan_validator import validate_plan
from app.setup.schemas import (
    CapabilityCheck,
    CapabilityItem,
    ConfirmedPlan,
    PlanConfirmRequest,
    PlanPreviewV2,
    PlanPreviewV2Request,
    PlanStateResponse,
)
from app.setup.plan_store import PersistedPlanRecord, PersistentConfirmedPlanStore


class PlanConfirmationError(ValueError):
    def __init__(self, code: str, message: str, status_code: int = 409):
        super().__init__(message)
        self.code = code
        self.status_code = status_code


def check_execution_capability(plan) -> CapabilityCheck:
    checked_at = datetime.now(timezone.utc)
    validation = validate_plan(plan)
    if not validation.summary.can_compile:
        items = [
            CapabilityItem(
                field="search_budget" if issue.code == "deep_budget_unsupported" else issue.path,
                label="方案完整性",
                status="unsupported",
                requested_value=None,
                effective_value=None,
                message=f"当前方案无法编译：{issue.message}",
            )
            for issue in validation.hard_errors
        ]
        return CapabilityCheck(
            overall_status="unsupported", can_confirm=False, checked_at=checked_at, items=items
        )

    items: list[CapabilityItem] = []
    if plan.trial_budget == "deep":
        items.append(CapabilityItem(
            field="search_budget",
            label="搜索预算",
            status="unsupported",
            requested_value="Deep",
            effective_value=None,
            message="当前执行引擎尚未开放 Deep 搜索预算，请选择 Quick 或 Standard。",
        ))

    try:
        compiled = compile_plan(plan, validation)
    except PlanCompilationError as exc:
        items.append(CapabilityItem(
            field="compiler",
            label="执行编译",
            status="unsupported",
            requested_value=None,
            effective_value=None,
            message=f"当前方案无法生成可执行配置：{exc}",
        ))
    else:
        feedback = compiled.feedback
        validation_adjustments = feedback.validation_adjustments
        if validation_adjustments:
            first = validation_adjustments[0]
            items.append(CapabilityItem(
                field="validation",
                label="验证方式",
                status="adjusted",
                requested_value=plan.validation.strategy,
                effective_value=compiled.config.validation.strategy,
                message=(f"原因：{first.reason}；影响：实际数据划分与方案设计不一致，可能改变评估语义；"
                         "建议：返回实验设计选择受支持策略；涉及分组隔离时不得继续确认。"),
            ))
        else:
            items.append(CapabilityItem(
                field="validation",
                label="验证方式",
                status="supported",
                requested_value=plan.validation.strategy,
                effective_value=compiled.config.validation.strategy,
                message="当前执行引擎可以按方案执行该验证策略。",
            ))

        executed_ids = [model.id for model in feedback.executed_models]
        requested_ids = [model.id for model in feedback.recommended_models]
        if feedback.filtered_models:
            details = "；".join(f"{item.display_name}：{item.reason}" for item in feedback.filtered_models)
            items.append(CapabilityItem(
                field="models",
                label="模型范围",
                status="adjusted",
                requested_value=requested_ids,
                effective_value=executed_ids,
                message=f"原因：{details}；影响：实际比较范围缩小；建议：确认剩余模型满足实验目的，或返回调整模型范围。",
            ))
        else:
            items.append(CapabilityItem(
                field="models",
                label="模型范围",
                status="supported",
                requested_value=requested_ids,
                effective_value=executed_ids,
                message="方案中的模型均可由当前执行引擎训练。",
            ))

        if plan.trial_budget != "deep":
            trial_count = sum(len(iter_param_grid(model.id, plan.task.task_type, plan.trial_budget)) for model in feedback.executed_models)
            folds = plan.validation.folds or 5
            items.append(CapabilityItem(
                field="search_budget",
                label="搜索预算",
                status="supported",
                requested_value=plan.trial_budget,
                effective_value=compiled.config.search_space.budget,
                message=(f"{len(feedback.executed_models)}个模型，预计{trial_count}组参数，"
                         f"{folds}折验证，约{trial_count * folds}次模型训练。"),
            ))

    statuses = {item.status for item in items}
    overall = "unsupported" if "unsupported" in statuses else "adjusted" if "adjusted" in statuses else "supported"
    return CapabilityCheck(
        overall_status=overall,
        can_confirm=overall != "unsupported",
        checked_at=checked_at,
        items=items,
    )


class ConfirmedPlanStore:
    """Plan lifecycle service backed by atomic, restart-safe persistence."""

    def __init__(self, persistence: PersistentConfirmedPlanStore = None) -> None:
        self.persistence = persistence or PersistentConfirmedPlanStore()

    def register_preview(
        self,
        preview: PlanPreviewV2,
        request: PlanPreviewV2Request,
        constraints: ResolvedExperimentConstraints,
    ) -> PlanPreviewV2:
        plan_id = request.plan_id or f"plan_{uuid4().hex}"
        try:
            latest = self.persistence.get_latest(plan_id)
        except ValueError as exc:
            raise PlanConfirmationError("PLAN_ID_INVALID", "实验方案标识格式不正确。", 400) from exc
        if latest is None and request.plan_id is not None:
            raise PlanConfirmationError("PLAN_NOT_FOUND", "指定的实验方案不存在。", 404)
        if latest is not None:
            if request.previous_revision != latest.revision:
                raise PlanConfirmationError(
                    "PLAN_REVISION_CONFLICT",
                    "实验方案已被更新，请刷新后基于最新版本重新生成。",
                )
            self.persistence.update_status(plan_id, latest.revision, "stale")

        revision = (latest.revision if latest else 0) + 1
        capability = check_execution_capability(preview.plan)
        registered = preview.model_copy(update={
            "plan_id": plan_id,
            "revision": revision,
            "status": "draft",
            "capability_check": capability,
        })
        self.persistence.save(PersistedPlanRecord(
            plan_id=plan_id,
            revision=revision,
            status="draft",
            preview=registered,
            experiment_control=request.control,
            field_decisions=registered.decisions,
            constraints=constraints,
            updated_at=datetime.now(timezone.utc),
            review_completed_at=request.review.reviewed_at,
            plan_generated_at=datetime.now(timezone.utc),
        ))
        return registered

    def confirm(self, plan_id: str, request: PlanConfirmRequest) -> ConfirmedPlan:
        record = self._get_record(plan_id, request.revision)
        latest = self.persistence.get_latest(plan_id)
        if latest is None or request.revision != latest.revision or record.status == "stale":
            raise PlanConfirmationError("PLAN_STALE", "该实验方案已失效，请确认最新版本。")
        if record.status == "expired":
            raise PlanConfirmationError("PLAN_EXPIRED", "该实验方案已过期，请重新生成。")
        if record.status not in {"draft", "confirmed"}:
            raise PlanConfirmationError("PLAN_STATUS_INVALID", "当前方案状态不允许再次确认。")

        constraint_result = validate_plan_constraints(record.preview.plan, record.constraints)
        if not constraint_result.valid:
            raise PlanConfirmationError(
                "PLAN_CONSTRAINT_VIOLATION",
                "实验方案未通过字段权限校验，不能确认。",
                422,
            )
        capability = check_execution_capability(record.preview.plan)
        if not capability.can_confirm:
            raise PlanConfirmationError(
                "PLAN_CAPABILITY_UNSUPPORTED",
                "实验方案包含当前执行引擎无法支持的配置。",
                422,
            )

        confirmed_at = record.confirmed_at or datetime.now(timezone.utc)
        confirmed_by = record.confirmed_by or request.confirmed_by
        confirmed_preview = record.preview.model_copy(update={
            "status": "confirmed",
            "capability_check": capability,
        })
        saved = self.persistence.save(record.model_copy(update={
            "status": "confirmed",
            "preview": confirmed_preview,
            "confirmed_at": confirmed_at,
            "confirmed_by": confirmed_by,
            "updated_at": datetime.now(timezone.utc),
        }))
        confirmed = saved.to_confirmed_plan()
        if confirmed is None:
            raise PlanConfirmationError("PLAN_PERSISTENCE_INVALID", "确认方案持久化失败。", 500)
        return confirmed

    def get_latest(self, plan_id: str) -> PlanStateResponse:
        try:
            record = self.persistence.get_latest(plan_id)
        except ValueError as exc:
            raise PlanConfirmationError("PLAN_ID_INVALID", "实验方案标识格式不正确。", 400) from exc
        if record is None:
            raise PlanConfirmationError("PLAN_NOT_FOUND", "指定的实验方案不存在。", 404)
        return PlanStateResponse(
            plan_id=plan_id,
            revision=record.revision,
            status=record.status,
            preview=record.preview,
            confirmed_plan=record.to_confirmed_plan(),
        )

    def get(self, plan_id: str, revision: int) -> PersistedPlanRecord:
        return self._get_record(plan_id, revision)

    def get_latest_record(self, plan_id: str) -> PersistedPlanRecord:
        try:
            record = self.persistence.get_latest(plan_id)
        except ValueError as exc:
            raise PlanConfirmationError("PLAN_ID_INVALID", "实验方案标识格式不正确。", 400) from exc
        if record is None:
            raise PlanConfirmationError("PLAN_NOT_FOUND", "指定的实验方案不存在。", 404)
        return record

    def update_status(self, plan_id: str, revision: int, status) -> PersistedPlanRecord:
        try:
            return self.persistence.update_status(plan_id, revision, status)
        except KeyError as exc:
            raise PlanConfirmationError("PLAN_REVISION_NOT_FOUND", "指定的实验方案版本不存在。", 404) from exc

    def transition_status(self, plan_id: str, revision: int, expected_status, status) -> PersistedPlanRecord:
        try:
            return self.persistence.update_status(plan_id, revision, status, expected_status=expected_status)
        except KeyError as exc:
            raise PlanConfirmationError("PLAN_REVISION_NOT_FOUND", "指定的实验方案版本不存在。", 404) from exc
        except RuntimeError as exc:
            raise PlanConfirmationError("PLAN_STATUS_CONFLICT", "实验方案状态已变化，请刷新后重试。", 409) from exc

    def expire(self, plan_id: str, revision: int) -> None:
        """Expire a revision when a future retention policy decides it is no longer usable."""
        self.update_status(plan_id, revision, "expired")

    def clear(self) -> None:
        self.persistence.clear()

    def _get_record(self, plan_id: str, revision: int) -> PersistedPlanRecord:
        try:
            record = self.persistence.get(plan_id, revision)
        except ValueError as exc:
            raise PlanConfirmationError("PLAN_ID_INVALID", "实验方案标识格式不正确。", 400) from exc
        if record is None:
            if self.persistence.get_latest(plan_id) is None:
                raise PlanConfirmationError("PLAN_NOT_FOUND", "指定的实验方案不存在。", 404)
            raise PlanConfirmationError("PLAN_REVISION_NOT_FOUND", "指定的实验方案版本不存在。", 404)
        return record


confirmed_plan_store = ConfirmedPlanStore()
