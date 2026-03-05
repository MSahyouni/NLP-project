/**
 * E2E — المستشار الذكي (Autopilot) ومسارات AI
 * التحقق من أن واجهة المستشار تُفتح وأن واجهات API تستجيب (مع fallback عند غياب المفتاح).
 * تشغيل: npx playwright test tests/e2e/autopilot-ai.spec.js --config playwright.config.js
 * ملاحظة: اختبارات المتصفح تتطلب تثبيت المتصفحات أولاً: npx playwright install
 */
const { test, expect } = require('@playwright/test');

test.describe('المستشار الذكي و AI', () => {
  test('صفحة الواجهة تُحمّل وتحتوي زر المستشار الذكي', async ({ page }) => {
    const res = await page.goto('/ui');
    expect(res.status()).toBeLessThan(500);
    await expect(page.locator('#btn-autopilot')).toBeVisible();
    await expect(page.locator('#btn-autopilot')).toContainText(/المستشار|اقتراحات/);
  });

  test('فتح نافذة المستشار الذكي وإغلاقها', async ({ page }) => {
    await page.goto('/ui');
    await expect(page.locator('#autopilot-modal')).not.toHaveClass(/open/);
    await page.click('#btn-autopilot');
    await expect(page.locator('#autopilot-modal')).toHaveClass(/open/);
    await expect(page.locator('#autopilot-run')).toBeVisible();
    await page.click('#autopilot-close');
    await expect(page.locator('#autopilot-modal')).not.toHaveClass(/open/);
  });

  test('نافذة المستشار تحتوي على حقل الساعات وزر التوليد', async ({ page }) => {
    await page.goto('/ui');
    await page.click('#btn-autopilot');
    await expect(page.locator('#autopilot-hours')).toBeVisible();
    await expect(page.locator('#autopilot-run')).toBeVisible();
    await expect(page.locator('#autopilot-apply')).toBeVisible();
  });

  test('Autopilot status API يستجيب', async ({ request }) => {
    const res = await request.get('/api/autopilot/status');
    expect(res.status()).toBeLessThan(500);
    if (res.ok()) {
      const body = await res.json();
      expect(body).toHaveProperty('enabled');
      expect(body).toHaveProperty('mode');
    }
  });

  test('AI health API يستجيب (200 أو 401 عند تفعيل المصادقة)', async ({ request }) => {
    const res = await request.get('/api/ai/health');
    expect(res.status()).toBeLessThan(500);
    if (res.ok()) {
      const body = await res.json();
      expect(body).toHaveProperty('status');
      expect(body).toHaveProperty('embeddings');
      expect(body.embeddings).toHaveProperty('available');
      expect(body).toHaveProperty('provider');
    }
  });
});
