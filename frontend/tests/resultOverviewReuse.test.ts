import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

const shared = readFileSync(new URL("../src/components/results/ResultOverview.tsx", import.meta.url), "utf8");
const detail = readFileSync(new URL("../src/pages/ExperimentDetailPage.tsx", import.meta.url), "utf8");
const results = readFileSync(new URL("../src/pages/ExperimentResultPage.tsx", import.meta.url), "utf8");
const app = readFileSync(new URL("../src/app/App.tsx", import.meta.url), "utf8");

test("Results 与实验详情复用纯展示结果摘要", () => {
  assert.match(shared, /export function ResultSummaryPanel/);
  assert.match(shared, /export function ResultRankingTable/);
  assert.match(results, /<ResultSummaryPanel/);
  assert.match(detail, /<ResultSummaryPanel/);
  assert.match(detail, /<ResultRankingTable/);
});

test("实验详情保留轻量概览并链接到现有完整 Results", () => {
  assert.match(detail, /查看完整实验结果/);
  assert.match(detail, /resultUrl\(runId, "实验结论"\)/);
  assert.doesNotMatch(detail, /activeTab === "模型评估"/);
  assert.match(app, /return <ExperimentResultPage/);
});

test("共享结果组件不请求数据或持有业务状态", () => {
  assert.doesNotMatch(shared, /fetch\(|useEffect|useState|workflowStore|api\/client/);
  for (const label of ["排名", "模型", "指标", "分数", "训练耗时", "状态"]) assert.match(shared, new RegExp(label));
});
