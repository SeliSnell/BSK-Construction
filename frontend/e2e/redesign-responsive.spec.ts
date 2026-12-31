import { expect, test, type Page } from '@playwright/test'

const demoPassword = process.env.DEMO_PASSWORD ?? 'Demo-Access-2026'

async function signIn(page: Page, username: string) {
  await page.goto('/')
  await page.getByLabel('Username').fill(username)
  await page.getByLabel('Password').fill(demoPassword)
  await page.getByRole('button', { name: 'Sign in' }).click()
}

test.describe('UX redesign dual-shell and workflows', () => {
  test('defaults to light theme and renders My Work and Activity on desktop', async ({ page }) => {
    await page.goto('/')
    await expect(page.locator('html')).toHaveAttribute('data-theme', 'light')

    await signIn(page, 'demo.executive')
    await expect(page.getByRole('navigation', { name: 'Main navigation' })).toBeVisible()
    await expect(page.getByRole('heading', { name: 'Construction operations' })).toBeVisible()

    await page.getByRole('button', { name: 'My Work', exact: true }).click()
    await expect(page.getByRole('heading', { name: 'My Work', level: 1 })).toBeVisible()

    await page.getByRole('button', { name: 'Activity', exact: true }).click()
    await expect(page.getByRole('heading', { name: 'Activity', level: 1 })).toBeVisible()
  })

  test('renders mobile bottom navigation, quick actions sheet, and guided field flows', async ({ page }) => {
    await page.setViewportSize({ width: 375, height: 812 })
    await signIn(page, 'demo.supervisor')

    const mobileNav = page.getByRole('navigation', { name: 'Mobile navigation' })
    await expect(mobileNav).toBeVisible()

    await page.getByRole('button', { name: 'Quick field actions' }).click()
    await expect(page.getByRole('dialog', { name: 'Quick Actions' })).toBeVisible()
    await page.getByRole('button', { name: /Submit daily site report/i }).click()

    await expect(page.getByRole('heading', { name: 'Site operations', level: 1 })).toBeVisible()
    await expect(page.getByRole('button', { name: 'Guided daily report' })).toBeVisible()
    await expect(page.getByRole('button', { name: 'Material usage' })).toBeVisible()
    await expect(page.getByRole('button', { name: 'Report issue' })).toBeVisible()
  })
})
