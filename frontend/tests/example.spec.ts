import { test, expect } from '@playwright/test';

test('homepage displays title', async ({ page }) => {
  await page.goto('/');
  await expect(page.locator('body')).toContainText('Digital Wallet Frontend');
});
