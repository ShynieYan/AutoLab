import assert from "node:assert/strict";
import test from "node:test";

import { previewPageSize } from "../src/components/setup/dataPreviewPresentation.ts";

test("小数据完整展示，大数据才分页", () => {
  assert.equal(previewPageSize(150), 150);
  assert.equal(previewPageSize(500), 500);
  assert.equal(previewPageSize(501), 100);
});
