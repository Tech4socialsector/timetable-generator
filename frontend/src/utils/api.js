import { call, toast } from 'frappe-ui'

export function errorMessage(e) {
  if (!e) return 'Something went wrong'
  const msgs = e.messages?.filter(Boolean)
  if (msgs?.length) return stripHtml(msgs[msgs.length - 1])
  return stripHtml(e.message || String(e))
}

export function stripHtml(s) {
  const div = document.createElement('div')
  div.innerHTML = String(s ?? '')
  return div.textContent || div.innerText || ''
}

// call() that shows a toast on failure and re-throws
export async function api(method, args = {}, { silent = false } = {}) {
  try {
    return await call(method, args)
  } catch (e) {
    if (!silent) toast.error(errorMessage(e))
    throw e
  }
}

export function download(method, args = {}) {
  const qs = new URLSearchParams(args).toString()
  window.open(`/api/method/${method}${qs ? `?${qs}` : ''}`, '_blank')
}

// POST a whitelisted method that sends a file back (frappe "download" response) and save it
export async function downloadPost(method, args = {}, filename = 'download.xlsx') {
  const res = await fetch(`/api/method/${method}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-Frappe-CSRF-Token': window.csrf_token || '' },
    body: JSON.stringify(args),
  })
  if (!res.ok) {
    let msg = `Download failed (${res.status})`
    try {
      const body = await res.json()
      msg = stripHtml(JSON.parse(body._server_messages || '[]').map((m) => JSON.parse(m).message).join(' ') || body.exception || msg)
    } catch {
      // not JSON
    }
    toast.error(msg)
    throw new Error(msg)
  }
  const cd = res.headers.get('Content-Disposition') || ''
  const name = /filename="?([^";]+)"?/.exec(cd)?.[1] || filename
  const url = URL.createObjectURL(await res.blob())
  const a = Object.assign(document.createElement('a'), { href: url, download: name })
  document.body.appendChild(a)
  a.click()
  a.remove()
  URL.revokeObjectURL(url)
}
