import assert from "node:assert/strict";
import test from "node:test";

import { buildAgentSessionPayload, validateAgentDraft } from "../src/components/agent/agentSetupDraft.ts";
import type { ConfirmedSetupPlan } from "../src/types/setupV2.ts";

test("实验设计中的自主优化草稿复用现有Agent协议", () => {
  const confirmed = {
    plan_id: "plan-1", dataset_id: "dataset-1",
    experiment_plan: { metric: { primary: "macro_f1" }, target_column: "target", group_column: null }
  } as ConfirmedSetupPlan;
  const payload = buildAgentSessionPayload(confirmed, {
    targetValue: .9, maxRounds: 2, maxTotalTrials: 20, maxRuntimeMinutes: 30,
    mutableFields: ["models", "search_space"], authorizationConfirmed: true
  });
  assert.equal(payload.confirmed_plan_id, "plan-1");
  assert.equal(payload.budget.max_rounds, 2);
  assert.deepEqual(payload.permission_envelope.locked_fields, ["dataset", "target", "group", "metric", "validation", "features", "resource_constraints"]);
  assert.equal("max_memory_kb" in payload.budget, false);
  assert.equal(payload.goal.objectives[0].target_value, .9);
});

test("自主优化预算在提交前与Agent协议约束保持一致", () => {
  const base = { targetValue: null, maxRounds: 3, maxTotalTrials: 100, maxRuntimeMinutes: 120, mutableFields: ["models"], authorizationConfirmed: true };
  assert.deepEqual(validateAgentDraft(base), []);
  assert.match(validateAgentDraft({ ...base, maxRounds: 5, maxTotalTrials: 300 }).join(" "), /1–3.*1–100/);
});

test("Flash 限制始终进入 Agent 硬约束且不依赖部署优先开关", () => {
  const confirmed = {
    plan_id: "plan-flash", dataset_id: "dataset-1",
    experiment_plan: {
      metric: { primary: "macro_f1" }, target_column: "target", group_column: null,
      resource_constraints: { flash_limit_enabled: true, flash_limit_kb: 512 },
    },
  } as ConfirmedSetupPlan;
  const payload = buildAgentSessionPayload(confirmed, {
    targetValue: null, maxRounds: 2, maxTotalTrials: 30, maxRuntimeMinutes: 30,
    mutableFields: ["models"], authorizationConfirmed: true, considerModelSize: false,
  });
  assert.ok(payload.goal.constraints.some((item) => item.field === "flash_constraint" && item.hard));
});
