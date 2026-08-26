from datetime import datetime, timezone
from pathlib import Path
from typing import List, Optional, Tuple
from uuid import uuid4

import pandas as pd
from sklearn.model_selection import GroupKFold
from app.dataset.loader import load_dataset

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


PLAN_LOCKED_MESSAGE = "当前实验已进入运行阶段，已确认方案不可修改。请基于当前实验创建新的实验草案。"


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
    logo_fold_count = None
    if plan.validation.strategy == "leave_one_group_out":
        logo_items, logo_fold_count = _check_leave_one_group_out_dataset(plan)
        items.extend(logo_items)
    elif plan.validation.strategy in {"stratified_k_fold", "k_fold", "group_k_fold"}:
        items.extend(_check_five_fold_dataset(plan))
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
            folds = logo_fold_count or plan.validation.folds or 5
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


def _check_leave_one_group_out_dataset(plan) -> Tuple[List[CapabilityItem], Optional[int]]:
    group_column = plan.validation.group_column
    if not group_column:
        return [CapabilityItem(
            field="validation.group_column", label="分组字段", status="unsupported",
            requested_value=None, effective_value=None,
            message="Leave-One-Group-Out 需要选择 Group / Subject 字段。",
        )], None

    source_path = Path(plan.source_path) if plan.source_path else None
    if source_path is None or not source_path.is_file():
        return [CapabilityItem(
            field="validation.dataset", label="验证数据检查", status="unsupported",
            requested_value=str(source_path) if source_path else None, effective_value=None,
            message="无法读取数据文件，不能确认 Leave-One-Group-Out 是否可执行。",
        )], None
    try:
        frame = load_dataset(source_path)[[group_column, plan.target_column]]
    except (ValueError, OSError) as exc:
        return [CapabilityItem(
            field="validation.dataset", label="验证数据检查", status="unsupported",
            requested_value=group_column, effective_value=None,
            message=f"无法读取 Group / Target 字段，不能执行 Leave-One-Group-Out：{exc}",
        )], None

    fold_count = int(frame[group_column].nunique(dropna=False))
    items: list[CapabilityItem] = []
    if fold_count < 2:
        items.append(CapabilityItem(
            field="validation.group_count", label="分组数量", status="unsupported",
            requested_value=fold_count, effective_value=fold_count,
            message="Leave-One-Group-Out 至少需要 2 个不同 Group。",
        ))
        return items, fold_count

    items.append(CapabilityItem(
        field="validation.fold_count", label="留一组交叉验证", status="supported",
        requested_value=fold_count, effective_value=fold_count,
        message=f"将执行 {fold_count} 个 Fold，每个 Group 依次作为验证集。",
    ))

    if plan.task.task_type == "classification":
        invalid_training = False
        single_class_validation = False
        groups = frame[group_column]
        for group in pd.unique(groups):
            held_out = groups.eq(group) if not pd.isna(group) else groups.isna()
            invalid_training |= frame.loc[~held_out, plan.target_column].nunique(dropna=False) < 2
            single_class_validation |= frame.loc[held_out, plan.target_column].nunique(dropna=False) < 2
        if invalid_training:
            items.append(CapabilityItem(
                field="validation.class_coverage", label="训练折类别检查", status="unsupported",
                requested_value=fold_count, effective_value=None,
                message="部分 Leave-One-Group-Out 训练折类别不足，无法训练分类模型。",
            ))
        if single_class_validation:
            items.append(CapabilityItem(
                field="validation.metric_coverage", label="验证折指标提示", status="adjusted",
                requested_value=fold_count, effective_value=fold_count,
                message="部分验证折只包含单一类别，AUC / PR 等指标可能不可用。",
            ))
    if fold_count > 30:
        items.append(CapabilityItem(
            field="validation.cost", label="验证成本提示", status="adjusted",
            requested_value=fold_count, effective_value=fold_count,
            message=f"Leave-One-Group-Out 将产生 {fold_count} 个 Fold，训练成本较高。",
        ))
    return items, fold_count


def _check_five_fold_dataset(plan) -> List[CapabilityItem]:
    source_path = Path(plan.source_path) if plan.source_path else None
    if source_path is None or not source_path.is_file():
        return []
    columns = [plan.target_column]
    if plan.validation.strategy == "group_k_fold" and plan.validation.group_column:
        columns.append(plan.validation.group_column)
    try:
        frame = load_dataset(source_path)[columns]
    except (ValueError, OSError) as exc:
        return [CapabilityItem(
            field="validation.dataset", label="五折验证数据检查", status="unsupported",
            requested_value=columns, effective_value=None, message=f"无法读取验证字段：{exc}",
        )]
    items: list[CapabilityItem] = []
    if len(frame) < 5:
        items.append(CapabilityItem(
            field="validation.sample_count", label="五折样本数", status="unsupported",
            requested_value=len(frame), effective_value=None, message="五折验证至少需要 5 条样本。",
        ))
    if plan.validation.strategy == "stratified_k_fold":
        minimum = int(frame[plan.target_column].value_counts(dropna=False).min())
        if minimum < 5:
            items.append(CapabilityItem(
                field="validation.class_count", label="类别样本数", status="unsupported",
                requested_value=minimum, effective_value=None,
                message="分层五折要求每个类别至少有 5 条样本。",
            ))
    if plan.validation.strategy == "group_k_fold":
        group_column = plan.validation.group_column
        if not group_column:
            return [CapabilityItem(
                field="validation.group_column", label="分组字段", status="unsupported",
                requested_value=None, effective_value=None, message="分组五折需要选择 Group 字段。",
            )]
        group_count = int(frame[group_column].nunique(dropna=False))
        if group_count < 5:
            items.append(CapabilityItem(
                field="validation.group_count", label="分组数量", status="unsupported",
                requested_value=group_count, effective_value=None,
                message="分组五折至少需要 5 个不同 Group。",
            ))
        elif plan.task.task_type == "classification":
            splitter = GroupKFold(n_splits=5)
            target = frame[plan.target_column]
            groups = frame[group_column]
            invalid = any(target.iloc[train].nunique(dropna=False) < 2 for train, _ in splitter.split(frame, target, groups))
            if invalid:
                items.append(CapabilityItem(
                    field="validation.class_coverage", label="训练折类别检查", status="unsupported",
                    requested_value=group_count, effective_value=None,
                    message="部分分组五折训练集只包含一个类别，无法训练分类模型。",
                ))
    if not items:
        items.append(CapabilityItem(
            field="validation.dataset", label="五折验证数据检查", status="supported",
            requested_value=5, effective_value=5, message="数据满足固定五折验证的前置条件。",
        ))
    return items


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
            if latest.status in {"running", "completed", "failed"}:
                raise PlanConfirmationError("PLAN_LOCKED_AFTER_RUN", PLAN_LOCKED_MESSAGE)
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
        if record.status in {"running", "completed", "failed"}:
            raise PlanConfirmationError("PLAN_LOCKED_AFTER_RUN", PLAN_LOCKED_MESSAGE)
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
        preview = record.preview
        if record.status == "draft":
            preview = preview.model_copy(update={
                "capability_check": check_execution_capability(preview.plan),
            })
        return PlanStateResponse(
            plan_id=plan_id,
            revision=record.revision,
            status=record.status,
            preview=preview,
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
