import assert from "node:assert/strict";
import test from "node:test";
import { authorizeAgentSession, createAgentSession, dryRunAgentSession, runAgentRound, runAgentSession } from "../src/api/client.ts";

test("Agent API按创建、授权、Dry Run和运行边界调用", async () => {
  const calls: Array<{ url: string; method?: string; body?: string }> = [];
  const oldFetch = globalThis.fetch;
  globalThis.fetch = (async (input, init) => {
    calls.push({ url: String(input), method: init?.method, body: init?.body as string });
    const url = String(input);
    if (url.endsWith("/dry-run")) return new Response(JSON.stringify({ session: {}, round: {}, decision: {}, action: {}, candidate_plan: {} }), { status: 200 });
    if (url.endsWith("/run") || url.endsWith("/run-round")) return new Response(JSON.stringify({ session: {}, rounds: [], decisions: [], actions: [], candidate_plans: [], executable_plans: [], lineage: [] }), { status: 200 });
    return new Response(JSON.stringify({ session_id: "session-1" }), { status: 200 });
  }) as typeof fetch;
  try {
    await createAgentSession({ confirmed_plan_id: "plan-1", budget: { max_rounds: 3, max_total_trials: 100, max_runtime_minutes: 120 } });
    await authorizeAgentSession("session-1");
    await dryRunAgentSession("session-1");
    await runAgentRound("session-1");
    await runAgentSession("session-1");
  } finally { globalThis.fetch = oldFetch; }
  assert.deepEqual(calls.map((item) => item.url), ["/api/agent/sessions", "/api/agent/sessions/session-1/authorize", "/api/agent/sessions/session-1/dry-run", "/api/agent/sessions/session-1/run-round", "/api/agent/sessions/session-1/run"]);
  assert.ok(calls.every((item) => item.method === "POST"));
  assert.match(calls[0].body || "", /confirmed_plan_id/);
});
