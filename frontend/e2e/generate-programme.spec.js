// Generate a timetable for one programme: a programme-only draft, then a re-run that keeps the other programme.
// Needs a background worker on the site (generation runs as a job).
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { expect, test } from '@playwright/test'
import { call, login } from './helpers.js'

const here = path.dirname(fileURLToPath(import.meta.url))
const FIXTURE = path.join(here, 'fixtures', 'two_programmes.xlsx') // MA101 (programme MA) and UG101 (programme UG), 2 sessions each

test.describe.configure({ mode: 'serial' })
test.setTimeout(120_000)

let page
let campus
let plan
let fullVersion

async function waitForRun(version) {
  await expect
    .poll(async () => (await call(page, 'timetable_app.api.scheduler.get_progress', { version }, 'GET')).run_status, { timeout: 90_000, intervals: [1000] })
    .toMatch(/Completed|Failed|Cancelled/)
  return call(page, 'timetable_app.api.review.get_version', { version }, 'GET')
}

// frappe-ui Select is a combobox: open it, then choose the option
async function pick(label, option) {
  await page.getByRole('combobox', { name: label }).click()
  await page.getByRole('option', { name: option }).click()
}

async function generateFromPage({ label, programme, keep }) {
  await page.goto(`/timetable/plans/${encodeURIComponent(plan)}/generate`)
  await page.getByRole('button', { name: 'Run check' }).click()
  await expect(page.getByText('Ready to generate')).toBeVisible()
  await page.getByLabel('Version name').fill(label)
  await page.getByLabel('Time limit (minutes)').fill('1')
  await pick('Programme', new RegExp(`^${programme} ·`))
  if (keep) await pick('Other programmes', keep)
  const started = page.waitForResponse((r) => r.url().includes('timetable_app.api.scheduler.generate'))
  await page.getByRole('button', { name: 'Generate', exact: true }).click()
  const version = (await (await started).json()).message
  expect(version).toBeTruthy()
  return version
}

test.beforeAll(async ({ browser }) => {
  page = await browser.newPage()
  await login(page)
  const h = Math.random().toString(36).slice(2, 7).toUpperCase()
  campus = (await call(page, 'frappe.client.insert', { doc: { doctype: 'TT Campus', campus_name: `_E2E Campus ${h}` } })).name
  plan = await call(page, 'timetable_app.api.data_io.create_plan', { plan_name: `_E2E Term ${h}`, campus, start_date: '2027-01-18', end_date: '2027-05-08' })
  const csrf = await page.evaluate(() => window.csrf_token)
  const up = await page.request.post('/api/method/upload_file', {
    headers: { 'X-Frappe-CSRF-Token': csrf },
    multipart: { file: { name: 'two_programmes.xlsx', mimeType: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet', buffer: (await import('node:fs')).readFileSync(FIXTURE) }, is_private: '1' },
  })
  expect(up.ok()).toBeTruthy()
  await call(page, 'timetable_app.api.data_io.import_workbook', { plan, file_url: (await up.json()).message.file_url })
})

test.afterAll(async () => {
  if (plan) {
    for (const v of (await call(page, 'timetable_app.api.review.list_versions', { plan }, 'GET').catch(() => [])) || []) {
      await call(page, 'frappe.client.delete', { doctype: 'TT Version', name: v.name }).catch((e) => console.warn(e.message))
    }
    await call(page, 'frappe.client.delete', { doctype: 'TT Plan', name: plan }).catch((e) => console.warn(e.message))
  }
  if (campus) await call(page, 'timetable_app.api.master_data.delete_campus', { campus }).catch((e) => console.warn(e.message))
  await page.close()
})

test('a programme-only run schedules just that programme and cannot be submitted', async () => {
  const version = await generateFromPage({ label: 'MA only', programme: 'MA' })
  const v = await waitForRun(version)
  expect(v.run_status, v.error).toBe('Completed')
  expect(v.programme).toBe('MA')
  const { entries } = await call(page, 'timetable_app.api.review.get_entries', { version }, 'GET')
  expect(new Set(entries.map((e) => e.course_code))).toEqual(new Set(['MA101']))

  await page.goto(`/timetable/plans/${encodeURIComponent(plan)}/versions`)
  await expect(page.getByText('MA only', { exact: false }).first()).toBeVisible()
  await expect(page.getByText('· MA only')).toBeVisible()
  await expect(call(page, 'timetable_app.api.review.submit_version', { version })).rejects.toThrow(/holds only programme MA/)
})

test('re-generating one programme keeps the other where it was', async () => {
  fullVersion = await call(page, 'timetable_app.api.scheduler.generate', { plan, label: 'Full run', time_limit: 1 })
  expect((await waitForRun(fullVersion)).run_status).toBe('Completed')

  const version = await generateFromPage({ label: 'MA again', programme: 'MA', keep: 'Keep from Full run' })
  const v = await waitForRun(version)
  expect(v.run_status, v.error).toBe('Completed')
  expect([v.programme, v.keep_from, v.hard_issues, v.entries_count]).toEqual(['MA', fullVersion, 0, 4])

  const where = async (ver) => (await call(page, 'timetable_app.api.review.get_entries', { version: ver }, 'GET')).entries
    .filter((e) => e.course_code === 'UG101').map((e) => `${e.day_index}:${e.slot_index}:${e.room_id}`).sort()
  expect(await where(version)).toEqual(await where(fullVersion))

  await page.goto(`/timetable/plans/${encodeURIComponent(plan)}/versions`)
  await expect(page.getByText('· MA re-generated')).toBeVisible()
})
