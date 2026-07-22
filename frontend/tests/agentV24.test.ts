import assert from "node:assert/strict";
import test from "node:test";
import fs from "node:fs";
import { agentActionLabel, allowedActionsForFields } from "../src/components/agent/agentPresentation.ts";

const workspace = fs.readFileSync(new URL("../src/components/run/AgentRunWorkspace.tsx", import.meta.url), "utf8");
const settings = fs.readFileSync(new URL("../src/components/setup/ExperimentSettingsPanel.tsx", import.meta.url), "utf8");

test("少数类专项动作具有独立授权和中文名称", () => {
  const actions = allowedActionsForFields(["class_imbalance"]);
  assert.ok(actions.includes("set_class_weight_policy"));
  assert.ok(actions.includes("tune_decision_threshold"));
  assert.equal(agentActionLabel("set_class_weight_policy"), "启用类别权重策略");
  assert.equal(agentActionLabel("tune_decision_threshold"), "调整分类决策阈值");
  assert.ok(settings.includes("少数类与类别不平衡策略"));
});

test("Run 页面展示少数类 Delta、权衡和真实生效状态", () => {
  for (const label of [
    "少数类优化", "目标类别：", "触发原因：", "Recall：", "Precision：",
    "主指标变化：", "风险说明：", "risk_notice",
    "已在本轮真实 Run 生效", "imbalanceLimitation",
  ]) assert.ok(workspace.includes(label), `missing minority optimization label: ${label}`);
});
