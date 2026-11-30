// Category / programme colours. Each key maps to one of eight muted palette entries defined as
// CSS variables in index.css (--tt-c1…c8, with dark-mode values), so text stays readable in both themes.
const COUNT = 8
export function colorIndex(key) {
  let h = 0
  for (const ch of String(key || '')) h = (h * 31 + ch.charCodeAt(0)) >>> 0
  return h % COUNT
}
const vars = (key) => {
  const n = colorIndex(key) + 1
  return { bg: `var(--tt-c${n}-bg)`, bd: `var(--tt-c${n}-bd)`, fg: `var(--tt-c${n}-fg)` }
}
export function chipStyle(key) {
  const c = vars(key)
  return { backgroundColor: c.bg, color: c.fg }
}
export function cardStyle(key) {
  const c = vars(key)
  return { backgroundColor: c.bg, color: c.fg, borderColor: c.bd }
}
// for .tt-chip: sets --c-bg/--c-bd/--c-fg so state classes (clash) can override them
export function chipVars(key) {
  const c = vars(key)
  return { '--c-bg': c.bg, '--c-bd': c.bd, '--c-fg': c.fg }
}
