import type { ExperimentRunStatus } from "../../types/p0";
import type { ConfirmedSetupPlan } from "../../types/setupV2";
import { metricLabel, searchBudgetLabel, validationLabel } from "../presentation/displayLabels.ts";

export function controlModeLabel(mode: ExperimentRunStatus["control_mode"] | undefined) {
  return mode === "ai_auto" ? "AI自动设计" : mode === "hybrid" ? "AI辅助设计" : mode === "expert" ? "专家配置" : "历史方案";
}

export function buildRunProvenance(plan: ConfirmedSetupPlan | null, status: ExperimentRunStatus) {
  const experimentPlan = plan?.experiment_plan;
  return {
    planId: status.plan_id ?? plan?.plan_id ?? null,
    revision: status.plan_revision ?? plan?.revision ?? null,
    controlMode: controlModeLabel(status.control_mode ?? plan?.experiment_control.mode),
    target: experimentPlan?.target_column ?? "-",
    metric: experimentPlan ? metricLabel(experimentPlan.metric.primary) : "-",
    validation: experimentPlan ? validationLabel(experimentPlan.validation.strategy) : "-",
    models: experimentPlan?.models.included.map((model) => model.display_name) ?? []
  };
}

export function buildExecutionPlan(plan: ConfirmedSetupPlan | null) {
  const experimentPlan = plan?.experiment_plan;
  const resources = experimentPlan?.resource_constraints;
  const limits: string[] = [];
  if (resources?.flash_limit_enabled && resources.flash_limit_kb) limits.push(`Flash ${resources.flash_limit_kb} KB`);
  if (resources?.ram_limit_enabled && resources.ram_limit_kb) limits.push(`RAM ${resources.ram_limit_kb} KB（当前版本未支持）`);
  return {
    available: Boolean(experimentPlan),
    modelCount: experimentPlan?.models.included.length ?? 0,
    validation: experimentPlan ? validationLabel(experimentPlan.validation.strategy) : "-",
    folds: experimentPlan?.validation.folds ?? null,
    searchBudget: experimentPlan ? searchBudgetLabel(experimentPlan.trial_budget) : "-",
    resourceLimit: limits.join("；") || "未设置设备部署约束",
    revision: plan?.revision ?? null
  };
}
