// Course list import → faculty added with every slot free → programme office marks a busy slot.
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { expect, test } from '@playwright/test'
import { call, login } from './helpers.js'

const here = path.dirname(fileURLToPath(import.meta.url))
const FIXTURE = path.join(here, 'fixtures', 'course_plan_two_courses.xlsx') // E2E101 → e2e.one@, E2E102 → e2e.two@

test.describe.configure({ mode: 'serial' })

let page
let campus
let plan

test.beforeAll(async ({ browser }) => {
  page = await browser.newPage()
  await login(page)
  const h = Math.random().toString(36).slice(2, 7).toUpperCase()
  campus = (await call(page, 'frappe.client.insert', { doc: { doctype: 'TT Campus', campus_name: `_E2E Campus ${h}` } })).name
  plan = await call(page, 'timetable_app.api.data_io.create_plan', { plan_name: `_E2E Term ${h}`, campus })
})

test.afterAll(async () => {
  // deleting the term removes its courses, categories and faculty; then the empty campus
  if (plan) await call(page, 'frappe.client.delete', { doctype: 'TT Plan', name: plan }).catch((e) => console.warn(e.message))
  if (campus) await call(page, 'timetable_app.api.master_data.delete_campus', { campus }).catch((e) => console.warn(e.message))
  await page.close()
})

test('sample template downloads from the Course list', async () => {
  await page.goto(`/timetable/plans/${encodeURIComponent(plan)}/sections`)
  await page.getByRole('button', { name: 'Import' }).click()
  const dialog = page.getByRole('dialog')
  await expect(dialog.getByText('Import courses')).toBeVisible()

  // the button opens the download in a new tab; wait for that tab's request
  const req = page.context().waitForEvent('request', (r) => r.url().includes('course_plan.download_template'))
  await dialog.getByRole('button', { name: 'Sample template' }).click()
  expect(new URL((await req).url()).searchParams.get('plan')).toBe(plan)

  const r = await page.request.get('/api/method/timetable_app.api.course_plan.download_template', { params: { plan } })
  expect(r.ok()).toBeTruthy()
  expect(r.headers()['content-disposition']).toContain('course_plan_template.xlsx')
  await dialog.getByRole('button', { name: 'Cancel' }).click()
})

test('importing courses adds faculty with every slot free', async () => {
  await page.goto(`/timetable/plans/${encodeURIComponent(plan)}/sections`)
  await page.getByRole('button', { name: 'Import' }).click()
  const dialog = page.getByRole('dialog')
  await dialog.locator('input[type="file"]').setInputFiles(FIXTURE)

  await expect(dialog.getByText('Course_Plan', { exact: true })).toBeVisible()
  const importBtn = dialog.getByRole('button', { name: 'Import 3 rows' }) // 2 courses + 1 category
  await expect(importBtn).toBeEnabled()
  await importBtn.click()

  await expect(dialog.getByText('Imported', { exact: true })).toBeVisible()
  await expect(dialog.getByText('2 faculty have every slot free')).toBeVisible()
  await dialog.getByRole('button', { name: 'Mark faculty busy slots' }).click()

  await expect(page).toHaveURL(/\/faculty$/)
  await expect(page.getByText('2 faculty have every slot free')).toBeVisible()
  await expect(page.getByText('To check', { exact: true })).toHaveCount(2)
})

test('marking a busy slot checks that faculty member', async () => {
  await page.getByText('e2e.one@example.edu').click()
  const panel = page.getByRole('dialog')
  const first = panel.locator('button[aria-label$=": available"]').first()
  const label = await first.getAttribute('aria-label')
  await first.click()
  await expect(panel.getByRole('button', { name: label.replace(': available', ': busy') })).toHaveText('Busy')
  await panel.getByRole('button', { name: 'Save' }).click()
  await expect(panel).toBeHidden()

  await expect(page.getByText('1 faculty member has every slot free')).toBeVisible()
  await expect(page.getByText('Checked', { exact: true })).toHaveCount(1)
  const saved = await call(page, 'frappe.client.get_value', { doctype: 'TT Faculty', filters: { plan, faculty_id: 'e2e.one@example.edu' }, fieldname: ['availability_checked'] }, 'GET')
  expect(saved.availability_checked).toBe(1)
})
