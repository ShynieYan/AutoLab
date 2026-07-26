import assert from "node:assert/strict";
import test from "node:test";

import { isExperimentLocked } from "../src/stores/experimentLock.ts";
import { createSetupSession } from "../src/stores/setupSession.ts";

const dataset = { dataset_id: "d1", filename: "d.csv" } as Parameters<typeof createSetupSession>[0];

test("未运行实验保持可编辑", () => {
  assert.equal(isExperimentLocked(createSetupSession(dataset, null)), false);
});

test("run id、运行状态和结果均会锁定实验", () => {
  const base = createSetupSession(dataset, null);
  assert.equal(isExperimentLocked({ ...base, runId: "run-1" }), true);
  assert.equal(isExperimentLocked({ ...base, executionStatus: "running" }), true);
  assert.equal(isExperimentLocked(base, null, true), true);
});

test("失败和完成状态不会解锁设置", () => {
  const base = createSetupSession(dataset, null);
  assert.equal(isExperimentLocked({ ...base, planStatus: "failed" }), true);
  assert.equal(isExperimentLocked({ ...base, planStatus: "completed" }), true);
});
