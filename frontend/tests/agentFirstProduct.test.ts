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
  assert.match(run, /距离目标/);
  assert.match(run, /为什么改、改了什么、结果是否变好/);
  assert.match(run, /高级运行证据：Agent 决策事件/);
});

test("自动优化完成后集中展示交付入口", () => {
  for (const label of ["模型对比与评估", "详细报告", "模型交付包与 Python 代码", "C/C++ 代码 Preview", "部署验证"]) assert.ok(run.includes(label), `缺少最终输出入口：${label}`);
});

test("Agent V2-1 在 Round 日志展示可审计模型参数 Plan Delta", () => {
  for (const label of ["Plan Delta", "模型：", "参数：", "调整前：", "调整后：", "预计 Trial 变化：", "Validator 通过", "Compiler 通过，已在本轮真实 Run 生效", "参数空间能力："]) assert.ok(run.includes(label), `缺少参数 Delta 信息：${label}`);
});
