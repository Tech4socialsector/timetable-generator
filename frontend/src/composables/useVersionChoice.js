import { computed, ref, watch } from 'vue'
import { createResource } from 'frappe-ui'
import { usePlan } from './usePlan'

// Completed versions of the plan to choose from, newest first; starts on the published one (else the newest).
export function useVersionChoice() {
  const plan = usePlan()
  const res = createResource({ url: 'timetable_app.api.timetable_checks.get_versions', method: 'GET', params: { plan: plan.name }, auto: true, onError: () => {} })
  const version = ref(null)
  watch(() => res.data, (d) => { if (d && !version.value) version.value = d.default }, { immediate: true })
  const options = computed(() =>
    (res.data?.versions || []).map((v) => ({ label: `${v.version_label || v.name} · ${v.approval_status}`, value: v.name })),
  )
  const empty = computed(() => !!res.data && !res.data.versions.length)
  const current = computed(() => (res.data?.versions || []).find((v) => v.name === version.value) || null)
  return { version, options, empty, current, loading: computed(() => res.loading && !res.data), error: computed(() => res.error) }
}
