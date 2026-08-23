import assert from "node:assert/strict";
import test from "node:test";

import { buildExecutionPlan, buildRunProvenance, controlModeLabel } from "../src/components/run/runProvenance.ts";
import type { ExperimentRunStatus } from "../src/types/p0.ts";
import type { ConfirmedSetupPlan } from "../src/types/setupV2.ts";

const status: ExperimentRunStatus = {
  run_id: "run-1", experiment_id: "exp", status: "running", current_stage: "running", current_model: null,
  completed_models: [], failed_models: [], log_lines: [], plan_id: "plan-1", plan_revision: 3, control_mode: "hybrid"
};

test("Run来源卡片使用确认方案和后端追溯字段", () => {
  const plan = {
    plan_id: "plan-1", revision: 3,
    experiment_control: { mode: "hybrid" },
    experiment_plan: {
      target_column: "outcome", metric: { primary: "macro_f1" }, validation: { strategy: "group_k_fold" },
      models: { included: [{ display_name: "随机森林" }, { display_name: "逻辑回归" }] }
    }
  } as ConfirmedSetupPlan;
  const source = buildRunProvenance(plan, status);
  assert.equal(source.revision, 3);
  assert.equal(source.controlMode, "AutoLab 辅助设计");
  assert.equal(source.target, "outcome");
  assert.deepEqual(source.models, ["随机森林", "逻辑回归"]);
});

test("历史Run缺少确认方案时安全降级", () => {
  const source = buildRunProvenance(null, { ...status, plan_id: null, plan_revision: null, control_mode: null });
  assert.equal(source.planId, null);
  assert.equal(source.target, "-");
  assert.equal(controlModeLabel(null), "历史方案");
});

test("Run执行计划展示模型数、验证、预算、资源和版本", () => {
  const plan = {
    revision: 4,
    experiment_plan: {
      validation: { strategy: "stratified_k_fold", folds: 5 }, trial_budget: "standard",
      models: { included: [{ id: "rf" }, { id: "lr" }] },
      resource_constraints: { flash_limit_enabled: true, flash_limit_kb: 2048, ram_limit_enabled: false, ram_limit_kb: null }
    }
  } as ConfirmedSetupPlan;
  const execution = buildExecutionPlan(plan);
  assert.equal(execution.modelCount, 2);
  assert.equal(execution.folds, 5);
  assert.equal(execution.searchBudget, "标准");
  assert.equal(execution.resourceLimit, "Flash 2048 KB");
  assert.equal(execution.revision, 4);
});

test("产品只展示医疗设备 Flash 与未支持的 RAM 部署约束", () => {
  const plan = {
    revision: 5,
    experiment_plan: {
      validation: { strategy: "k_fold", folds: 5 }, trial_budget: "quick",
      models: { included: [{ id: "ridge" }] },
      resource_constraints: {
        flash_limit_enabled: true, flash_limit_kb: 512,
        ram_limit_enabled: true, ram_limit_kb: 4096
      }
    }
  } as ConfirmedSetupPlan;
  assert.equal(buildExecutionPlan(plan).resourceLimit, "Flash 512 KB；RAM 4096 KB（当前版本未支持）");
});
