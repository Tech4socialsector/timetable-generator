// Shared helpers for the end-to-end tests: log in, and call whitelisted methods as the logged-in user.

export async function login(page) {
  if (process.env.E2E_SID) {
    // Frappe accepts ?sid= and sets the session cookie from it
    const r = await page.goto(`/api/method/frappe.auth.get_logged_user?sid=${process.env.E2E_SID}`)
    if (!r.ok()) throw new Error('E2E_SID was not accepted')
  } else {
    if (!process.env.E2E_USER || !process.env.E2E_PASSWORD) throw new Error('Set E2E_USER and E2E_PASSWORD, or E2E_SID')
    const r = await page.request.post('/api/method/login', { form: { usr: process.env.E2E_USER, pwd: process.env.E2E_PASSWORD } })
    if (!r.ok()) throw new Error(`Login failed: ${r.status()}`)
  }
  await page.goto('/timetable/')
}

// POST/GET a whitelisted method with the page's session and CSRF token (from the app page's boot data)
export async function call(page, method, args = {}, httpMethod = 'POST') {
  const csrf = await page.evaluate(() => window.csrf_token)
  const opts = { headers: { 'X-Frappe-CSRF-Token': csrf, Accept: 'application/json' } }
  const url = `/api/method/${method}`
  const r = httpMethod === 'GET'
    ? await page.request.get(url, { ...opts, params: Object.fromEntries(Object.entries(args).map(([k, v]) => [k, typeof v === 'object' ? JSON.stringify(v) : v])) })
    : await page.request.post(url, { ...opts, data: args })
  const body = await r.json().catch(() => ({}))
  if (!r.ok()) throw new Error(`${method} failed (${r.status()}): ${JSON.stringify(body).slice(0, 400)}`)
  return body.message
}
