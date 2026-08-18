import { expect, test, type Page, type Route } from "@playwright/test";

import {
  historyFixture,
  historyDetailFixture,
  designSnapshotFixture,
  llmFixture,
  navigationFixture,
  resultFixture,
  runStatusFixture,
  setupSessionFixture,
  summaryFixture,
  visualRunId,
  workspaceFixture,
} from "./fixtures";

async function json(route: Route, value: unknown, status = 200) {
  await route.fulfill({ status, contentType: "application/json", body: JSON.stringify(value) });
}

async function installFixedApi(page: Page) {
  await page.route("**/api/**", async (route) => {
    const url = new URL(route.request().url());
    const path = url.pathname;
    if (!path.startsWith("/api/")) return route.continue();
    if (path === "/api/experiments/navigation-summary") return json(route, navigationFixture);
    if (path === "/api/experiments") return json(route, historyFixture);
    if (path === `/api/experiments/${visualRunId}`) return json(route, historyDetailFixture);
    if (path === `/api/experiments/${visualRunId}/design-snapshot`) return json(route, designSnapshotFixture);
    if (path === "/api/settings/llm") return json(route, llmFixture);
    if (path === "/api/workspace/inventory") return json(route, workspaceFixture);
    if (path === `/api/run/${visualRunId}`) return json(route, runStatusFixture);
    if (path === `/api/run/${visualRunId}/result`) return json(route, resultFixture);
    if (path === `/api/run/${visualRunId}/summary`) return json(route, summaryFixture);
    if (path === "/api/settings/model-capabilities") return json(route, { items: [] });
    if (path.endsWith("/reports") || path.endsWith("/exports") || path.endsWith("/suggestions") || path.endsWith("/code-previews")) return json(route, []);
    if (path.includes("reproducibility-manifest") || path.includes("deployment-validation") || path.includes("/evaluation/")) return json(route, { detail: "视觉回归固定数据未提供该高级证据。" }, 404);
    return json(route, { detail: `未配置的视觉回归接口：${path}` }, 404);
  });
}

async function openFixture(page: Page) {
  const pageErrors: string[] = [];
  page.on("pageerror", (error) => pageErrors.push(error.message));
  await installFixedApi(page);
  await page.addInitScript((session) => {
    localStorage.clear();
    localStorage.setItem("autolab.setup-v2.session", JSON.stringify(session));
  }, setupSessionFixture);
  await page.goto("/");
  await page.waitForTimeout(250);
  if (!(await page.locator(".app-shell").count())) {
    throw new Error(`视觉回归页面未挂载：${pageErrors.join(" | ") || (await page.locator("body").innerText())}`);
  }
}

async function assertStablePage(page: Page, heading: RegExp) {
  await expect(page.getByRole("heading", { level: 1, name: heading })).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
  await expect(page).toHaveScreenshot({ fullPage: true });
}

test.beforeEach(async ({ page }) => {
  await openFixture(page);
});

test("实验设计", async ({ page }) => {
  await page.getByText("实验设计", { exact: true }).first().click();
  await assertStablePage(page, /查看实验设计/);
});

test("详细方案", async ({ page }) => {
  await page.getByText("详细方案", { exact: true }).first().click();
  await assertStablePage(page, /检查实验方案/);
});

test("运行", async ({ page }) => {
  await assertStablePage(page, /实验已完成/);
});

test("结果", async ({ page }) => {
  await page.getByText("结果", { exact: true }).first().click();
  await expect(page.getByRole("tab")).toHaveCount(4);
  await assertStablePage(page, /视觉回归_超长分类实验名称/);
});

test("实验中心", async ({ page }) => {
  await page.getByText("实验中心", { exact: true }).first().click();
  await expect(page.locator(".history-experiment-table tbody tr")).toHaveCount(historyFixture.items.length);
  await assertStablePage(page, /实验中心/);
});

test("设置", async ({ page }) => {
  await page.getByText("设置", { exact: true }).first().click();
  await expect(page.getByText("本地数据占用", { exact: true })).toBeVisible();
  await assertStablePage(page, /工作区设置/);
});

test("核心操作支持键盘焦点和最小触达区域", async ({ page }, testInfo) => {
  test.skip(testInfo.project.name === "mobile-375", "移动端由触控布局截图覆盖");
  await page.getByText("设置", { exact: true }).first().click();
  const actions = page.locator("main button:visible, main summary:visible");
  const count = await actions.count();
  expect(count).toBeGreaterThan(0);
  const undersized = await actions.evaluateAll((nodes) =>
    nodes
      .map((node) => ({
        element: node.tagName.toLowerCase(),
        label: (node.textContent ?? "").trim().replace(/\s+/g, " ").slice(0, 80),
        className: node.getAttribute("class") ?? "",
        height: Math.round(node.getBoundingClientRect().height),
      }))
      .filter(({ height }) => height < 44),
  );
  expect(undersized).toEqual([]);
  await page.locator("body").press("Tab");
  expect(await page.evaluate(() => document.activeElement !== document.body)).toBe(true);
});

test("实验中心在桌面缩放等效宽度下不产生页面溢出", async ({ page }, testInfo) => {
  test.skip(testInfo.project.name !== "desktop-1024", "仅在 1024 基准模拟 125% 与 150% 缩放");
  await page.getByText("实验中心", { exact: true }).first().click();
  for (const viewport of [{ width: 819, height: 614 }, { width: 683, height: 512 }]) {
    await page.setViewportSize(viewport);
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
    const resultColumnVisible =
      (await page.getByRole("columnheader", { name: "最佳结果" }).isVisible()) ||
      (await page.locator('[data-label="最佳结果"]:visible').first().isVisible());
    expect(resultColumnVisible).toBe(true);
  }
});
