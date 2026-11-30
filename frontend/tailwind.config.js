import preset, { content } from 'frappe-ui/tailwind'

export default {
  presets: [preset],
  content: [...content, './index.html', './src/**/*.{vue,js,ts}'],
  theme: {
    extend: {
      // Prototype side menu: navy in light and dark mode (values in index.css)
      colors: {
        nav: {
          DEFAULT: 'var(--tt-nav)',
          fg: 'var(--tt-nav-fg)',
          muted: 'var(--tt-nav-muted)',
          hover: 'var(--tt-nav-hover)',
          active: 'var(--tt-nav-active)',
          line: 'var(--tt-nav-line)',
          warn: 'var(--tt-nav-warn)',
          'warn-fg': 'var(--tt-nav-warn-fg)',
          bad: 'var(--tt-nav-bad)',
          'bad-fg': 'var(--tt-nav-bad-fg)',
        },
      },
      fontFamily: {
        tt: ['"IBM Plex Sans"', '"Segoe UI"', 'system-ui', '-apple-system', 'sans-serif'],
        'tt-mono': ['"IBM Plex Mono"', 'ui-monospace', 'SFMono-Regular', 'Menlo', 'monospace'],
      },
    },
  },
}
