// import { test, expect } from '@playwright/test';

// test('homepage contains a non-existent element (negative)', async ({ page }) => {
//   await page.goto('/');
//   // This assertion is intentionally wrong to produce a test failure in CI
//   await expect(page.locator('body')).toContainText('THIS STRING DOES NOT EXIST');
// });

import { test, expect } from '@playwright/test';

test('homepage displays title (positive)', async ({ page }) => {
  await page.goto('/');
  // Use document title to avoid transient auth overlay interfering with text checks.
  await expect(page).toHaveTitle(/Gigatal Wallet/i);
});
