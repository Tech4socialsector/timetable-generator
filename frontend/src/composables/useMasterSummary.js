import { ref } from 'vue'
import { createResource } from 'frappe-ui'

// One shared request for the Master Data page and its tree in the side menu: campuses, the campus's counts per
// list, and what the user may edit.
const campus = ref('')
const summary = createResource({
  url: 'timetable_app.api.master_data.get_summary',
  method: 'GET',
  makeParams: () => (campus.value ? { campus: campus.value } : {}), // GET would send a missing value as 'undefined'
  onError: () => {},
})

export function useMasterSummary() {
  return { summary, campus }
}
