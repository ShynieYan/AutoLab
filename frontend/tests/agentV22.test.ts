import assert from "node:assert/strict";
import test from "node:test";
import fs from "node:fs";
import { agentActionLabel, allowedActionsForFields } from "../src/components/agent/agentPresentation.ts";

const workspace = fs.readFileSync(new URL("../src/components/run/AgentRunWorkspace.tsx", import.meta.url), "utf8");

test("Agent V2-2 exposes the authorized allocation action", () => {
  assert.equal(agentActionLabel("allocate_model_trials"), "动态分配模型 Trial");
  assert.ok(allowedActionsForFields(["trial_allocation"]).includes("allocate_model_trials"));
});

test("Run workspace explains model Trial allocations", () => {
  for (const label of [
    "Trial 分配", "上一轮：", "配额：", "分配原因：",
    "预计本轮分配：", "分配前剩余预算：", "已在本轮真实 Run 生效",
  ]) assert.ok(workspace.includes(label), `missing allocation label: ${label}`);
});
