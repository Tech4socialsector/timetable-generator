import { ref, watch } from 'vue'

// Side menu collapsed to icons; remembered per browser (best effort).
const KEY = 'tt-nav-collapsed'
let initial = false
try {
  initial = localStorage.getItem(KEY) === '1'
} catch {
  /* private mode */
}
const collapsed = ref(initial)
watch(collapsed, (v) => {
  try {
    localStorage.setItem(KEY, v ? '1' : '0')
  } catch {
    /* private mode */
  }
})

export function useNavCollapsed() {
  return collapsed
}
