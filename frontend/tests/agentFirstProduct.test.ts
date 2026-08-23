import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

const setup = readFileSync(new URL("../src/components/setup/ExperimentSettingsPanel.tsx", import.meta.url), "utf8");
const run = readFileSync(new URL("../src/components/run/AgentRunWorkspace.tsx", import.meta.url), "utf8");

test("新建任务默认展示自动优化目标并将单次运行收纳到专家入口", () => {
  assert.match(setup, /自动优化目标/);
  assert.match(setup, /自动优化任务（推荐）/);
  assert.match(setup, /专家 \/ 调试：执行方式/);
  assert.match(setup, /仅运行一次/);
  assert.match(setup, /标准 · 3 轮 \/ 100 Trial/);
});

test("Run 页面承载六步自动执行流程和多轮可解释日志", () => {
  for (const label of ["数据预处理", "特征工程", "模型训练", "结果评估", "自动优化", "代码生成"]) assert.match(run, new RegExp(label));
  assert.match(run, /Agent 多轮迭代日志/);
  assert.match(run, /Baseline/);
  assert.match(run, /Optimization/);
  assert.match(run, /是否达到目标/);
  assert.match(run, /为什么改、改了什么、结果是否变好/);
  assert.match(run, /高级运行证据/);
  assert.match(run, /Agent 决策记录/);
});

test("自动优化完成后只保留结果页主入口", () => {
  assert.match(run, /className="run-final-actions"/);
  assert.match(run, /查看实验结果/);
  for (const label of ["详细报告", "模型交付包与 Python 代码", "C/C++ 代码 Preview", "部署验证"]) {
    assert.ok(!run.includes(label), `Run 不应平铺交付入口：${label}`);
  }
});

test("Run 首屏聚合运行摘要并渐进披露历史与技术证据", () => {
  for (const label of ["运行状态摘要", "当前 Round", "已用 Trial", "运行耗时", "当前最佳模型", "当前最佳指标", "是否达标"]) {
    assert.ok(run.includes(label), `Run 首屏缺少：${label}`);
  }
  assert.match(run, /open=\{expandedRoundIds\.has\(round\.round_id\)\}/);
  assert.match(run, /<summary>本轮高级运行证据<\/summary>/);
  assert.match(run, /<summary>高级运行证据<\/summary>/);
  assert.match(run, /训练日志 \/ 技术日志/);
  assert.match(run, /<h2>预算与技术信息<\/h2>/);
});

test("Run 默认显示模式和最近轮 DeepSeek 摘要但折叠技术细节", () => {
  const modeIndex = run.indexOf('className="agent-mode-strip"');
  const evidenceIndex = run.indexOf(
    'className="studio-panel agent-technical-details agent-evidence-hub"',
  );
  assert.ok(modeIndex >= 0 && modeIndex < evidenceIndex);
  for (const label of [
    "当前优化模式：",
    "Provider / Model：",
    "是否调用 DeepSeek",
    "是否被 Agent 采纳",
    "最终采用",
    "未采纳原因",
  ]) {
    assert.ok(run.includes(label), `Run 默认摘要缺少：${label}`);
  }
  assert.match(run, /<summary>本轮高级运行证据<\/summary>/);
  assert.match(run, /<summary>DeepSeek 技术证据<\/summary>/);
});

test("Agent V2-1 在 Round 日志展示可审计模型参数 Plan Delta", () => {
  for (const label of ["Plan Delta", "模型：", "参数：", "调整前：", "调整后：", "预计 Trial 变化：", "Validator 通过", "Compiler 通过，已在本轮真实 Run 生效", "参数空间能力："]) assert.ok(run.includes(label), `缺少参数 Delta 信息：${label}`);
});
