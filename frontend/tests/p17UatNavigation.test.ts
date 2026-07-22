import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

const app = readFileSync(new URL("../src/app/App.tsx", import.meta.url), "utf8");
const history = readFileSync(new URL("../src/pages/ExperimentHistoryPage.tsx", import.meta.url), "utf8");
const detail = readFileSync(new URL("../src/pages/ExperimentDetailPage.tsx", import.meta.url), "utf8");
const sidebar = readFileSync(new URL("../src/components/ChatSidebar.tsx", import.meta.url), "utf8");
const results = readFileSync(new URL("../src/pages/ExperimentResultPage.tsx", import.meta.url), "utf8");

test("历史详情与结果入口统一进入 ExperimentDetailPage", () => {
  assert.match(history, /openExperiment\(item\.run_id, "overview"\)/);
  assert.match(history, /openExperiment\(item\.run_id, "results"\)/);
  assert.match(app, /<ExperimentDetailPage/);
});

test("run_id 与 Tab 使用 hash 恢复且切换实验时重置资产状态", () => {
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

test("复现页面提供证据、预检、Manifest 下载和复现草案", () => {
  for (const text of ["复现证据", "运行复现预检", "下载复现清单 JSON", "创建复现草案", "无法声明完整复现"]) assert.match(detail, new RegExp(text));
});

test("模型交付禁用状态均有可见原因且创建错误不会被吞掉", () => {
  for (const text of ["实验尚未完成", "实验运行失败", "评估产物缺失", "最终模型 Artifact 生成失败", "历史实验缺少最终模型 Artifact"]) assert.match(detail, new RegExp(text));
  assert.match(detail, /errors\.export/);
  assert.match(detail, /<InlineError message=\{error\}/);
});

test("侧栏由 History API 提供实验中心入口与数量", () => {
  assert.match(sidebar, /getExperimentHistory/);
  for (const text of ["实验中心", "进行中", "已完成", "失败", "自主优化", "模型交付包", "复现记录", "部署验证"]) assert.match(sidebar, new RegExp(text));
});

test("Results 使用面包屑且不再显示大型返回实验历史按钮", () => {
  assert.match(results, /experiment-breadcrumb/);
  assert.doesNotMatch(results, />返回实验历史<\/button>/);
});
