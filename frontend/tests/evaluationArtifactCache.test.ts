import assert from "node:assert/strict";
import test from "node:test";

import { EvaluationArtifactCache } from "../src/stores/evaluationArtifactCache.ts";
import type { EvaluationArtifactResponse } from "../src/types/p0.ts";

function unavailable(runId: string, modelId: string): EvaluationArtifactResponse {
  return { available: false, run_id: runId, model_id: modelId, reason: "artifact_not_available", artifact: null };
}

test("loads one model lazily, deduplicates concurrent requests, and caches unavailable", async () => {
  const cache = new EvaluationArtifactCache();
  let calls = 0;
  const loader = async (runId: string, modelId: string) => {
    calls += 1;
    return unavailable(runId, modelId);
  };
  const first = cache.load("run-1", "rf", loader, () => undefined);
  const second = cache.load("run-1", "rf", loader, () => undefined);
  assert.equal(await first, await second);
  assert.equal(calls, 1);
  await cache.load("run-1", "rf", loader, () => undefined);
  assert.equal(calls, 1);
  assert.equal(cache.snapshot().artifactsByModel.rf.available, false);
});

test("switching models keeps cache and switching runs clears it", async () => {
  const cache = new EvaluationArtifactCache();
  const loader = async (runId: string, modelId: string) => unavailable(runId, modelId);
  await cache.load("run-1", "rf", loader, () => undefined);
  await cache.load("run-1", "lr", loader, () => undefined);
  assert.deepEqual(Object.keys(cache.snapshot().artifactsByModel).sort(), ["lr", "rf"]);
  cache.resetForRun("run-2");
  assert.deepEqual(cache.snapshot().artifactsByModel, {});
  assert.equal(cache.snapshot().runId, "run-2");
});

test("request failure is isolated as model error", async () => {
  const cache = new EvaluationArtifactCache();
  const result = await cache.load("run-1", "rf", async () => {
    throw new Error("network failed");
  }, () => undefined);
  assert.equal(result, null);
  assert.equal(cache.snapshot().loadingByModel.rf, false);
  assert.equal(cache.snapshot().errorByModel.rf, "network failed");
});

test("late response from a previous run cannot pollute the new run cache", async () => {
  const cache = new EvaluationArtifactCache();
  let resolveOld: ((value: EvaluationArtifactResponse) => void) | undefined;
  const oldRequest = cache.load("run-old", "rf", () => new Promise((resolve) => {
    resolveOld = resolve;
  }), () => undefined);
  cache.resetForRun("run-new");
  await cache.load("run-new", "lr", async () => unavailable("run-new", "lr"), () => undefined);
  resolveOld?.(unavailable("run-old", "rf"));
  await oldRequest;

  assert.equal(cache.snapshot().runId, "run-new");
  assert.deepEqual(Object.keys(cache.snapshot().artifactsByModel), ["lr"]);
});
