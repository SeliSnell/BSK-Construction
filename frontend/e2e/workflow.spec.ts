import { expect, test, type Page } from '@playwright/test'

const demoPassword = process.env.DEMO_PASSWORD ?? 'Demo-Access-2026'

async function signIn(page: Page, username: string) {
  await page.goto('/')
  await page.getByLabel('Username').fill(username)
  await page.getByLabel('Password').fill(demoPassword)
  await page.getByRole('button', { name: 'Sign in' }).click()
  await expect(page.getByRole('navigation', { name: 'Main navigation' })).toBeVisible()
}

async function openModule(page: Page, moduleName: string) {
  await page.getByRole('button', { name: moduleName, exact: true }).click()
  await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
}

test.describe('seeded construction workflows (read-only)', () => {
  test('executive opens the live portfolio and project register', async ({ page }) => {
    await signIn(page, 'demo.executive')

    await expect(page.getByText('Synthetic demo workspace')).toBeVisible()
    await expect(page.getByRole('heading', { name: 'Construction operations' })).toBeVisible()
    await expect(page.getByText('12 tasks across 4 projects')).toBeVisible()

    await openModule(page, 'Projects')
    await expect(page.getByRole('heading', { name: 'Projects', level: 1 })).toBeVisible()
    await expect(page.getByText('4 records')).toBeVisible()
    await expect(page.getByRole('button', { name: 'Demo Community Commercial Hub' })).toBeVisible()
  })

  test('manager opens seeded site reports and inspects status filtering', async ({ page }) => {
    await signIn(page, 'demo.manager')
    await openModule(page, 'Site Operations')

    await expect(page.getByRole('heading', { name: 'Site operations', level: 1 })).toBeVisible()
    await expect(page.getByRole('heading', { name: 'Site reports' })).toBeVisible()
    const reportRows = page.locator('.site-report-table tbody tr')
    await expect(reportRows.first()).toBeVisible()

    await page.getByLabel('Filter reports by status').selectOption('submitted')
    await expect(page.locator('.site-report-table tbody tr').first()).toBeVisible()
    await expect(page.getByRole('alert')).toHaveCount(0)
  })

  test('procurement reviewer opens submitted material requests without deciding them', async ({ page }) => {
    await signIn(page, 'demo.procurement')
    await openModule(page, 'Approvals')

    const materialTab = page.getByRole('tab', { name: /Material requests/ })
    await expect(materialTab).toBeVisible()
    await materialTab.click()
    await expect(page.getByRole('heading', { name: 'Material requests awaiting review' })).toBeVisible()
    await expect(page.getByText(/requests/).first()).toBeVisible()
    await expect(page.getByRole('button', { name: 'Approve request' }).first()).toBeVisible()
    await expect(page.getByRole('button', { name: 'Return request' }).first()).toBeVisible()
  })

  test('finance reviewer opens the approval queue and sees review controls', async ({ page }) => {
    await signIn(page, 'demo.finance')
    await openModule(page, 'Finance')

    const queueTab = page.getByRole('tab', { name: 'Approval queue', exact: true })
    await expect(queueTab).toBeVisible()
    await queueTab.click()
    await expect(page.getByRole('heading', { name: 'Approval queue', level: 2 })).toBeVisible()
    await expect(page.getByText(/requests$/).first()).toBeVisible()
    await page.getByRole('button', { name: 'Review request' }).first().click()
    await expect(page.getByRole('button', { name: 'Approve' }).first()).toBeVisible()
    await expect(page.getByRole('button', { name: /Return/ }).first()).toBeVisible()
  })
})
