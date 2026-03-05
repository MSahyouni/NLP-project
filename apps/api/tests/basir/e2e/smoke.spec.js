/**
 * E2E Smoke — التحقق من أن التطبيق يعمل والصفحة الرئيسية تُحمّل
 * تشغيل: npx playwright test --config playwright.config.js
 */
const { test, expect } = require('@playwright/test');

test.describe('Basir-OSINT Smoke', () => {
  test('health endpoint returns 200', async ({ request }) => {
    const res = await request.get('/health');
    expect(res.ok()).toBeTruthy();
    const body = await res.json();
    expect(body.status).toBe('healthy');
  });

  test('root serves UI or redirects', async ({ page }) => {
    const res = await page.goto('/');
    expect(res.status()).toBeLessThan(500);
  });

  test('static assets exist', async ({ request }) => {
    const res = await request.get('/css/style.css');
    expect(res.ok()).toBeTruthy();
  });
});
