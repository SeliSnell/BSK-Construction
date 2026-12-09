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
}

test.describe('synthetic representative-role UAT (read-only)', () => {
  test('executive reviews the portfolio and project register', async ({ page }) => {
    await signIn(page, 'demo.executive')
    await expect(page.getByText('Synthetic demo workspace')).toBeVisible()
    await expect(page.getByRole('heading', { name: 'Construction operations' })).toBeVisible()
    await openModule(page, 'Projects')
    await expect(page.getByRole('heading', { name: 'Projects', level: 1 })).toBeVisible()
    await expect(page.getByText('4 records')).toBeVisible()
  })

  test('project manager reviews submitted site reports', async ({ page }) => {
    await signIn(page, 'demo.manager')
    await openModule(page, 'Site Operations')
    await expect(page.getByRole('heading', { name: 'Site operations', level: 1 })).toBeVisible()
    await expect(page.locator('.site-report-table tbody tr').first()).toBeVisible()
    await page.getByLabel('Filter reports by status').selectOption('submitted')
    await expect(page.locator('.site-report-table tbody tr').first()).toBeVisible()
    await expect(page.getByRole('alert')).toHaveCount(0)
  })

  test('site engineer can start a project-scoped site report', async ({ page }) => {
    await signIn(page, 'demo.engineer')
    await openModule(page, 'Site Operations')
    await expect(page.getByRole('heading', { name: 'Site operations', level: 1 })).toBeVisible()
    await expect(page.getByRole('button', { name: 'New site report' })).toBeVisible()
    await expect(page.locator('.site-report-table tbody tr').first()).toBeVisible()
    await expect(page.getByRole('alert')).toHaveCount(0)
  })

  test('procurement reviewer opens the material approval queue', async ({ page }) => {
    await signIn(page, 'demo.procurement')
    await openModule(page, 'Approvals')
    const materialTab = page.getByRole('tab', { name: /Material requests/ })
    await expect(materialTab).toBeVisible()
    await materialTab.click()
    await expect(page.getByRole('heading', { name: 'Material requests awaiting review' })).toBeVisible()
    await expect(page.getByRole('button', { name: 'Approve request' }).first()).toBeVisible()
    await expect(page.getByRole('button', { name: 'Return request' }).first()).toBeVisible()
  })

  test('finance reviewer opens an approval for review without deciding it', async ({ page }) => {
    await signIn(page, 'demo.finance')
    await openModule(page, 'Finance')
    const queueTab = page.getByRole('tab', { name: 'Approval queue', exact: true })
    await expect(queueTab).toBeVisible()
    await queueTab.click()
    await expect(page.getByRole('heading', { name: 'Approval queue', level: 2 })).toBeVisible()
    const reviewButton = page.getByRole('button', { name: 'Review request' }).first()
    await expect(reviewButton).toBeVisible()
    await reviewButton.click()
    await expect(page.getByRole('button', { name: 'Approve' }).first()).toBeVisible()
    await expect(page.getByRole('button', { name: /Return/ }).first()).toBeVisible()
  })

  test('contractor reviews its assigned contract and draft progress claim', async ({ page }) => {
    await signIn(page, 'demo.contractor')
    await openModule(page, 'Contractors')
    await expect(page.getByRole('heading', { name: 'Contractors', level: 1 })).toBeVisible()
    await expect(page.getByRole('button', { name: 'Add contract' })).toHaveCount(0)
    await page.getByRole('tab', { name: 'Progress claims' }).click()
    await expect(page.getByRole('heading', { name: 'Contractor progress claims' })).toBeVisible()
    await expect(page.getByRole('button', { name: 'New progress claim' })).toBeVisible()
    await expect(page.getByRole('button', { name: 'Submit' }).first()).toBeVisible()
    await expect(page.getByRole('alert')).toHaveCount(0)
  })
})
