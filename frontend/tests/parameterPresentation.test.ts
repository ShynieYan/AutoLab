import assert from "node:assert/strict";
import test from "node:test";
import { parameterRows, parameterValue } from "../src/components/results/parameterPresentation.ts";

test("模型参数转换为可读键值行", () => {
  assert.deepEqual(parameterRows({ n_estimators: 100, bootstrap: true, max_depth: null }), [
    { name: "n_estimators", value: "100" }, { name: "bootstrap", value: "是" }, { name: "max_depth", value: "未设置" }
  ]);
  assert.equal(parameterValue([1, 2]), "1、2");
});
