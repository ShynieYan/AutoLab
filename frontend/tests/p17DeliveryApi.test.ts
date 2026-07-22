import assert from "node:assert/strict";
import test from "node:test";

import { createDeploymentValidation, createModelExport, generateExperimentIntelligence, getAgentSessions, getReproductionPreflight, getRunLineage, getWorkspaceInventory } from "../src/api/client.ts";

test("P1.7 恢复、治理、复现、交付和 Intelligence API 使用受控资源路径", async (context) => {
  const originalFetch = globalThis.fetch;
  context.after(() => { globalThis.fetch = originalFetch; });
  const calls: Array<{ url: string; method?: string }> = [];
  globalThis.fetch = async (input, init) => {
    const url = String(input); calls.push({ url, method: init?.method });
    const body = url.includes("/agent/sessions?") ? []
      : url.endsWith("/inventory") ? { generated_at: "2026-01-01", total_file_count: 0, total_size_bytes: 0, categories: [], retention_policy: "local" }
      : url.endsWith("/reproduction-preflight") ? { schema_version: "1.0", source_run_id: "run-1", overall_status: "ready", checks: [], limitations: [] }
      : url.endsWith("/lineage") ? { schema_version: "1.0", root: { entity_type: "run", entity_id: "run-1" }, entities: [], edges: [], unresolved: [] }
      : url.endsWith("/exports") ? { export_id: "export-1", run_id: "run-1", model_id: "rf", status: "completed" }
      : url.endsWith("/deployment-validation") ? { schema_version: "1.0", artifact_id: "dep-1", export_id: "export-1" }
      : { schema_version: "1.0", report_id: "intel-1", source_run_id: "run-1", statements: [] };
    return new Response(JSON.stringify(body), { status: 200, headers: { "Content-Type": "application/json" } });
  };
  await getAgentSessions("plan-1");
  await getWorkspaceInventory();
  await getReproductionPreflight("run-1");
  await getRunLineage("run-1");
  await createModelExport("run-1", "rf");
  await createDeploymentValidation("export-1");
  await generateExperimentIntelligence("run-1");
  assert.deepEqual(calls.map((item) => item.url), [
    "/api/agent/sessions?confirmed_plan_id=plan-1", "/api/workspace/inventory",
    "/api/experiments/run-1/reproduction-preflight", "/api/experiments/run-1/lineage",
    "/api/runs/run-1/models/rf/exports", "/api/exports/export-1/deployment-validation",
    "/api/runs/run-1/intelligence",
  ]);
  assert.equal(calls[4].method, "POST");
  assert.equal(calls[5].method, "POST");
  assert.equal(calls[6].method, "POST");
});
