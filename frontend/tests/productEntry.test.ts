import assert from "node:assert/strict";
import test from "node:test";

import { visibleProductEntries } from "../src/components/home/productEntry.ts";

test("首页只暴露自动优化任务入口", () => {
  assert.equal(visibleProductEntries.length, 1);
  assert.deepEqual(visibleProductEntries[0], {
    id: "structured_table_experiment",
    label: "新建自动优化任务",
    destination: "feature"
  });
});
