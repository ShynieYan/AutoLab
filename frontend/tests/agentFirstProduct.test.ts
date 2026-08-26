import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

const setup = readFileSync(new URL("../src/components/setup/ExperimentSettingsPanel.tsx", import.meta.url), "utf8");
const run = readFileSync(new URL("../src/components/run/AgentRunWorkspace.tsx", import.meta.url), "utf8");
const presentation = readFileSync(new URL("../src/components/run/agentRunPresentation.ts", import.meta.url), "utf8");

test("新建任务默认展示自动优化目标并将单次运行收纳到专家入口", () => {
  assert.match(setup, /自动优化目标/);
  assert.match(setup, /自动优化任务（推荐）/);
  assert.match(setup, /专家 \/ 调试：执行方式/);
  assert.match(setup, /仅运行一次/);
  assert.match(setup, /标准 · 3 轮 \/ 100 Trial/);
});

test("Run 页面承载六步自动执行流程和多轮可解释日志", () => {
  for (const label of ["数据准备", "特征处理", "模型训练", "结果评估", "自动优化", "交付准备"]) assert.match(presentation, new RegExp(label));
  assert.match(run, /Agent 优化迭代记录/);
  assert.match(run, /Baseline/);
  assert.match(run, /Optimization/);
  for (const label of ["优化动作", "候选结果", "指标变化", "轮次决策", "后续决策", "决策来源"]) assert.match(run, new RegExp(label));
  assert.match(run, /高级运行证据/);
  assert.match(run, /Agent 决策链/);
});

test("自动优化完成后只保留结果页主入口", () => {
  assert.match(run, /className="studio-panel run-completion-action"/);
  assert.match(run, /查看实验结果/);
  for (const label of ["详细报告", "模型交付包与 Python 代码", "C/C++ 代码 Preview", "部署验证"]) {
    assert.ok(!run.includes(label), `Run 不应平铺交付入口：${label}`);
  }
});

test("Run 首屏聚合运行摘要并渐进披露历史与技术证据", () => {
  for (const label of ["运行概览", "当前最优候选", "主要指标", "优化进度", "试验用量", "运行耗时"]) {
    assert.ok(run.includes(label), `Run 首屏缺少：${label}`);
  }
  assert.match(run, /open=\{expandedRoundIds\.has\(round\.round_id\)\}/);
  assert.match(run, /<summary>高级运行证据<\/summary>/);
  for (const label of ["原始训练日志", "Agent 决策链", "运行环境与预算"]) assert.match(run, new RegExp(label));
});

test("Run 弱化展示模式并将 DeepSeek 技术证据统一折叠", () => {
  const modeIndex = run.indexOf('className="agent-mode-context"');
  const evidenceIndex = run.indexOf(
    'className="studio-panel agent-technical-details agent-evidence-hub"',
  );
  assert.ok(modeIndex >= 0 && modeIndex < evidenceIndex);
  for (const label of [
    "优化模式",
    "Provider / Model：",
    "是否调用 DeepSeek",
    "是否被 Agent 自动采纳",
    "最终采用",
    "未采纳或回退原因",
  ]) {
    assert.ok(run.includes(label.replace("：", "")), `Run 缺少审计字段：${label}`);
  }
  assert.equal((run.match(/<details className="agent-evidence-disclosure">/g) ?? []).length, 3);
  assert.doesNotMatch(run, /agent-evidence-disclosure" open/);
});

test("Agent V2-1 在 Round 日志展示可审计模型参数 Plan Delta", () => {
  for (const label of ["Plan Delta", "模型：", "参数：", "调整前：", "调整后：", "预计 Trial 变化：", "Validator 通过", "Compiler 通过，已在本轮真实 Run 生效", "参数空间能力："]) assert.ok(run.includes(label), `缺少参数 Delta 信息：${label}`);
});
