<template>
  <PageHead title="Faculty availability">
    <Button v-if="canEdit" variant="solid" icon-left="lucide-plus" label="New faculty" @click="edit(null)" />
  </PageHead>
  <div class="tt-page">
    <PageIntro title="Faculty availability" icon="lucide-users" description="Faculty named in this cycle's Course Plan: when each can teach, and how their teaching load compares with the slots they are free." />
    <PendingNote :count="pendingCount" />
    <p v-if="notInPlan.length" class="tt-notice mb-4">
      <span class="ic lucide-eye-off size-4 shrink-0" aria-hidden="true" />
      <span class="flex-1">
        <template v-if="!showAll">{{ notInPlan.length }} faculty in this cycle aren't on any course in the Course Plan, so they are hidden.</template>
        <template v-else>Showing {{ notInPlan.length }} faculty who aren't on any course in the Course Plan (marked “Not in Course Plan”).</template>
      </span>
      <button type="button" class="tt-btn sm" @click="showAll = !showAll">{{ showAll ? 'Hide them' : 'Show them' }}</button>
    </p>
    <DataTable :pending="pending" table-key="faculty" :columns="columns" :rows="rows" :loading="list.list.loading || sections.list.loading" :search-keys="['faculty_id', 'faculty_name', 'program_ids', 'remarks']"
      search-placeholder="Search name, email, programme" :filters="filters" @row-click="edit">
      <template #cell-faculty_name="{ row, value }">
        <span class="font-medium">{{ value || row.faculty_id }}</span>
        <span v-if="!inPlan.has(row.faculty_id)" class="tt-pill warn ml-1.5 !text-[11px]">Not in Course Plan</span>
      </template>
      <template #cell-load="{ row }">
        <span class="inline-flex items-center gap-1.5" :title="`${load(row)} teaching slots of ${available(row)} free`">
          <span class="h-1.5 w-12 overflow-hidden rounded-full bg-surface-gray-3"><i class="block h-full rounded-full" :class="load(row) > available(row) ? 'bg-red-500' : 'bg-[var(--tt-brand)]'" :style="{ width: `${Math.min(100, available(row) ? (100 * load(row)) / available(row) : load(row) ? 100 : 0)}%` }" /></span>
          <span :class="load(row) > available(row) ? 'font-semibold text-red-700' : 'text-ink-gray-7'">{{ load(row) }}/{{ available(row) }}</span>
        </span>
      </template>
    </DataTable>
  </div>
  <RecordDialog v-model:open="open" doctype="TT Faculty" label="faculty member" :plan="plan.name" :record="current" :fields="fields"
    :slots="slots" :defaults="newDefaults" :readonly="!canEditRow(current)"
    :subtitle-fn="(r) => `${r.faculty_id} · ${load(r)} teaching slots, ${available(r)} free`" @saved="saved" @deleted="saved" />
</template>

<script setup>
import { computed, ref } from 'vue'
import { Button, createListResource, toast } from 'frappe-ui'
import DataTable from '@/components/DataTable.vue'
import PageHead from '@/components/PageHead.vue'
import PageIntro from '@/components/PageIntro.vue'
import PendingNote from '@/components/PendingNote.vue'
import { usePending } from '@/composables/usePending'
import RecordDialog from '@/components/RecordDialog.vue'
import { useEditing } from '@/composables/useEditing'
import { usePlan } from '@/composables/usePlan'
import { useRecords } from '@/composables/useRecords'
import { useWeek } from '@/composables/useWeek'
import { DAY_FIELDS, countAvailable, splitList } from '@/utils/timetable'

