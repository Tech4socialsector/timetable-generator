import { computed } from 'vue'
import { usePlan } from './usePlan'
import { session } from '@/session'
import { splitList } from '@/utils/timetable'

// Who may change a plan's records.
// - Programme office (managers): everything while the plan is not finalised.
// - School-role holders: records of the school(s) they hold an _RW role for, on DocTypes the role permission
//   table lets them write. The server enforces this (school_scope.py); here it only decides what to show.
export function useEditing(doctype = null) {
  const plan = usePlan()
  const open = computed(() => plan.overview.data?.plan?.status !== 'Finalised' && !plan.overview.data?.plan?.frozen)
  const access = computed(() => session.school_access || null)
  const mine = computed(() => new Set(access.value?.edit || []))
  const canEdit = computed(() => open.value && (session.is_manager || (!!doctype && !!access.value && mine.value.size > 0 && (session.write_doctypes || []).includes(doctype))))
  const slots = computed(() => plan.overview.data?.slots || [])

  const progSchool = computed(() => Object.fromEntries((plan.options.data?.programmes || []).map((p) => [p.program_id, (p.school || '').toUpperCase()])))
  const up = (v) => (v || '').trim().toUpperCase()
  function schoolsOf(row) {
    if (!row) return { schools: [], anyOf: false }
    switch (doctype) {
      case 'TT Section':
      case 'TT Programme':
        return { schools: [up(row.school)].filter(Boolean), anyOf: false }
      case 'TT Category':
        return { schools: plan.options.data?.category_schools?.[row.category_id] || [], anyOf: false, unusedOk: true }
      case 'TT Meeting':
        return { schools: splitList(row.program_id).map((p) => progSchool.value[p]).filter(Boolean), anyOf: false }
      case 'TT Faculty':
        return { schools: splitList(row.program_ids).map((p) => progSchool.value[p]).filter(Boolean), anyOf: true }
      default:
        return { schools: [], anyOf: false }
    }
  }
  // can this existing record be changed? (new records: canEdit, the school is checked on save)
  function canEditRow(row) {
    if (!canEdit.value) return false
    if (session.is_manager || !access.value || !row?.name) return true
    const { schools, anyOf, unusedOk } = schoolsOf(row)
    if (!schools.length) return !!unusedOk
    return anyOf ? schools.some((s) => mine.value.has(s)) : schools.every((s) => mine.value.has(s))
  }
  return { canEdit, canEditRow, schoolAccess: access, slots, open }
}
