import assert from "node:assert/strict";
import test from "node:test";

import { getRunEvaluationArtifact } from "../src/api/client.ts";

test("artifact client accepts available and structured unavailable responses", async (context) => {
  const originalFetch = globalThis.fetch;
  context.after(() => { globalThis.fetch = originalFetch; });
  globalThis.fetch = async () => new Response(JSON.stringify({
    available: false,
    run_id: "run-1",
    model_id: "rf",
    reason: "artifact_not_available",
    artifact: null
  }), { status: 200, headers: { "Content-Type": "application/json" } });
  const response = await getRunEvaluationArtifact("run-1", "rf");
  assert.equal(response.available, false);
  assert.equal(response.reason, "artifact_not_available");
});

test("artifact client keeps 404 as error and explains 409 result state", async (context) => {
  const originalFetch = globalThis.fetch;
  context.after(() => { globalThis.fetch = originalFetch; });
  globalThis.fetch = async () => new Response(JSON.stringify({ detail: { code: "model_not_found_for_run" } }), {
    status: 404,
    headers: { "Content-Type": "application/json" }
  });
  await assert.rejects(() => getRunEvaluationArtifact("run-1", "missing"), /404/);

  globalThis.fetch = async () => new Response(JSON.stringify({ detail: { code: "result_not_available" } }), {
    status: 409,
    headers: { "Content-Type": "application/json" }
  });
  await assert.rejects(() => getRunEvaluationArtifact("run-1", "rf"), /实验结果尚未生成/);
});
