import { computed } from 'vue'
import { createResource } from 'frappe-ui'
import { usePlan } from './usePlan'

// Records of one type with a change waiting for verification, for the Pending tag and filter on list pages.
export function usePending(doctype) {
  const plan = usePlan()
  const res = createResource({ url: 'timetable_app.api.changes.get_pending_refs', method: 'GET', params: { plan: plan.name, doctype }, auto: true, onError: () => {} })
  const pending = computed(() => new Set(res.data || []))
  const filter = computed(() => ({
    key: '_pending', label: 'Verification', options: [{ label: 'Pending verification', value: 'pending' }], match: (r) => pending.value.has(r.name),
  }))
  return { pending, filter, reload: () => res.reload() }
}
