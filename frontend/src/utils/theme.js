// App appearance: two brand colours and a font, saved in TT Settings.
// Every other shade is derived here so text and buttons stay readable whatever colours are chosen.

export const DEFAULT_APPEARANCE = {
  app_name: 'Timetabling', logo: '', primary_color: '#5A7DFF', secondary_color: '#F5AB00', font_family: 'Merriweather', heading_font: 'Merriweather',
}

// quick picks in the settings dialog; the first of each is the Azim Premji University colour
export const PRESETS = {
  primary_color: ['#5A7DFF', '#920C24', '#3F51B5', '#00897B', '#2E7D32', '#7B1FA2', '#3D4659'],
  secondary_color: ['#F5AB00', '#F57C00', '#E5533D', '#D81B60', '#00ACC1', '#9E9D24', '#6D4C41'],
}

// font name -> [CSS stack, Google Fonts family query or null]
export const FONTS = {
  Merriweather: ["'Merriweather', Georgia, 'Times New Roman', serif", 'Merriweather:wght@300;400;700;900'],
  'IBM Plex Sans': ["'IBM Plex Sans', 'Segoe UI', system-ui, sans-serif", 'IBM+Plex+Sans:wght@400;500;600;700'],
  Inter: ["'Inter', 'Segoe UI', system-ui, sans-serif", 'Inter:wght@400;500;600;700'],
  Roboto: ["'Roboto', 'Segoe UI', system-ui, sans-serif", 'Roboto:wght@400;500;700'],
  'Open Sans': ["'Open Sans', 'Segoe UI', system-ui, sans-serif", 'Open+Sans:wght@400;500;600;700'],
  Lato: ["'Lato', 'Segoe UI', system-ui, sans-serif", 'Lato:wght@400;700;900'],
  'Noto Sans': ["'Noto Sans', 'Segoe UI', system-ui, sans-serif", 'Noto+Sans:wght@400;500;600;700'],
  'Source Serif 4': ["'Source Serif 4', Georgia, serif", 'Source+Serif+4:wght@400;600;700'],
  'System default': ["system-ui, -apple-system, 'Segoe UI', Roboto, sans-serif", null],
}

const WHITE = '#FFFFFF'
const DARK_SURFACE = '#151F2B'

// ---- colour maths (sRGB, WCAG contrast)
const toRgb = (hex) => [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16))
const toHex = (rgb) => `#${rgb.map((v) => Math.round(Math.min(255, Math.max(0, v))).toString(16).padStart(2, '0')).join('').toUpperCase()}`
export const isHex = (v) => /^#[0-9a-f]{6}$/i.test(String(v || ''))
const mix = (a, b, t) => toHex(toRgb(a).map((v, i) => v + (toRgb(b)[i] - v) * t)) // t=0 -> a, t=1 -> b
function luminance(hex) {
  const [r, g, b] = toRgb(hex).map((v) => {
    const c = v / 255
    return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4
  })
  return 0.2126 * r + 0.7152 * g + 0.0722 * b
}
export function contrast(a, b) {
  const [x, y] = [luminance(a), luminance(b)].sort((p, q) => q - p)
  return (x + 0.05) / (y + 0.05)
}
function toHsl(hex) {
  const [r, g, b] = toRgb(hex).map((v) => v / 255)
  const max = Math.max(r, g, b), min = Math.min(r, g, b), l = (max + min) / 2, d = max - min
  if (!d) return [0, 0, l]
  const s = d / (1 - Math.abs(2 * l - 1))
  const h = max === r ? ((g - b) / d) % 6 : max === g ? (b - r) / d + 2 : (r - g) / d + 4
  return [(h * 60 + 360) % 360, s, l]
}
function fromHsl(h, s, l) {
  const c = (1 - Math.abs(2 * l - 1)) * s, x = c * (1 - Math.abs(((h / 60) % 2) - 1)), m = l - c / 2
  const [r, g, b] = h < 60 ? [c, x, 0] : h < 120 ? [x, c, 0] : h < 180 ? [0, c, x] : h < 240 ? [0, x, c] : h < 300 ? [x, 0, c] : [c, 0, x]
  return toHex([r, g, b].map((v) => (v + m) * 255))
}
// darken ('#000000') or lighten (any other `toward`) by HSL lightness, keeping hue and saturation,
// until `hex` reaches `ratio` against `against` (or as close as possible)
function untilContrast(hex, against, ratio, toward) {
  const [h, s, l] = toHsl(hex)
  const dir = toward === '#000000' ? -1 : 1
  for (let step = 0; step <= 100; step += 1) {
    const c = fromHsl(h, s, Math.min(1, Math.max(0, l + (dir * step) / 100)))
    if (contrast(c, against) >= ratio) return c
  }
  return toward
}

