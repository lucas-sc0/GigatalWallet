import { test, expect } from '@playwright/test';

test('homepage displays title', async ({ page }) => {
  await page.goto('/');
  // Use the document title which is static and not affected by authentication
  // flows that may show a transient "Signing you in…" overlay.
  await expect(page).toHaveTitle(/Gigatal Wallet/i);
});
