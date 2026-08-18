import assert from "node:assert/strict";
import test from "node:test";

import {
  failedModelCountLabel,
  successfulModelCountLabel,
} from "../src/components/run/runDisplayState.ts";

test("训练日志优先展示结构化成功与失败模型数量", () => {
  assert.equal(
    successfulModelCountLabel({ completed_models: ["svm", "logistic"] }, true),
    2,
  );
  assert.equal(failedModelCountLabel({ failed_models: ["xgboost"] }), 1);
  assert.equal(failedModelCountLabel({ failed_models: [] }), 0);
});

test("已有候选但成功模型数组为空时不误显示为零", () => {
  assert.equal(
    successfulModelCountLabel({ completed_models: [] }, true),
    "未结构化记录",
  );
  assert.equal(
    successfulModelCountLabel({ completed_models: [] }, false),
    0,
  );
  assert.equal(successfulModelCountLabel(undefined, false), "正在读取");
});
