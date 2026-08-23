import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

const app = readFileSync(new URL("../src/app/App.tsx", import.meta.url), "utf8");
const history = readFileSync(new URL("../src/pages/ExperimentHistoryPage.tsx", import.meta.url), "utf8");
const detail = readFileSync(new URL("../src/pages/ExperimentDetailPage.tsx", import.meta.url), "utf8");
const sidebar = readFileSync(new URL("../src/components/ChatSidebar.tsx", import.meta.url), "utf8");
const results = readFileSync(new URL("../src/pages/ExperimentResultPage.tsx", import.meta.url), "utf8");

test("历史列表使用单一状态化入口并进入四 Tab 结果页", () => {
  assert.doesNotMatch(history, />查看详情<\/button>/);
  assert.match(history, /historyActionLabel\(item\.status\)/);
  assert.match(app, /getRunStatus\(runId\)/);
  assert.match(app, /openResultLocation\(runId,/);
  assert.match(app, /initialTab=\{resultLocation\?\.tab\}/);
  assert.match(results, /setActiveTab\(initialTab\)/);
  assert.match(sidebar, /openExperiment\(item\.run_id, "results"\)/);
  assert.match(sidebar, /openExperiment\(item\.run_id, "audit"\)/);
});

test("既有 Experiment Detail 深链接仍可恢复", () => {
  assert.match(app, /<ExperimentDetailPage/);
  assert.match(app, /#\\\/experiments\\\/\(\[\^\/\]\+\)\\\/\(\[\^\/\]\+\)/);
  assert.match(app, /history\.replaceState\(null, "", `#\/experiments/);
  assert.match(detail, /setDetail\(null\); setSummary\(null\); setManifest\(null\)/);
});

test("可选 Artifact 独立加载，不使用 Promise.all 阻塞概览", () => {
  assert.doesNotMatch(detail, /Promise\.all/);
  assert.match(detail, /getExperimentHistoryDetail\(runId\)/);
  assert.match(detail, /getRunLineage\(runId\)/);
  assert.match(detail, /getRunModelExports\(runId\)/);
});

test("历史详情只提供记录完整度，不提供复现任务入口", () => {
  for (const text of ["记录完整度", "运行证据", "高级证据"]) assert.match(detail, new RegExp(text));
  for (const text of ["运行复现预检", "下载复现清单 JSON", "创建复现草案", "创建复现实验"]) assert.doesNotMatch(detail, new RegExp(text));
});

test("模型交付禁用状态均有可见原因且创建错误不会被吞掉", () => {
  for (const text of ["实验尚未完成", "实验运行失败", "评估产物缺失", "最终模型 Artifact 生成失败", "历史实验缺少最终模型 Artifact"]) assert.match(detail, new RegExp(text));
  assert.match(detail, /errors\.export/);
  assert.match(detail, /<InlineError message=\{error\}/);
});

test("侧栏保留实验中心、三个最近实验与设置入口", () => {
  assert.match(sidebar, /getExperimentHistory/);
  for (const text of ["实验中心", "最近实验", "设置", "sidebar-count"]) assert.match(sidebar, new RegExp(text));
  for (const text of [">运行中<", ">已完成<", ">失败<", "P2 Alpha"]) assert.doesNotMatch(sidebar, new RegExp(text));
  assert.match(sidebar, /page_size: 3/);
  assert.doesNotMatch(sidebar, />自主优化</);
  for (const text of ["模型交付包", "复现记录", "部署验证", "部署代码生成 Preview"]) assert.doesNotMatch(sidebar, new RegExp(text));
});

test("Results 使用面包屑且不再显示大型返回实验历史按钮", () => {
  assert.match(results, /experiment-breadcrumb/);
  assert.doesNotMatch(results, />返回实验历史<\/button>/);
});
