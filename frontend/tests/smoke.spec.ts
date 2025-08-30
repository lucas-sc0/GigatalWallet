import { test, expect } from '@playwright/test';

test('home page renders', async ({ page }) => {
  await page.goto('/');           // uses baseURL below
  await expect(page.locator('body')).toBeVisible();
});