const plan = usePlan()
const { pending, filter: pendingFilter, reload: reloadPending } = usePending('TT Faculty')
const pendingCount = computed(() => pending.value.size)
const { canEdit, canEditRow, slots } = useEditing('TT Faculty')
const week = useWeek()
const newDefaults = computed(() => Object.fromEntries(DAY_FIELDS.map((f) => [f, week.value.dayFields.includes(f) ? 'ALL' : 'NONE'])))
const list = useRecords('TT Faculty', ['faculty_id', 'faculty_name', 'program_ids', 'evening', 'remarks', 'user', ...DAY_FIELDS], 'faculty_name asc')
// teaching load: slots per week from the sections
const sections = createListResource({ doctype: 'TT Section', fields: ['faculty_ids', 'theory_durations', 'lab_durations'], filters: { plan: plan.name }, pageLength: 5000, auto: true, onError: () => {} })
const loadMap = computed(() => {
  const m = {}
  for (const s of sections.data || []) {
    const n = [...splitList(s.theory_durations), ...splitList(s.lab_durations)].reduce((a, b) => a + (parseInt(b, 10) || 0), 0)
    for (const f of splitList(s.faculty_ids, { lower: true })) m[f] = (m[f] || 0) + n
  }
  return m
})
const load = (r) => loadMap.value[r.faculty_id] || 0
const available = (r) => countAvailable(r, week.value.days, week.value.slots_per_day)
// Only faculty named on the Course Plan are shown (APU workflow); the rest can be shown to tidy them up.
const inPlan = computed(() => new Set(Object.keys(loadMap.value)))
const notInPlan = computed(() => (sections.data ? (list.data || []).filter((r) => !inPlan.value.has(r.faculty_id)) : []))
const showAll = ref(false)
const rows = computed(() => (!sections.data ? [] : showAll.value ? list.data || [] : (list.data || []).filter((r) => inPlan.value.has(r.faculty_id))))
// All columns of the workbook's Faculty sheet, in the same order, plus the teaching load.
const columns = computed(() => [
  { key: 'faculty_name', label: 'Name', width: 13, sticky: true, class: 'font-medium text-ink-gray-9' },
  { key: 'faculty_id', label: 'Email (id)', width: 16, class: 'text-ink-gray-6', essential: true },
  ...week.value.days.map((d) => ({ key: d.toLowerCase(), label: d, width: 8.5, type: 'day', spd: week.value.slots_per_day, essential: true, sortable: false })),
  { key: 'program_ids', label: 'Programmes', width: 8, type: 'chips', essential: true },
  { key: 'evening', label: 'Evening?', width: 5.5, type: 'check' },
  { key: 'remarks', label: 'Remarks', width: 14 },
  { key: 'load', label: 'Load / free', width: 8.5, sortable: false, essential: true },
])
const filters = computed(() => [
  pendingFilter.value,
  { key: 'program_ids', label: 'Programme', options: [...new Set(rows.value.flatMap((r) => splitList(r.program_ids)))].sort(), match: (r, v) => splitList(r.program_ids).includes(v) },
  { key: '_over', label: 'Load', options: [{ label: 'Over-assigned', value: 'over' }, { label: 'Not teaching', value: 'none' }],
    match: (r, v) => (v === 'over' ? load(r) > available(r) : load(r) === 0) },
])
const fields = computed(() => [
  { group: 'Faculty member', fieldname: 'faculty_id', label: 'Faculty ID (email)', reqd: true, setOnly: true },
  { group: 'Faculty member', fieldname: 'faculty_name', label: 'Name' },
  { group: 'Faculty member', fieldname: 'program_ids', label: 'Programmes', type: 'tags', case: 'upper', options: () => (plan.options.data?.programmes || []).map((p) => ({ label: p.program_name, value: p.program_id })), description: 'Used to apply programme meeting slots to the faculty free-day rule.' },
  { group: 'Faculty member', fieldname: 'evening', label: 'Can teach evening classes', type: 'check' },
  { group: 'Weekly availability', fieldname: 'availability', label: 'Click a slot to toggle it; click a day or slot name for the whole column or row.', type: 'availability' },
  { group: 'Notes', fieldname: 'remarks', label: 'Remarks', type: 'textarea' },
])
const open = ref(false)
const current = ref(null)
function edit(row) {
  current.value = row
  open.value = true
}
function saved(doc) {
  reloadPending()
  list.reload()
  plan.reload()
  if (doc?.faculty_id && !inPlan.value.has(doc.faculty_id.toLowerCase()) && !showAll.value)
    toast.info('Saved. They appear here once a course in the Course Plan names them.')
}
</script>
