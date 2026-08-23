import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

const overview = readFileSync(new URL("../src/components/results/ReportOverview.tsx", import.meta.url), "utf8");
const results = readFileSync(new URL("../src/pages/ExperimentResultPage.tsx", import.meta.url), "utf8");
const detail = readFileSync(new URL("../src/pages/ExperimentDetailPage.tsx", import.meta.url), "utf8");
const client = readFileSync(new URL("../src/api/client.ts", import.meta.url), "utf8");

test("Results 与实验资产复用结构化报告摘要", () => {
  assert.match(results, /<ReportOverview report=\{report\}/);
  assert.match(detail, /<ReportOverview report=\{report\}/);
  for (const text of ["结构化 HTML 已生成", "模型性能与训练耗时", "训练耗时来自本次模型训练记录"]) assert.match(overview, new RegExp(text));
  assert.match(overview, /下载[\s\S]*HTML 实验报告/);
});

test("旧报告安全降级且产品入口只创建 HTML", () => {
  assert.match(overview, /这是旧版报告/);
  assert.match(overview, /历史 Markdown 报告/);
  assert.match(overview, /历史 JSON 报告/);
  assert.match(client, /JSON\.stringify\(\{ format: "html", include_llm_draft: false/);
  assert.doesNotMatch(results, /onReport\("markdown"\)|onReport\("json"\)/);
  assert.doesNotMatch(detail, /<option value="markdown"|<option value="json"/);
});
