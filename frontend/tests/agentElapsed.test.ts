import assert from "node:assert/strict";
import test from "node:test";

import { agentElapsedSeconds } from "../src/components/agent/agentPresentation.ts";

test("后端 started_at 尚未返回时使用本地执行起点实时计时", () => {
  assert.equal(agentElapsedSeconds(null, null, 1_000, 6_500), 5);
  assert.equal(
    agentElapsedSeconds("2026-07-21T00:00:00Z", null, 1_000, Date.parse("2026-07-21T00:00:09Z")),
    9,
  );
});
