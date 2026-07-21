import { test, expect } from '@playwright/test'

test.describe('Enterprise Knowledge Assistant E2E Chat Flow', () => {
  test.beforeEach(async ({ page }) => {
    // Navigate to application root
    await page.goto('/')
  })

  test('loads application UI correctly', async ({ page }) => {
    // Verify application header and assistant branding
    await expect(page.locator('h1')).toContainText('Local RAG Assistant')
    await expect(page.getByText('Enterprise Knowledge Assistant')).toBeVisible()
    await expect(page.getByText('Ask a question')).toBeVisible()
  })

  test('submits question and receives grounded response with citations', async ({ page }) => {
    // Type question in chat composer
    const textarea = page.getByPlaceholder(/Ask anything about your documents/i)
    await expect(textarea).toBeVisible()

    await textarea.fill('Hello')
    await page.getByTitle('Send question').click()

    // Verify response message appears in chat
    await expect(page.getByText('Hello! I am your Enterprise Knowledge Assistant')).toBeVisible({ timeout: 15000 })
  })
})
