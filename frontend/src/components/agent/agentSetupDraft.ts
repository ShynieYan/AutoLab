import type {
  ConfirmedSetupPlan,
  AgentOptimizationDraft,
} from "../../types/setupV2";
import { allowedActionsForFields } from "./agentPresentation.ts";

export const AGENT_BUDGET_LIMITS = {
  maxRounds: 3,
  maxTotalTrials: 100,
  minValue: 1,
} as const;

export function validateAgentDraft(draft: AgentOptimizationDraft): string[] {
  const errors: string[] = [];
  if (
    !Number.isInteger(draft.maxRounds) ||
    draft.maxRounds < 1 ||
    draft.maxRounds > AGENT_BUDGET_LIMITS.maxRounds
  )
    errors.push("最大优化轮次必须为 1–3 的整数。");
  if (
    !Number.isInteger(draft.maxTotalTrials) ||
    draft.maxTotalTrials < 1 ||
    draft.maxTotalTrials > AGENT_BUDGET_LIMITS.maxTotalTrials
  )
    errors.push("最大试验次数必须为 1–100 的整数。");
  if (!Number.isFinite(draft.maxRuntimeMinutes) || draft.maxRuntimeMinutes < 1)
    errors.push("最大运行时间必须大于或等于 1 分钟。");
  return errors;
}

export function buildAgentSessionPayload(
  confirmed: ConfirmedSetupPlan,
  draft: AgentOptimizationDraft,
) {
  const metric = confirmed.experiment_plan.metric.primary;
  const direction = ["rmse", "mae", "mse"].includes(metric)
    ? "minimize"
    : "maximize";
  const objectives: Array<Record<string, unknown>> = [
    {
      objective_id: "primary",
      metric,
      operator:
        draft.targetValue === null
          ? direction
          : direction === "maximize"
            ? ">="
            : "<=",
      target_value: draft.targetValue,
      priority: "primary",
      tolerance: 0.005,
      aggregation: "mean",
      reason: "在已确认评价指标上优化模型性能",
    },
  ];
  return {
    confirmed_plan_id: confirmed.plan_id,
    approval_policy: "boundary_only",
    permission_envelope: {
      mutable_fields: draft.mutableFields,
      locked_fields: [
        "dataset",
        "target",
        "group",
        "metric",
        "validation",
        "features",
        "resource_constraints",
      ],
      allowed_actions: allowedActionsForFields(draft.mutableFields),
      reauthorization_actions: [
        "change_metric",
        "change_validation",
        "increase_session_budget",
      ],
      prohibited_actions: [
        "change_target",
        "modify_label",
        "modify_raw_data",
        "bypass_group_validation",
        "deploy_model",
      ],
    },
    budget: {
      max_rounds: draft.maxRounds,
      max_total_trials: draft.maxTotalTrials,
      max_runtime_minutes: draft.maxRuntimeMinutes,
      max_consecutive_failures: 2,
    },
    goal: {
      schema_version: "1.0",
      revision: 1,
      status: "frozen",
      research_purpose:
        draft.template === "deployment"
          ? "deployment_optimization"
          : "performance_optimization",
      optimization_template: draft.template,
      dataset_ref: {
        dataset_id: confirmed.dataset_id,
        dataset_version: "current",
        target: confirmed.experiment_plan.target_column,
        group: confirmed.experiment_plan.group_column || null,
      },
      objectives,
      constraints: [
        ...(draft.considerStability
          ? [
              {
                constraint_id: "cv-stability",
                type: "risk",
                field: "cv_std_worsening",
                operator: "<=",
                value: 0.02,
                hard: true,
              },
            ]
          : []),
        ...(draft.considerModelSize &&
        confirmed.experiment_plan.resource_constraints?.flash_limit_enabled
          ? [
              {
                constraint_id: "model-size",
                type: "resource",
                field: "flash_constraint",
                operator: "==",
                value: "satisfied",
                hard: true,
              },
            ]
          : []),
      ],
      minimum_primary_delta: 0.005,
      created_by: "user",
    },
  };
}
