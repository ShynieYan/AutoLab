import assert from "node:assert/strict";
import test from "node:test";

import { visibleProductEntries } from "../src/components/home/productEntry.ts";

test("首页只暴露结构化表格实验入口", () => {
  assert.equal(visibleProductEntries.length, 1);
  assert.deepEqual(visibleProductEntries[0], {
    id: "structured_table_experiment",
    label: "结构化表格实验",
    destination: "feature"
  });
});
