import assert from "node:assert/strict";
import test from "node:test";

import { confirmSetupPlan, createPlanPreviewV2, getModelCapabilities, getSetupPlanState, reviewDataset, startConfirmedPlanRun } from "../src/api/client.ts";
import type { AIReview, ConfirmedSetupPlan, PlanPreviewV2Request, PlanStateResponse } from "../src/types/setupV2.ts";

const review: AIReview = {
  schema_version: "2.0",
  dataset_id: "dataset-1",
  dataset_facts: { task_type: "binary_classification", task_type_label: "二分类", target_column: "target", sample_count: 10, feature_count: 2, missing_rate: 0, target_distribution: [] },
  risks: [], questions: [],
  configuration_options: { metrics: [], validations: [], models: [], search_budgets: [] },
  source: "rule_based"
};

test("数据分析客户端调用独立Setup V2接口", async (context) => {
  const originalFetch = globalThis.fetch;
  context.after(() => { globalThis.fetch = originalFetch; });
  globalThis.fetch = async (input, init) => {
    assert.equal(input, "/api/setup/review");
    assert.equal(init?.method, "POST");
    assert.match(String(init?.body), /dataset-1/);
    return new Response(JSON.stringify(review), { status: 200, headers: { "Content-Type": "application/json" } });
  };
  assert.deepEqual(await reviewDataset("dataset-1"), review);
});

test("模型选择从后端统一能力目录加载", async (context) => {
  const originalFetch = globalThis.fetch;
  context.after(() => { globalThis.fetch = originalFetch; });
  const models = [{ model_id: "random_forest", display_name_cn: "随机森林分类器", task_type: "classification", available: true }];
  globalThis.fetch = async (input) => {
    assert.equal(input, "/api/settings/model-capabilities?task_type=classification");
    return new Response(JSON.stringify({ schema_version: "1.0", models }), { status: 200, headers: { "Content-Type": "application/json" } });
  };
  assert.deepEqual(await getModelCapabilities("classification"), models);
});

test("方案建议客户端原样提交FieldDecision而不修改ExperimentPlan", async (context) => {
  const originalFetch = globalThis.fetch;
  context.after(() => { globalThis.fetch = originalFetch; });
  const request: PlanPreviewV2Request = {
    dataset_id: "dataset-1",
    review,
    control: {
      mode: "hybrid", optimization_enabled: false,
      metric_constraint: { source: "user", locked: true },
      validation_constraint: { source: "default", locked: false },
      model_constraint: { source: "default", locked: false },
      search_constraint: { source: "default", locked: false }
    },
    field_decisions: { metric: { value: "macro_f1", source: "user", locked: true, reason: "用户指定。" } }
  };
  globalThis.fetch = async (input, init) => {
    assert.equal(input, "/api/planner/preview-v2");
    const body = JSON.parse(String(init?.body));
    assert.deepEqual(body.field_decisions.metric, request.field_decisions.metric);
    return new Response(JSON.stringify({ schema_version: "2.0", dataset_id: "dataset-1" }), { status: 200, headers: { "Content-Type": "application/json" } });
  };
  await createPlanPreviewV2(request);
});

test("方案重新生成时提交稳定plan_id和上一版本号", async (context) => {
  const originalFetch = globalThis.fetch;
  context.after(() => { globalThis.fetch = originalFetch; });
  globalThis.fetch = async (_input, init) => {
    const body = JSON.parse(String(init?.body));
    assert.equal(body.plan_id, "plan-1");
    assert.equal(body.previous_revision, 2);
    return new Response(JSON.stringify({ plan_id: "plan-1", revision: 3 }), { status: 200, headers: { "Content-Type": "application/json" } });
  };
  await createPlanPreviewV2({
    dataset_id: "dataset-1", review,
    control: { mode: "ai_auto", optimization_enabled: false, metric_constraint: { source: "default", locked: false }, validation_constraint: { source: "default", locked: false }, model_constraint: { source: "default", locked: false }, search_constraint: { source: "default", locked: false } },
    field_decisions: {}, plan_id: "plan-1", previous_revision: 2
  });
});

test("确认接口与刷新恢复接口使用独立Plan资源", async (context) => {
  const originalFetch = globalThis.fetch;
  context.after(() => { globalThis.fetch = originalFetch; });
  const confirmed = { plan_id: "plan-1", revision: 2, status: "confirmed" } as ConfirmedSetupPlan;
  const state = { plan_id: "plan-1", revision: 2, status: "confirmed", confirmed_plan: confirmed } as PlanStateResponse;
  let calls = 0;
  globalThis.fetch = async (input, init) => {
    calls += 1;
    assert.equal(input, "/api/plans/plan-1" + (calls === 1 ? "/confirm" : ""));
    if (calls === 1) {
      assert.equal(init?.method, "POST");
      assert.deepEqual(JSON.parse(String(init?.body)), { revision: 2, confirmed_by: "user" });
      return new Response(JSON.stringify(confirmed), { status: 200, headers: { "Content-Type": "application/json" } });
    }
    return new Response(JSON.stringify(state), { status: 200, headers: { "Content-Type": "application/json" } });
  };
  assert.deepEqual(await confirmSetupPlan("plan-1", 2), confirmed);
  assert.deepEqual(await getSetupPlanState("plan-1"), state);
});

test("方案确认失败保留后端结构化原因", async (context) => {
  const originalFetch = globalThis.fetch;
  context.after(() => { globalThis.fetch = originalFetch; });
  globalThis.fetch = async () => new Response(
    JSON.stringify({ detail: { code: "PLAN_STALE", message: "该实验方案已失效，请确认最新版本。" } }),
    { status: 409, headers: { "Content-Type": "application/json" } }
  );
  await assert.rejects(() => confirmSetupPlan("plan-1", 1), /PLAN_STALE/);
});

test("已确认方案启动时只提交confirmed_plan_id", async (context) => {
  const originalFetch = globalThis.fetch;
  context.after(() => { globalThis.fetch = originalFetch; });
  globalThis.fetch = async (input, init) => {
    assert.equal(input, "/api/run/start");
    assert.deepEqual(JSON.parse(String(init?.body)), { confirmed_plan_id: "plan-1" });
    return new Response(JSON.stringify({
      run_id: "run-1", experiment_id: "experiment-1", status: "COMPLETED", logs: [],
      result_summary: { status: "completed", best_model: "random_forest", ranking_count: 2, failed_model_count: 0 },
      plan_id: "plan-1", plan_revision: 2, control_mode: "hybrid", confirmed_at: "2026-07-19T10:00:00Z"
    }), { status: 200, headers: { "Content-Type": "application/json" } });
  };
  const status = await startConfirmedPlanRun("plan-1");
  assert.equal(status.run_id, "run-1");
  assert.equal(status.plan_revision, 2);
  assert.equal(status.control_mode, "hybrid");
});
