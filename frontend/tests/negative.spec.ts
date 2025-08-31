// import { test, expect } from '@playwright/test';

// test('homepage contains a non-existent element (negative)', async ({ page }) => {
//   await page.goto('/');
//   // This assertion is intentionally wrong to produce a test failure in CI
//   await expect(page.locator('body')).toContainText('THIS STRING DOES NOT EXIST');
// });

import { test, expect } from '@playwright/test';

test('homepage displays title (positive)', async ({ page }) => {
  await page.goto('/');
  // Verify expected UI text that exists in the app
  await expect(page.locator('body')).toContainText('Digital Wallet Frontend');
});
