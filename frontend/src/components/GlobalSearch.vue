<template>
  <Combobox v-model="picked" v-model:query="query" :options="options" :filterable="false" :loading="results.loading"
    placeholder="Search courses, faculty, rooms…" empty-text="No matches" aria-label="Search courses, faculty, rooms and pages"
    class="w-full [&_[data-slot=chevron]]:hidden" @update:model-value="go">
    <template #prefix><span class="lucide-search size-4 text-ink-gray-5" aria-hidden="true" /></template>
  </Combobox>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { Combobox, createResource, debounce } from 'frappe-ui'
import { NAV } from '@/config/nav'
import { usePlan } from '@/composables/usePlan'
import { useSettingsDialog } from '@/composables/useSettingsDialog'

const plan = usePlan()
const { openSettings } = useSettingsDialog()
const router = useRouter()
const picked = ref(null)
const query = ref('')

const results = createResource({ url: 'timetable_app.api.session.search', method: 'GET', onError: () => {} })
const fetchResults = debounce((q) => results.submit({ plan: plan.name, q }), 200)
watch(query, (q) => {
  if (q.trim().length >= 2) fetchResults(q.trim())
  else results.reset()
})

const targets = computed(() => {
  const q = query.value.trim().toLowerCase()
  if (!q) return []
  const pages = NAV.flatMap((g) => g.items)
    .filter((i) => i.label.toLowerCase().includes(q))
    .map((i) => ({ kind: 'Page', label: i.label, route: i.screen ? 'Planned' : i.route, screen: i.screen, app: i.app, action: i.action }))
  return [...pages, ...(results.data || [])]
})

const options = computed(() => {
  const groups = {}
  targets.value.forEach((t, i) => {
    ;(groups[t.kind] ||= []).push({ label: t.label, value: i })
  })
  return Object.entries(groups).map(([group, opts]) => ({ group, options: opts }))
})

function go(i) {
  const t = targets.value[i]
  if (!t) return
  const params = { plan: plan.name }
  if (t.action === 'settings') openSettings()
  else if (t.app) router.push({ name: t.route })
  else if (t.screen) router.push({ name: 'Planned', params: { ...params, screen: t.screen } })
  else if (t.route === 'Review') router.push({ name: 'Versions', params })
  else router.push({ name: t.route, params, query: t.q ? { q: t.q } : {} })
  picked.value = null
  query.value = ''
}
</script>
