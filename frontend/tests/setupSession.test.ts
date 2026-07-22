import assert from "node:assert/strict";
import test from "node:test";

import { createSetupSession, invalidatePlan, userDecision } from "../src/stores/setupSession.ts";
import type { AIReview } from "../src/types/setupV2.ts";
import type { DatasetSummary } from "../src/types/p0.ts";

const dataset: DatasetSummary = { dataset_id: "dataset-1", filename: "data.csv", format: "csv", rows: 10, columns: 2, preview: [], column_summaries: [], target_candidates: ["target"], group_candidates: [] };
const review = { dataset_id: "dataset-1" } as AIReview;

test("setupSession包含完整阶段状态且默认采用AI辅助设计", () => {
  const session = createSetupSession(dataset, review);
  assert.equal(session.dataset, dataset);
  assert.equal(session.aiReview, review);
  assert.equal(session.controlMode, "hybrid");
  assert.equal(session.executionMode, "agent_optimization");
  assert.equal(session.agentOptimizationDraft.strength, "standard");
  assert.equal(session.agentOptimizationDraft.maxTotalTrials, 100);
  assert.equal(session.agentOptimizationDraft.maxRounds, 3);
  assert.equal(session.agentOptimizationDraft.authorizationConfirmed, false);
  assert.equal(session.currentStage, "analysis");
  assert.equal(session.confirmationStatus, "draft");
  assert.deepEqual(session.fieldDecisions, {});
});

test("用户字段决策保存value/source/locked/reason", () => {
  assert.deepEqual(userDecision("target", "用户确认目标列。"), {
    value: "target",
    source: "user",
    locked: true,
    reason: "用户确认目标列。"
  });
});

test("字段修改使旧方案失效但保留历史revision", () => {
  const session = { ...createSetupSession(dataset, review), planId: "plan-1", planStatus: "confirmed" as const, confirmedPlanId: "plan-1", planPreview: {} as never, planRevision: 2, confirmationStatus: "ready" as const };
  const invalidated = invalidatePlan(session);
  assert.equal(invalidated.planPreview, null);
  assert.equal(invalidated.confirmationStatus, "draft");
  assert.equal(invalidated.planRevision, 2);
  assert.equal(invalidated.planStatus, "stale");
  assert.equal(invalidated.confirmedPlanId, null);
});
