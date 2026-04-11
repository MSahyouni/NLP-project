import { expect, test } from "@playwright/test";

test.describe("Dashboard flows", () => {
  test("loads dashboard shell and incidents section", async ({ page }) => {
    await page.goto("/");

    await expect(page.getByTestId("dashboard-title")).toBeVisible();
    await expect(page.getByTestId("incidents-section")).toBeVisible();
    await expect(page.getByText(/health:/)).toBeVisible();
  });

  test("opens search modal and selects a fallback result", async ({ page }) => {
    await page.goto("/", { waitUntil: "networkidle" });

    await page.getByTestId("open-search-modal").click();
    await expect(page.getByTestId("search-modal")).toBeVisible();

    await page.getByTestId("search-input").fill("تشغيلي");
    // Wait for debounce + results render, then click the first result button
    await expect(page.getByRole("button", { name: /تشغيلي/i }).first()).toBeVisible({ timeout: 5000 });
    await page.getByRole("button", { name: /تشغيلي/i }).first().click();

    await expect(page.getByTestId("selected-search-result")).toBeVisible();
    await expect(page).toHaveURL(/#incidents|#overview/);
  });

  test("system status notice is always rendered on page load", async ({ page }) => {
    await page.goto("/");

    const notice = page.getByTestId("system-notice");
    await expect(notice).toBeVisible();
    // Must contain the status span with Arabic message text
    await expect(notice.locator("span").first()).toBeVisible();
  });

  test("time-range selector switches active button", async ({ page }) => {
    await page.goto("/");

    const apiPanel = page.getByTestId("api-panel");
    await expect(apiPanel).toBeVisible();

    // Default is 24h
    await expect(page.getByTestId("time-range-24h")).toHaveAttribute("aria-pressed", "true");
    await expect(page.getByTestId("time-range-7d")).toHaveAttribute("aria-pressed", "false");

    // Switch to week view
    await page.getByTestId("time-range-7d").click();

    await expect(page.getByTestId("time-range-7d")).toHaveAttribute("aria-pressed", "true");
    await expect(page.getByTestId("time-range-24h")).toHaveAttribute("aria-pressed", "false");
    await expect(page.getByTestId("time-range-1h")).toHaveAttribute("aria-pressed", "false");
  });

  test("time-range 1h button activates and deactivates correctly", async ({ page }) => {
    await page.goto("/");

    await page.getByTestId("time-range-1h").click();
    await expect(page.getByTestId("time-range-1h")).toHaveAttribute("aria-pressed", "true");
    await expect(page.getByTestId("time-range-24h")).toHaveAttribute("aria-pressed", "false");

    // Switch back to 24h
    await page.getByTestId("time-range-24h").click();
    await expect(page.getByTestId("time-range-24h")).toHaveAttribute("aria-pressed", "true");
    await expect(page.getByTestId("time-range-1h")).toHaveAttribute("aria-pressed", "false");
  });

  test("api panel stays visible when backend calls fail during client refresh", async ({ page }) => {
    await page.goto("/");

    // Panel must be present before we start intercepting
    await expect(page.getByTestId("api-panel")).toBeVisible();

    // Intercept all client-side calls to the backend and return 503
    await page.route("http://127.0.0.1:8000/**", (route) =>
      route.fulfill({
        status: 503,
        contentType: "application/json",
        body: JSON.stringify({ detail: "Service Unavailable" }),
      })
    );

    // Trigger a client-side re-poll by switching the time range
    await page.getByTestId("time-range-1h").click();

    // Panel must still be rendered — no crash, no unmount
    await expect(page.getByTestId("api-panel")).toBeVisible();

    // Status bar must remain visible (graceful degradation UI)
    await expect(page.getByTestId("system-notice")).toBeVisible();
  });
});
