import { test, expect } from '@playwright/test';

test('homepage displays title (positive)', async ({ page }) => {
  await page.goto('/');
  // Assert title which is present even when an auth overlay is shown.
  await expect(page).toHaveTitle(/Gigatal Wallet/i);
});
