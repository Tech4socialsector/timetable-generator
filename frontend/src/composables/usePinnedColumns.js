// Pinned (sticky) columns for DataTable: which columns the viewer pins, remembered per table,
// and where each pinned column sits while the table scrolls sideways.
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'

// Pinned columns only stay fixed while they take up at most this share of the visible width,
// so the rest of the table can still scroll on a small screen.
const PIN_ROOM = 0.6

const read = (k) => { try { return JSON.parse(localStorage.getItem(k)) } catch { return null } }
const write = (k, v) => { try { v == null ? localStorage.removeItem(k) : localStorage.setItem(k, JSON.stringify(v)) } catch { /* private mode */ } }

// columns: () => [{ key, label, sticky }]; storageKey: () => string | null
// Starts with the page's `sticky` columns until the viewer chooses.
export function usePins(columns, storageKey) {
  const defaults = () => columns().filter((c) => c.sticky).map((c) => c.key)
  const known = new Set(columns().map((c) => c.key))
  const stored = storageKey() && read(storageKey())
  const pins = ref(new Set(Array.isArray(stored) ? stored.filter((k) => known.has(k)) : defaults()))
  const isPinned = (c) => pins.value.has(c.key)
  function setPinned(c, on) {
    if (isPinned(c) === on) return
    const next = new Set(pins.value)
    on ? next.add(c.key) : next.delete(c.key)
    pins.value = next
    if (storageKey()) write(storageKey(), [...next])
  }
  function reset() {
    pins.value = new Set(defaults())
    if (storageKey()) write(storageKey(), null)
  }
  const labels = computed(() => columns().filter(isPinned).map((c) => c.label))
  const changed = computed(() => {
    const d = defaults()
    return d.length !== pins.value.size || d.some((k) => !pins.value.has(k))
  })
  return { pins, isPinned, setPinned, reset, labels, changed }
}

// Left offsets for the pinned columns, measured from the rendered header cells rather than the
// configured widths: a fixed-layout table wider than the sum of its columns stretches every
// column, and offsets from the configured widths would then overlap or leave gaps.
// scroller: ref to the scrolling box; table: ref to the <table>; columns: computed visible
// columns with the pinned ones first; watchSources: anything else that changes cell sizes.
export function useStickyOffsets({ scroller, table, columns, isPinned, watchSources = [] }) {
  const lefts = ref({}) // column key -> left offset in px, for the columns that stay fixed
  const last = ref(null) // the right-most fixed column (gets the edge shadow)
  const scrolled = ref(false)
  const onScroll = (e) => (scrolled.value = e.target.scrollLeft > 0)

  function measure() {
    const el = scroller.value
    if (!el) return
    const ths = el.querySelectorAll('thead th')
    const room = el.clientWidth * PIN_ROOM
    const next = {}
    let left = 0
    let end = null
    for (const [i, c] of columns.value.entries()) {
      if (!isPinned(c)) break // pinned columns are always first
      const w = ths[i]?.offsetWidth || 0
      if (i > 0 && left + w > room) break // the first pinned column always stays; the rest only if they fit
      next[c.key] = left
      left += w
      end = c.key
    }
    last.value = end
    const prev = lefts.value
    const same = Object.keys(next).length === Object.keys(prev).length && Object.entries(next).every(([k, v]) => prev[k] === v)
    if (!same) lefts.value = next
  }

  let observer = null
  onMounted(() => {
    measure()
    if (typeof ResizeObserver === 'undefined') return
    observer = new ResizeObserver(() => measure())
    if (scroller.value) observer.observe(scroller.value)
    if (table.value) observer.observe(table.value)
  })
  onBeforeUnmount(() => observer?.disconnect())
  watch([columns, ...watchSources], () => nextTick(measure))

  const isStuck = (c) => lefts.value[c.key] != null
  const unfit = computed(() => columns.value.filter((c) => isPinned(c) && !isStuck(c)).length)
  function style(c, head = false) {
    const left = lefts.value[c.key]
    return left == null ? {} : { position: 'sticky', left: `${left}px`, zIndex: head ? 3 : 2 }
  }
  const edgeClass = (c) => (scrolled.value && last.value === c.key ? 'tt-sticky-edge' : '')
  return { isStuck, unfit, style, edgeClass, onScroll, measure }
}
