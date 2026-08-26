import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

const run = readFileSync(new URL("../src/pages/ExperimentRunPage.tsx", import.meta.url), "utf8");
const agent = readFileSync(new URL("../src/components/run/AgentRunWorkspace.tsx", import.meta.url), "utf8");
const styles = readFileSync(new URL("../src/styles.css", import.meta.url), "utf8");

test("单次 Run 首屏聚合真实状态和完成结果", () => {
  for (const label of ["运行状态摘要", "运行耗时", "当前阶段", "当前模型", "已完成模型", "失败模型", "最佳模型", "最佳指标"]) {
    assert.ok(run.includes(label), `单次 Run 首屏缺少：${label}`);
  }
  assert.match(run, /className="studio-metric-strip single-run-summary-grid"/);
  assert.match(run, /completed \? <Metric label="最佳模型"/);
  assert.match(run, /completed \? <Metric label="最佳指标"/);
});

test("单次 Run 将方案、编译反馈和日志收纳到高级证据", () => {
  const evidence = run.slice(run.indexOf('className="studio-panel run-evidence-hub"'));
  assert.ok(evidence.startsWith('className="studio-panel run-evidence-hub"'));
  for (const label of ["高级运行证据", "方案与执行口径", "编译反馈", "原始日志"]) assert.ok(evidence.includes(label));
  assert.doesNotMatch(run, /<details className="studio-panel run-evidence-hub" open/);
  assert.equal((run.match(/查看实验结果/g) ?? []).length, 1);
});

test("单次 Run 状态降级复用统一反馈组件", () => {
  assert.match(run, /<FeedbackState tone="info" title="还没有启动实验"/);
  assert.match(run, /<FeedbackState tone="danger" title="实验运行失败"/);
  assert.match(run, /<FeedbackState tone="danger" title="运行状态暂时无法更新"/);
});

test("单次 Run 保持既有轮询与历史恢复调用", () => {
  assert.match(run, /window\.setInterval\(\(\) => void refresh\(\), 2000\)/);
  assert.match(run, /getExperimentDesignSnapshot\(historicalRunId\)/);
  assert.match(run, /getRunStatus\(historicalRunId\)/);
});

test("Run 响应式摘要和证据容器不会扩大页面宽度", () => {
  assert.match(styles, /\.single-run-summary-grid \{[\s\S]*repeat\(4, minmax\(0, 1fr\)\)/);
  assert.match(styles, /@media \(max-width: 1100px\) \{[\s\S]*\.single-run-summary-grid,[\s\S]*repeat\(2, minmax\(0, 1fr\)\)/);
  assert.match(styles, /@media \(max-width: 520px\) \{[\s\S]*\.single-run-summary-grid,[\s\S]*grid-template-columns: 1fr/);
  assert.match(styles, /\.run-evidence-content \{[\s\S]*min-width: 0/);
});

test("Agent Run 继续保留摘要、六阶段和默认折叠证据", () => {
  assert.match(agent, /className="studio-metric-strip agent-run-summary-grid"/);
  assert.equal((agent.match(/className=\{`agent-process-step/g) ?? []).length, 1);
  assert.match(agent, /<summary>高级运行证据<\/summary>/);
  assert.equal((agent.match(/<details className="agent-evidence-disclosure">/g) ?? []).length, 3);
  for (const label of ["原始训练日志", "Agent 决策链", "运行环境与预算"])
    assert.match(agent, new RegExp(label));
});
