import assert from "node:assert/strict";
import test from "node:test";

import { createSetupSession } from "../src/stores/setupSession.ts";
import { deserializeSetupSession, serializeSetupSession } from "../src/stores/setupSessionPersistence.ts";
import type { DatasetSummary } from "../src/types/p0.ts";

const dataset: DatasetSummary = {
  dataset_id: "dataset-1", filename: "data.csv", format: "csv", rows: 1, columns: 2,
  preview: [{ feature: 1, target: "yes" }], column_summaries: [], target_candidates: ["target"], group_candidates: []
};

test("Setup V2状态可序列化恢复且不持久化原始数据预览", () => {
  const session = { ...createSetupSession(dataset, null), planId: "plan-1", planRevision: 3, planStatus: "draft" as const };
  const restored = deserializeSetupSession(serializeSetupSession(session));
  assert.equal(restored?.planId, "plan-1");
  assert.equal(restored?.planRevision, 3);
  assert.deepEqual(restored?.dataset.preview, []);
});

test("损坏的浏览器状态安全降级为空", () => {
  assert.equal(deserializeSetupSession("not-json"), null);
  assert.equal(deserializeSetupSession("{}"), null);
});

test("Run标识和执行状态随Setup会话恢复", () => {
  const session = { ...createSetupSession(dataset, null), runId: "run-1", executionStatus: "running" as const };
  const restored = deserializeSetupSession(serializeSetupSession(session));
  assert.equal(restored?.runId, "run-1");
  assert.equal(restored?.executionStatus, "running");
});

test("执行模式与自主优化草稿可随Setup会话恢复", () => {
  const session = createSetupSession(dataset, null);
  session.executionMode = "agent_optimization";
  session.agentOptimizationDraft = { ...session.agentOptimizationDraft, targetValue: .9, maxRounds: 2, authorizationConfirmed: true };
  const restored = deserializeSetupSession(serializeSetupSession(session));
  assert.equal(restored?.executionMode, "agent_optimization");
  assert.equal(restored?.agentOptimizationDraft.targetValue, .9);
  assert.equal(restored?.agentOptimizationDraft.authorizationConfirmed, true);
});
