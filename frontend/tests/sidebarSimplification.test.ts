import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

const sidebar = readFileSync(new URL("../src/components/ChatSidebar.tsx", import.meta.url), "utf8");
const settings = readFileSync(new URL("../src/pages/SettingsPage.tsx", import.meta.url), "utf8");
const history = readFileSync(new URL("../src/pages/ExperimentHistoryPage.tsx", import.meta.url), "utf8");
const resultsNavigation = readFileSync(new URL("../src/components/results/resultNavigation.ts", import.meta.url), "utf8");

test("新建任务直接进入结构化表格实验设计", () => {
  assert.match(sidebar, /新建自动优化任务/);
  assert.match(sidebar, /function startNew\(\)[\s\S]*workflowStore\.reset\(\);[\s\S]*navigate\("feature"\);/);
  assert.doesNotMatch(sidebar, /startNew\(\).*navigate\("home"\)/);
});

test("品牌按钮返回首页且不重置当前实验草稿", () => {
  assert.match(sidebar, /className="sidebar-brand brand-button"[\s\S]*navigate\("home"\)/);
  assert.match(sidebar, /aria-label="返回 AutoLab 首页"/);
  assert.doesNotMatch(sidebar, /className="sidebar-brand brand-button" onClick=\{startNew\}/);
});

test("侧栏保留状态快捷入口、最近实验和统一设置", () => {
  assert.match(sidebar, />实验中心</);
  for (const entry of [">运行中<", ">已完成<", ">失败<"]) {
    assert.match(sidebar, new RegExp(entry));
  }
  assert.match(sidebar, />最近实验</);
  assert.match(sidebar, />设置</);
  for (const entry of [">自主优化<", "智能能力", "LLM 设置 · Alpha", "工作区管理"]) {
    assert.doesNotMatch(sidebar, new RegExp(entry));
  }
  assert.match(sidebar, /navigation\.running/);
  assert.match(sidebar, /navigation\.completed/);
  assert.match(sidebar, /navigation\.failed/);
  assert.match(sidebar, /openCenter\("running"\)/);
  assert.match(sidebar, /openCenter\("completed"\)/);
  assert.match(sidebar, /openCenter\("failed"\)/);
});

test("最近实验按状态直接打开 Run、结果或失败审计", () => {
  const recentHandler = sidebar.slice(sidebar.indexOf("function openRecent"), sidebar.indexOf("\n  return (\n    <aside"));
  assert.match(recentHandler, /navigate\("run"\)/);
  assert.match(recentHandler, /openExperiment\(item\.run_id, "results"\)/);
  assert.match(recentHandler, /openExperiment\(item\.run_id, "audit"\)/);
  assert.doesNotMatch(recentHandler, /openCenter\(/);
});

test("统一设置页继续包含 LLM 和工作区能力", () => {
  assert.match(settings, /LLM/);
  assert.match(settings, /本地数据占用/);
  assert.match(settings, /Workspace 治理/);
});

test("实验中心保留核心查询但不显示状态或控制方式下拉，Results 四个 Tab 保持不变", () => {
  for (const text of ["query", "status", "page_size", "compareExperiments"]) assert.match(history, new RegExp(text));
  assert.doesNotMatch(history, /aria-label="状态筛选"/);
  assert.doesNotMatch(history, /<option value="">全部状态<\/option>/);
  assert.doesNotMatch(history, /aria-label="控制方式筛选"/);
  assert.doesNotMatch(history, /<th>控制方式<\/th>/);
  assert.match(history, /autolab:history-filter/);
  for (const tab of ["实验结论", "模型评估", "实验交付", "运行记录与审计"]) assert.match(resultsNavigation, new RegExp(tab));
});
