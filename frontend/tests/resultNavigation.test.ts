import assert from "node:assert/strict";
import test from "node:test";

import { availableResultTabs, initialResultTab } from "../src/components/results/resultNavigation.ts";

test("成功结果开放四个结果视图", () => {
  assert.deepEqual(availableResultTabs(true, false), ["实验结论", "模型评估", "实验交付", "运行记录与审计"]);
  assert.equal(initialResultTab(true, false), "实验结论");
});

test("失败且无结果时仍开放评估说明和运行审计", () => {
  assert.deepEqual(availableResultTabs(false, true), ["模型评估", "运行记录与审计"]);
  assert.equal(initialResultTab(false, true), "运行记录与审计");
});

test("未运行状态不伪造结果视图", () => {
  assert.deepEqual(availableResultTabs(false, false), []);
});
