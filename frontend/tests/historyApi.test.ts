import assert from "node:assert/strict";
import test from "node:test";

import { createDraftFromHistory, getExperimentHistory, getReproducibilityManifest } from "../src/api/client.ts";

test("实验历史查询参数由客户端传给后端分页接口", async (context) => {
  const originalFetch = globalThis.fetch;
  context.after(() => { globalThis.fetch = originalFetch; });
  globalThis.fetch = async (input) => {
    assert.equal(input, "/api/experiments?query=iris&status=completed&sort=created_desc&page=2&page_size=20");
    return new Response(JSON.stringify({ items: [], total: 0, page: 2, page_size: 20 }), { status: 200, headers: { "Content-Type": "application/json" } });
  };
  const response = await getExperimentHistory({ query: "iris", status: "completed", sort: "created_desc", page: 2, page_size: 20 });
  assert.equal(response.page, 2);
});

test("复现清单从后端事实接口导出", async (context) => {
  const originalFetch = globalThis.fetch;
  context.after(() => { globalThis.fetch = originalFetch; });
  globalThis.fetch = async (input) => {
    assert.equal(input, "/api/experiments/run-1/reproducibility-manifest");
    return new Response(JSON.stringify({ schema_version: "1.0", run_id: "run-1", limitations: [] }), { status: 200, headers: { "Content-Type": "application/json" } });
  };
  assert.equal((await getReproducibilityManifest("run-1")).run_id, "run-1");
});

test("历史方案只创建草案且不调用Run接口", async (context) => {
  const originalFetch = globalThis.fetch;
  context.after(() => { globalThis.fetch = originalFetch; });
  let calls = 0;
  globalThis.fetch = async (input, init) => {
    calls += 1;
    assert.equal(input, "/api/experiments/run-1/create-draft");
    assert.equal(init?.method, "POST");
    return new Response(JSON.stringify({ source_run_id: "run-1", source_plan_id: "plan-1", dataset: {}, review: {}, preview: {} }), { status: 200, headers: { "Content-Type": "application/json" } });
  };
  await createDraftFromHistory("run-1");
  assert.equal(calls, 1);
});
