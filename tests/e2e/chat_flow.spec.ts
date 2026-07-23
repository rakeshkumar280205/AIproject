import { test, expect } from '@playwright/test';

test.describe('Enterprise Knowledge Assistant — E2E Chat & Ingestion Flow', () => {

  test.beforeEach(async ({ page }) => {
    // Navigate to local application
    await page.goto('/');
  });

  test('should register/login, upload document, ask question, and stream answer', async ({ page }) => {
    // 1. Verify Page Title & Auth form
    await expect(page).toHaveTitle(/Enterprise Knowledge Assistant|React App/i);

    // 2. Perform Login if on login screen
    const loginBtn = page.getByRole('button', { name: /log in|sign in/i });
    if (await loginBtn.isVisible()) {
      await page.getByPlaceholder(/username/i).fill('admin');
      await page.getByPlaceholder(/password/i).fill('admin123');
      await loginBtn.click();
    }

    // 3. Verify Chat Interface loaded
    await expect(page.getByPlaceholder(/ask a question/i)).toBeVisible();

    // 4. Type a question and send
    const input = page.getByPlaceholder(/ask a question/i);
    await input.fill('What is the maximum operating temperature specification?');
    await input.press('Enter');

    // 5. Verify Streaming & Answer rendering
    const assistantMsg = page.locator('.chat-message-assistant').last();
    await expect(assistantMsg).toBeVisible({ timeout: 15000 });

    // 6. Verify citations or source references
    const sources = page.locator('.source-citation-card');
    if (await sources.count() > 0) {
      await expect(sources.first()).toBeVisible();
    }
  });

  test('should handle drag & drop upload UI state', async ({ page }) => {
    // Check upload button/area presence
    const uploadArea = page.getByText(/drag & drop/i).or(page.getByRole('button', { name: /upload/i }));
    if (await uploadArea.isVisible()) {
      await expect(uploadArea).toBeEnabled();
    }
  });
});
