// Course Plan: the viewer chooses which columns stay pinned on the left while scrolling sideways.
import { expect, test } from '@playwright/test'
import { call, login } from './helpers.js'

test.describe.configure({ mode: 'serial' })

let page
let campus
let plan

test.beforeAll(async ({ browser }) => {
  page = await browser.newPage({ viewport: { width: 1280, height: 800 } })
  await login(page)
  const h = Math.random().toString(36).slice(2, 7).toUpperCase()
  campus = (await call(page, 'frappe.client.insert', { doc: { doctype: 'TT Campus', campus_name: `_E2E Campus ${h}` } })).name
  plan = await call(page, 'timetable_app.api.data_io.create_plan', { plan_name: `_E2E Term ${h}`, campus })
  // start from the page's defaults
  await page.evaluate(() => Object.keys(localStorage).filter((k) => k.endsWith(':course-plan')).forEach((k) => localStorage.removeItem(k)))
})

test.afterAll(async () => {
  if (plan) await call(page, 'frappe.client.delete', { doctype: 'TT Plan', name: plan }).catch((e) => console.warn(e.message))
  if (campus) await call(page, 'timetable_app.api.master_data.delete_campus', { campus }).catch((e) => console.warn(e.message))
  await page.close()
})

const open = async () => {
  await page.goto(`/timetable/plans/${encodeURIComponent(plan)}/sections`)
  await expect(page.locator('thead th').first()).toBeVisible()
}
// header labels in order, and the sticky ones with their left offset and width
async function headers() {
  return page.locator('thead th').evaluateAll((ths) => ths.map((th) => ({
    label: th.innerText.trim(),
    sticky: th.style.position === 'sticky',
    left: parseFloat(th.style.left) || 0,
    x: th.offsetLeft,
    width: th.offsetWidth,
  })))
}
const pinned = async () => (await headers()).filter((h) => h.sticky).map((h) => h.label)
// each pinned column sits right after the one before it: no gap, no overlap
async function expectFlush() {
  const all = await headers()
  const sticky = all.filter((h) => h.sticky)
  const origin = all[0].x
  let left = 0
  for (const h of sticky) {
    expect(Math.abs(h.left - left)).toBeLessThanOrEqual(1)
    expect(Math.abs(h.x - origin - h.left)).toBeLessThanOrEqual(1)
    left += h.width
  }
}
const chooser = () => page.getByRole('button', { name: /^Columns \d+\/\d+$/ })

test('SI no and Course_ID are pinned by default', async () => {
  await open()
  await expect.poll(pinned).toEqual(['SI no', 'Course_ID'])
  await expectFlush()
})

test('pin a column from the Columns chooser; it moves left and is remembered', async () => {
  await chooser().click()
  await expect(page.getByText('Pinned on the left: SI no, Course_ID')).toBeVisible()
  await page.getByRole('button', { name: 'Pin category' }).click()
  await expect(page.getByText('Pinned on the left: SI no, Course_ID, category')).toBeVisible()
  await page.getByRole('button', { name: 'Done' }).click()
  await expect.poll(pinned).toEqual(['SI no', 'Course_ID', 'category'])
  await expectFlush()

  await page.reload()
  await expect(page.locator('thead th').first()).toBeVisible()
  await expect.poll(pinned).toEqual(['SI no', 'Course_ID', 'category'])
})

test('pinned columns stay put while scrolling sideways', async () => {
  const box = page.locator('.tt-scroll.overflow-auto').first()
  await box.evaluate((el) => (el.scrollLeft = 400))
  const th = page.locator('thead th', { hasText: 'category' })
  const boxX = (await box.boundingBox()).x
  const before = await headers()
  const expected = before.find((h) => h.label === 'category').left
  expect(Math.abs((await th.boundingBox()).x - boxX - expected)).toBeLessThanOrEqual(2)
  await expect(th).toHaveClass(/tt-sticky-edge/)
  await box.evaluate((el) => (el.scrollLeft = 0))
})

test('unpin from the header, pin from the header menu', async () => {
  await page.getByRole('button', { name: 'Unpin category' }).click()
  await expect.poll(pinned).toEqual(['SI no', 'Course_ID'])

  await page.getByRole('button', { name: 'Filter faculty_id' }).click()
  await page.getByRole('button', { name: 'Pin on the left' }).click()
  await expect.poll(pinned).toEqual(['SI no', 'Course_ID', 'faculty_id'])
  await expectFlush()
})

test('pinning a hidden column shows it; hiding a pinned column unpins it', async () => {
  await chooser().click()
  await page.getByRole('button', { name: 'Pin credits' }).click()
  await expect(page.getByText('Pinned on the left: SI no, Course_ID, faculty_id, Credits')).toBeVisible()
  await page.getByRole('button', { name: 'Done' }).click()
  // shown, and moved to the left with the other pinned columns
  await expect.poll(async () => (await headers()).map((h) => h.label).slice(0, 4)).toEqual(['SI no', 'Course_ID', 'faculty_id', 'Credits'])
  await expect(page.getByRole('button', { name: 'Unpin Credits' })).toBeVisible()

  await chooser().click()
  await page.getByRole('checkbox', { name: 'Credits' }).uncheck()
  await page.getByRole('button', { name: 'Done' }).click()
  const labels = (await headers()).map((h) => h.label)
  expect(labels).not.toContain('Credits')
  await expect.poll(pinned).toEqual(['SI no', 'Course_ID', 'faculty_id'])
})

test('offsets match the real widths when the table is stretched to fill the screen', async () => {
  await page.setViewportSize({ width: 1900, height: 900 })
  await chooser().click()
  for (const name of ['theory_durations', 'lab_durations', 'required_room_capacity']) {
    await page.getByRole('checkbox', { name }).uncheck()
  }
  await page.getByRole('button', { name: 'Done' }).click()
  await expectFlush()
})

test('on a narrow screen, pins that do not fit scroll with the rest and the chooser says so', async () => {
  await page.setViewportSize({ width: 820, height: 800 })
  await chooser().click()
  for (const name of ['Pin section_number', 'Pin Course_Title', 'Pin category']) await page.getByRole('button', { name }).click()
  await expect(page.getByText(/pinned columns? do(es)? not fit on this screen/)).toBeVisible()
  await page.getByRole('button', { name: 'Done' }).click()
  const box = await page.locator('.tt-scroll.overflow-auto').first().evaluate((el) => el.clientWidth)
  const stickyWidth = (await headers()).filter((h) => h.sticky).reduce((n, h) => n + h.width, 0)
  expect(stickyWidth).toBeLessThanOrEqual(box * 0.6 + 1)
  await expectFlush()
})

test('Reset pins the page defaults again', async () => {
  await page.setViewportSize({ width: 1280, height: 800 })
  await chooser().click()
  await page.getByRole('button', { name: 'Reset' }).click()
  await expect(page.getByText('Pinned on the left: SI no, Course_ID')).toBeVisible()
  await page.getByRole('button', { name: 'Done' }).click()
  await expect.poll(pinned).toEqual(['SI no', 'Course_ID'])
  await page.reload()
  await expect(page.locator('thead th').first()).toBeVisible()
  await expect.poll(pinned).toEqual(['SI no', 'Course_ID'])
})
