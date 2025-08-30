import { test, expect } from '@playwright/test';

test('homepage displays title (positive)', async ({ page }) => {
  await page.goto('/');
  // Verify expected UI text that exists in the app
  await expect(page.locator('body')).toContainText('Digital Wallet Frontend');
});