export function themeTokens(primary, secondary) {
  const p = isHex(primary) ? primary.toUpperCase() : DEFAULT_APPEARANCE.primary_color
  const s = isHex(secondary) ? secondary.toUpperCase() : DEFAULT_APPEARANCE.secondary_color
  const accent = untilContrast(p, WHITE, 4.6, '#000000') // buttons / links: white text >= 4.5:1
  const nav = untilContrast(p, WHITE, 5.6, '#000000') // top bar: white text comfortably readable
  const onSecondary = contrast('#1F1400', s) >= 4.5 ? '#1F1400' : WHITE
  const light = {
    '--tt-brand': p, '--tt-brand-2': s, '--tt-on-brand-2': onSecondary,
    '--tt-accent': accent, '--tt-accent-strong': mix(accent, '#000000', 0.18), '--tt-accent-soft': mix(p, WHITE, 0.88), '--tt-on-accent': WHITE,
    '--tt-ok': mix(accent, '#000000', 0.18), '--tt-ok-soft': mix(p, WHITE, 0.88),
    '--tt-warn': untilContrast(s, mix(s, WHITE, 0.86), 4.6, '#000000'), '--tt-warn-soft': mix(s, WHITE, 0.86),
    '--tt-nav': nav, '--tt-nav-fg': WHITE, '--tt-nav-muted': mix(nav, WHITE, 0.88), '--tt-nav-hover': mix(nav, '#000000', 0.08),
    '--tt-nav-active': mix(nav, '#000000', 0.3), '--tt-nav-line': 'rgba(255, 255, 255, 0.18)', '--tt-nav-warn': s, '--tt-nav-warn-fg': onSecondary,
  }
  const darkAccent = untilContrast(p, DARK_SURFACE, 5, WHITE)
  const darkNav = mix(p, '#000000', 0.72)
  const dark = {
    '--tt-brand': darkAccent, '--tt-brand-2': s, '--tt-on-brand-2': onSecondary,
    '--tt-accent': darkAccent, '--tt-accent-strong': mix(darkAccent, WHITE, 0.2), '--tt-accent-soft': mix(p, DARK_SURFACE, 0.75), '--tt-on-accent': '#0B1020',
    '--tt-ok': mix(darkAccent, WHITE, 0.2), '--tt-ok-soft': mix(p, DARK_SURFACE, 0.75),
    '--tt-warn': untilContrast(s, DARK_SURFACE, 5, WHITE), '--tt-warn-soft': mix(s, DARK_SURFACE, 0.8),
    '--tt-nav': darkNav, '--tt-nav-muted': mix(darkNav, WHITE, 0.8), '--tt-nav-hover': mix(darkNav, WHITE, 0.06), '--tt-nav-active': mix(darkNav, WHITE, 0.14),
  }
  return { light, dark, accent, nav, onSecondary }
}

// 10 steps from a light tint to a deep shade of `hex` (the strip under the brand colour)
export function shadeRamp(hex) {
  if (!isHex(hex)) return []
  const [h, s] = toHsl(hex)
  return Array.from({ length: 10 }, (_, i) => fromHsl(h, s, 0.96 - i * 0.085))
}

const css = (vars) => Object.entries(vars).map(([k, v]) => `${k}: ${v};`).join(' ')

export function loadFont(name) {
  const query = FONTS[name]?.[1]
  if (!query) return
  const id = `tt-font-${name.replace(/\s+/g, '-')}`
  if (document.getElementById(id)) return
  const link = Object.assign(document.createElement('link'), { id, rel: 'stylesheet', href: `https://fonts.googleapis.com/css2?family=${query}&display=swap` })
  document.head.appendChild(link)
}

// Apply to the whole app (a <style> tag so dark mode keeps its own values).
export function applyAppearance(a = {}) {
  const v = { ...DEFAULT_APPEARANCE, ...Object.fromEntries(Object.entries(a || {}).filter(([, x]) => x)) }
  const t = themeTokens(v.primary_color, v.secondary_color)
  const font = (FONTS[v.font_family] || FONTS[DEFAULT_APPEARANCE.font_family])[0]
  const heading = (FONTS[v.heading_font] || FONTS[v.font_family] || FONTS[DEFAULT_APPEARANCE.font_family])[0]
  loadFont(v.font_family)
  loadFont(v.heading_font)
  if (v.app_name) document.title = v.app_name
  let el = document.getElementById('tt-theme')
  if (!el) {
    el = document.createElement('style')
    el.id = 'tt-theme'
    document.head.appendChild(el)
  }
  el.textContent = `:root { ${css(t.light)} --tt-font: ${font}; --tt-heading-font: ${heading}; } [data-theme='dark'] { ${css(t.dark)} }` +
    ` html, body { font-family: var(--tt-font); } h1, h2, h3, .tt-heading { font-family: var(--tt-heading-font); }`
}
