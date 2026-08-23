import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

const plan = readFileSync(
  new URL("../src/components/setup/PlanProposalPanel.tsx", import.meta.url),
  "utf8",
);
const planPage = readFileSync(
  new URL("../src/pages/AgentPlanPage.tsx", import.meta.url),
  "utf8",
);
const run = readFileSync(
  new URL("../src/components/run/AgentRunWorkspace.tsx", import.meta.url),
  "utf8",
);
const results = readFileSync(
  new URL("../src/pages/ExperimentResultPage.tsx", import.meta.url),
  "utf8",
);
const evaluation = readFileSync(
  new URL("../src/components/results/ModelEvaluationPanel.tsx", import.meta.url),
  "utf8",
);
const home = readFileSync(new URL("../src/pages/HomePage.tsx", import.meta.url), "utf8");
const setup = readFileSync(new URL("../src/pages/FeatureExperimentPage.tsx", import.meta.url), "utf8");
const history = readFileSync(new URL("../src/pages/ExperimentHistoryPage.tsx", import.meta.url), "utf8");
const settings = readFileSync(new URL("../src/pages/SettingsPage.tsx", import.meta.url), "utf8");
const styles = [
  "../src/styles.css",
  "../src/styles/acceptance-polish.css",
  "../src/styles/core-console.css",
].map((path) => readFileSync(new URL(path, import.meta.url), "utf8")).join("\n");

