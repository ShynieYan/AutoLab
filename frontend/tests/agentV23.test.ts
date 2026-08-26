import assert from "node:assert/strict";
import test from "node:test";
import fs from "node:fs";

const workspace = fs.readFileSync(new URL("../src/components/run/AgentRunWorkspace.tsx", import.meta.url), "utf8");
const settings = fs.readFileSync(new URL("../src/components/setup/ExperimentSettingsPanel.tsx", import.meta.url), "utf8");
const payload = fs.readFileSync(new URL("../src/components/agent/agentSetupDraft.ts", import.meta.url), "utf8");

test("普通用户默认只显示四种明确的优化目标模板", () => {
  for (const label of ["性能优先", "稳定性优先", "少数类优先", "部署优先"])
    assert.ok(settings.includes(label), `missing goal template: ${label}`);
  assert.doesNotMatch(settings, /\["custom", "自定义",/);
  assert.ok(payload.includes("optimization_template: draft.template"));
});

test("Run 页面展示四态 Guardrail 和多目标原因但不重复 Results 的 Pareto 摘要", () => {
  for (const label of [
    "多目标判断", "主目标", "少数类优先", "CV 波动", "Flash / 模型大小",
    "满足", "违反", "证据不足", "当前不支持", "不自动晋升",
    "部署友好候选", "不宣称为性能最佳",
  ]) assert.ok(workspace.includes(label), `missing multi-objective label: ${label}`);
  assert.doesNotMatch(workspace, /Pareto \/ 多候选摘要/);
});
