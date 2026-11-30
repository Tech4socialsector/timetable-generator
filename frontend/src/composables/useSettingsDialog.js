import { ref } from 'vue'

// One Settings dialog for the whole app, opened from the side menu, the top bar gear or search.
const open = ref(false)

export function useSettingsDialog() {
  return { open, openSettings: () => (open.value = true) }
}
