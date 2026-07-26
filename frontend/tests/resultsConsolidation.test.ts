import assert from "node:assert/strict";
import test from "node:test";
import { readFileSync } from "node:fs";

const results = readFileSync(new URL("../src/pages/ExperimentResultPage.tsx", import.meta.url), "utf8");
const settings = readFileSync(new URL("../src/pages/FeatureExperimentPage.tsx", import.meta.url), "utf8");
const plan = readFileSync(new URL("../src/pages/AgentPlanPage.tsx", import.meta.url), "utf8");

test("Results Phase 1 提供结论、评估、交付和复现审计", () => {
  for (const text of ["简版实验口径", "实验报告", "模型交付包", "部署验证", "部署代码 Preview", "复现证据状态", "高级证据"]) {
    assert.match(results, new RegExp(text));
  }
  assert.doesNotMatch(results, /activeTab === "实验设计"/);
  assert.doesNotMatch(results, /activeTab === "运行审计"/);
});

test("模型评估不再承载交付操作", () => {
  const evaluation = results.slice(results.indexOf("function EvaluationTab"), results.indexOf("function NoEvaluation"));
  assert.doesNotMatch(evaluation, /createModelExport|createDeploymentValidation|创建模型交付包|运行部署就绪检查/);
  assert.match(evaluation, /请前往“实验交付”/);
});

test("设置和详细方案都展示运行后锁定提示与替代路径", () => {
  assert.match(settings, /experimentLockedMessage/);
  assert.match(settings, /readOnly=\{isReadOnly\}/);
  assert.match(plan, /方案已锁定为只读/);
  assert.match(plan, /基于当前方案创建新实验/);
});
