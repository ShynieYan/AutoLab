import assert from "node:assert/strict";
import { existsSync, readFileSync } from "node:fs";
import test from "node:test";

const start = readFileSync(new URL("../../demo_package/scripts/start_demo.ps1", import.meta.url), "utf8");
const stop = readFileSync(new URL("../../demo_package/scripts/stop_demo.ps1", import.meta.url), "utf8");
const check = readFileSync(new URL("../../demo_package/scripts/check_env.ps1", import.meta.url), "utf8");
const server = readFileSync(new URL("../../demo_package/scripts/demo_server.mjs", import.meta.url), "utf8");
const guide = readFileSync(new URL("../../docs/Demo/AutoLab_异机演示准备说明.md", import.meta.url), "utf8");

test("daily Demo launcher starts backend before frontend and records exact listener PIDs", () => {
  assert.ok(start.indexOf("Starting Backend") < start.indexOf("Starting Frontend"));
  assert.match(start, /Wait-Url "http:\/\/127\.0\.0\.1:8011\/health"/);
  assert.match(start, /Get-NetTCPConnection -LocalPort 8011/);
  assert.match(start, /Get-NetTCPConnection -LocalPort 5176/);
  assert.match(start, /processes\.json/);
});

test("Demo stop script only stops recorded expected service processes", () => {
  assert.match(stop, /processes\.json/);
  assert.match(stop, /\$allowedNames = @\("python", "python3", "node"\)/);
  assert.match(stop, /Refusing to stop PID/);
  assert.doesNotMatch(stop, /Get-Process node \| Stop-Process/);
});

test("environment check covers tools dependencies ports workspace and safe Demo data", () => {
  for (const marker of ["Python", "Node.js", "npm", "Backend dependencies", "Frontend dependencies", "8011", "5176", "Workspace", "Demo data"]) {
    assert.match(check, new RegExp(marker.replace(".", "\\.")));
  }
  assert.match(check, /does not read or print \.env, API keys, or tokens/);
});

test("production Demo server serves dist and proxies API without extra dependencies", () => {
  assert.match(server, /frontend", "dist"/);
  assert.match(server, /pathname\.startsWith\("\/api\/"\)/);
  assert.match(server, /createServer/);
});

test("offline fallback and cross-machine guide are present", () => {
  assert.equal(existsSync(new URL("../../docs/Demo/AutoLab_Static_Demo.html", import.meta.url)), true);
  assert.match(guide, /规则自动优化/);
  assert.match(guide, /Word 截图/);
  assert.match(guide, /不建议.*现场临时安装/);
});
