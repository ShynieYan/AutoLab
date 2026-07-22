import assert from "node:assert/strict";
import test from "node:test";
import { readFileSync } from "node:fs";
import { abandonExperimentSuggestion, createAdvisorCandidateDraft, generateExperimentSuggestion, getExperimentSuggestions } from "../src/api/client.ts";

test("P2 Alpha-2 客户端只调用建议与候选草稿接口", async (context) => {
  const original = globalThis.fetch; context.after(() => { globalThis.fetch = original; });
  const calls: Array<{ url: string; method?: string; body?: string }> = [];
  globalThis.fetch = async (input, init) => { calls.push({ url: String(input), method: init?.method, body: String(init?.body ?? "") }); return new Response(JSON.stringify([]), { status: 200, headers: { "Content-Type": "application/json" } }); };
  await getExperimentSuggestions("run/1"); await generateExperimentSuggestion("run/1", "rule", "goal");
  await createAdvisorCandidateDraft("suggestion/1", ["change-1"]); await abandonExperimentSuggestion("suggestion/1");
  assert.deepEqual(calls.map((item) => item.url), ["/api/experiments/run%2F1/suggestions", "/api/experiments/run%2F1/suggestions", "/api/experiments/suggestions/suggestion%2F1/candidate-draft", "/api/experiments/suggestions/suggestion%2F1/abandon"]);
  assert.match(calls[1].body ?? "", /"mode":"rule"/); assert.match(calls[2].body ?? "", /"selected_change_ids"/);
  assert.ok(calls.every((item) => !item.url.includes("/run/start") && !item.url.includes("/agent/")));
});

test("Advisor 页面显示证据、风险、禁用原因并固定进入 Plan Preview", () => {
  const detail = readFileSync(new URL("../src/pages/ExperimentDetailPage.tsx", import.meta.url), "utf8");
  assert.match(detail, /AI 下一步建议/); assert.match(detail, /证据引用/); assert.match(detail, /风险与禁止项检测/);
  assert.match(detail, /请先配置 LLM 设置/); assert.match(detail, /下一步固定进入实验方案预览/); assert.match(detail, /LLM 已启用/);
  assert.match(detail, /不会启动 Run、创建 Agent Action 或自动确认方案/);
});