test("全部核心页面复用工程控制台展示层且首页保留独立入口层级", () => {
  for (const [name, source] of [
    ["实验设计", setup],
    ["详细方案", planPage],
    ["运行", run],
    ["结果", results],
    ["实验中心", history],
    ["设置", settings],
  ] as const) {
    assert.match(source, /core-console-page/, `${name} 未接入核心页面展示层`);
  }
  assert.match(home, /core-console-home/);
  assert.match(settings, /page-stack studio-page settings-page core-console-page/);
  assert.match(styles, /\.core-console-page \{[\s\S]*gap: 20px/);
  assert.match(styles, /\.core-console-page > :is\(\.studio-page-header, \.page-header\) \{[\s\S]*display: grid[\s\S]*gap: 7px/);
  assert.match(styles, /\.core-console-page > :is\(\.history-page-header, \.experiment-detail-header\) \{[\s\S]*display: flex/);
  assert.match(styles, /\.core-console-page \.studio-panel \{[\s\S]*border-radius: var\(--ux-radius\)/);
  assert.match(styles, /\.settings-page > \.page-header \{[\s\S]*background: transparent/);
});

test("详细方案首屏摘要包含执行所需核心信息且高级来源默认折叠", () => {
  for (const label of ["目标变量", "分组字段", "主指标", "验证方式", "模型范围", "预算摘要"]) {
    assert.ok(plan.includes(label), `详细方案缺少摘要字段：${label}`);
  }
  assert.match(plan, /可执行/);
  assert.match(plan, /<details className="studio-panel plan-report-section plan-evidence-disclosure">/);
  assert.doesNotMatch(plan, /plan-evidence-disclosure" open/);
});

test("详细方案使用唯一主确认按钮和轻量不可变快照说明", () => {
  assert.doesNotMatch(plan, /confirmation-note/);
  assert.doesNotMatch(plan, />确认生成不可变实验方案</);
  assert.match(plan, /className="confirmation-inline-note"/);
  assert.match(plan, /点击确认后，将生成不可变方案快照；本阶段不会启动训练/);
  assert.match(plan, /需要重新生成并确认新方案/);
  assert.match(plan, /返回修改设置/);
  assert.equal((plan.match(/"确认实验方案"/g) ?? []).length, 1);
  assert.match(plan, /disabled=\{!canConfirm \|\| confirming\}/);
  assert.match(plan, /onClick=\{onConfirm\}/);
});

test("详细方案与 Run 复用同一优化模式信息条且摘要网格保持平面", () => {
  assert.match(planPage, /className="agent-mode-strip plan-mode-strip"/);
  assert.match(run, /className="agent-mode-strip"/);
  assert.match(planPage, /当前优化模式：/);
  assert.match(planPage, /运行过程中调用 DeepSeek 生成候选建议/);
  assert.match(planPage, /Provider \/ Model：/);
  assert.match(styles, /\.agent-mode-strip \{[\s\S]*border: 1px solid[\s\S]*background:/);
  assert.match(styles, /\.agent-mode-strip p,[\s\S]*\.agent-mode-strip small \{[\s\S]*font-size: 13px/);
  assert.match(styles, /\.plan-summary-panel \.plan-summary-list > div,[\s\S]*box-shadow: none/);
  assert.match(styles, /\.plan-summary-panel \.plan-summary-list > div:nth-child\(n\)[\s\S]*background: #fff/);
  assert.match(styles, /\.plan-summary-panel \.plan-summary-list dd \{[\s\S]*overflow-wrap: anywhere/);
});

test("实验设计与详细方案复用一致的页面和字段字体层级", () => {
  assert.match(
    styles,
    /\.setup-v2-page \.studio-page-header h1,[\s\S]*\.plan-studio-page \.studio-page-header h1/,
  );
  assert.match(
    styles,
    /\.setup-v2-page \.studio-section-heading h2,[\s\S]*\.plan-studio-page \.studio-section-heading h2/,
  );
  assert.match(styles, /\.setup-v2-page \.settings-section-description \{[\s\S]*font-size: 13px/);
  assert.match(styles, /\.plan-summary-panel \.plan-summary-list dt \{[\s\S]*font-size: 13px/);
  assert.match(styles, /\.plan-summary-panel \.plan-summary-list dd \{[\s\S]*font-size: 14px/);
});

test("Run 保留 DeepSeek 审计字段并统一折叠为高级证据", () => {
  for (const label of ["是否调用 DeepSeek", "是否生成建议", "安全检查", "是否被 Agent 自动采纳", "最终采用"]) {
    assert.ok(run.includes(label), `Run 缺少 DeepSeek 摘要：${label}`);
  }
  assert.match(run, /<details className="llm-guidance-details compact-disclosure">/);
  assert.doesNotMatch(run, /llm-guidance-details compact-disclosure" open/);
  assert.match(run, /<details className="round-advanced-evidence compact-disclosure">/);
  assert.match(run, /<details className="studio-panel agent-technical-details agent-evidence-hub">/);
  assert.match(run, /Proposal ID/);
  assert.match(run, /查看实验结果/);
});

test("Results 保持四个 Tab 和工程化结果文案", () => {
  const resultOverview = readFileSync(new URL("../src/components/results/ResultOverview.tsx", import.meta.url), "utf8");
  for (const tab of ["实验结论", "模型评估", "实验交付", "运行记录与审计"]) {
    assert.ok(results.includes(tab), `Results 缺少 Tab：${tab}`);
  }
  for (const label of ["结果摘要", "主指标最佳模型", "目标达成情况"]) {
    assert.ok(`${results}\n${resultOverview}`.includes(label), `Results 缺少结果文案：${label}`);
  }
  assert.doesNotMatch(results, /AI 下一步建议|智能结论|生成 LLM 建议/);
});

test("模型评估和审计高级内容保持默认折叠", () => {
  assert.match(results, /open=\{isBest\}/);
  assert.match(results, /className="audit-raw-logs"/);
  assert.match(evaluation, /<details className="evaluation-data-table">[\s\S]*<summary>查看混淆矩阵原始数据<\/summary>/);
  assert.match(styles, /\.model-detail-disclosure,[\s\S]*\.audit-raw-logs,[\s\S]*\.evaluation-data-table/);
  assert.match(styles, /> summary::marker \{[\s\S]*display: none/);
});
