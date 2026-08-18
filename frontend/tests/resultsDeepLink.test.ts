import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import test from "node:test";

import {
  parseResultHash,
  resultTabFromKey,
  resultTabKey,
  resultUrl
} from "../src/components/results/resultNavigation.ts";

const app = readFileSync(new URL("../src/app/App.tsx", import.meta.url), "utf8");
const results = readFileSync(new URL("../src/pages/ExperimentResultPage.tsx", import.meta.url), "utf8");
const run = readFileSync(new URL("../src/pages/ExperimentRunPage.tsx", import.meta.url), "utf8");
const historyPage = readFileSync(new URL("../src/pages/ExperimentHistoryPage.tsx", import.meta.url), "utf8");
const sidebar = readFileSync(new URL("../src/components/ChatSidebar.tsx", import.meta.url), "utf8");

test("Results URL includes run_id and a stable tab key", () => {
  assert.equal(resultUrl("run 42", "实验交付"), "#/results/run%2042?tab=delivery");
  assert.equal(resultTabKey("实验结论"), "conclusion");
  assert.equal(resultTabKey("模型评估"), "evaluation");
  assert.equal(resultTabKey("运行记录与审计"), "audit");
});

test("Results deep links restore every supported tab", () => {
  assert.deepEqual(parseResultHash("#/results/run-1?tab=delivery"), { runId: "run-1", tab: "实验交付" });
  assert.deepEqual(parseResultHash("#/results/run-1?tab=evaluation"), { runId: "run-1", tab: "模型评估" });
  assert.deepEqual(parseResultHash("#/results/run-1?tab=audit"), { runId: "run-1", tab: "运行记录与审计" });
  assert.deepEqual(parseResultHash("#/results/run-1"), { runId: "run-1", tab: "实验结论" });
});

test("invalid tab values safely fall back to conclusion", () => {
  assert.equal(resultTabFromKey("unknown"), "实验结论");
  assert.deepEqual(parseResultHash("#/results/run-1?tab=unknown"), { runId: "run-1", tab: "实验结论" });
  assert.equal(parseResultHash("#/results/"), null);
});

test("direct Results entry restores backend state by run_id and degrades safely", () => {
  assert.match(app, /parseResultHash/);
  assert.match(app, /getRunStatus\(runId\)/);
  assert.match(app, /getRunSummary\(runId\)/);
  assert.match(app, /workflowStore\.setRunStatus\(status\)/);
  assert.match(results, /getRunResult\(runStatus\.run_id!\)/);
  assert.match(results, /未找到该实验结果，请返回实验中心。|restoreError/);
  assert.match(results, /本次实验未生成可评估模型/);
});

test("tab switching updates the stable URL and historical run audit opens the real run workspace", () => {
  assert.match(results, /onTabChange\?\.\(tab\)/);
  assert.match(app, /history\[mode === "push" \? "pushState" : "replaceState"\]/);
  assert.match(app, /status\?\.status === "failed" \? "运行记录与审计" : "实验结论"/);
  assert.match(app, /tab === "audit" \|\| runStatus\.status === "failed"[\s\S]*openRunLocation\(runId\)/);
});

test("all primary result entry points use the recoverable Results navigation", () => {
  assert.match(run, /navigate\("results"\)/);
  assert.match(historyPage, /openExperiment\(item\.run_id,/);
  assert.match(sidebar, /openExperiment\(item\.run_id, "results"\)/);
  assert.match(sidebar, /openExperiment\(item\.run_id, "audit"\)/);
  assert.match(app, /resultUrl\(runId, tab\)/);
});

test("legacy Experiment Detail deep links remain available", () => {
  assert.match(app, /#\\\/experiments\\\/\(\[\^\/\]\+\)\\\/\(\[\^\/\]\+\)/);
  assert.match(app, /<ExperimentDetailPage/);
  assert.match(app, /`#\/experiments\/\$\{encodeURIComponent\(runId\)\}\/\$\{tab\}`/);
});
