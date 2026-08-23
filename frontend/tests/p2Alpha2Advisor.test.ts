import assert from "node:assert/strict";
import test from "node:test";
import { readFileSync } from "node:fs";
import { abandonExperimentSuggestion, createAdvisorCandidateDraft, generateExperimentSuggestion, getExperimentSuggestions } from "../src/api/client.ts";

test("P2 Proposal 客户端能力继续保留且不越过安全边界", async (context) => {
  const original = globalThis.fetch; context.after(() => { globalThis.fetch = original; });
  const calls: Array<{ url: string; method?: string; body?: string }> = [];
  globalThis.fetch = async (input, init) => { calls.push({ url: String(input), method: init?.method, body: String(init?.body ?? "") }); return new Response(JSON.stringify([]), { status: 200, headers: { "Content-Type": "application/json" } }); };
  await getExperimentSuggestions("run/1"); await generateExperimentSuggestion("run/1", "rule", "goal");
  await createAdvisorCandidateDraft("suggestion/1", ["change-1"]); await abandonExperimentSuggestion("suggestion/1");
  assert.deepEqual(calls.map((item) => item.url), ["/api/experiments/run%2F1/suggestions", "/api/experiments/run%2F1/suggestions", "/api/experiments/suggestions/suggestion%2F1/candidate-draft", "/api/experiments/suggestions/suggestion%2F1/abandon"]);
  assert.ok(calls.every((item) => !item.url.includes("/run/start") && !item.url.includes("/agent/")));
});

test("Experiment Detail 默认导航隐藏 AI 解读入口并降级旧深链接", () => {
  const detail = readFileSync(new URL("../src/pages/ExperimentDetailPage.tsx", import.meta.url), "utf8");
  const tabs = detail.slice(detail.indexOf("const tabs"), detail.indexOf("function visibleDetailTab"));
  assert.doesNotMatch(tabs, /AI 下一步建议|智能结论|AI 结果解读/);
  assert.match(detail, /tab === "advisor" \|\| tab === "intelligence"\) return "audit"/);
  assert.doesNotMatch(detail, /getExperimentSuggestions\(runId\)/);
  assert.doesNotMatch(detail, /getExperimentIntelligence\(runId\)/);
});
