<template>
  <PageHead title="Course Plan">
    <Button icon-left="lucide-download" label="Export all" @click="download('timetable_app.api.data_io.export_inputs', { plan: plan.name })" />
    <Button v-if="canEdit" icon-left="lucide-file-up" label="Import" @click="importOpen = true" />
    <Button v-if="canEdit" variant="solid" icon-left="lucide-plus" label="New section" @click="edit(null)" />
  </PageHead>
  <div class="tt-page">
    <PageIntro title="Course Plan" icon="lucide-book-open" description="Every section to schedule: course, category, faculty, cohorts and the sessions it needs each week. Click a row to edit." />
    <PendingNote :count="pendingCount" />
    <DataTable ref="table" :pending="pending" table-key="course-plan" essential-default :columns="columns" :rows="rows" :loading="list.list.loading"
      :search-keys="['course_code', 'course_name', 'faculty_ids', 'required_cohorts', 'optional_cohorts', 'category', 'school', 'remarks']"
      search-placeholder="Search Course ID, title, faculty, cohort, school" :filters="filters" @row-click="edit">
      <template #cell-category="{ value }"><CategoryChip v-if="value" :id="value" /></template>
      <template #toolbar>
        <Button icon-left="lucide-file-down" label="Export filtered" :loading="exporting" @click="exportFiltered" />
      </template>
    </DataTable>
  </div>
  <RecordDialog v-model:open="open" doctype="TT Section" label="section" :plan="plan.name" :record="current" :fields="fields"
    :slots="slots" :defaults="{ section_number: 1, term_id: 'FULL', ...(schoolAccess?.edit.length === 1 ? { school: schoolAccess.edit[0] } : {}) }" :readonly="!canEditRow(current)"
    :subtitle-fn="(r) => `${r.course_name || ''} · section ${r.section_number}`" @saved="saved" @deleted="saved" />
  <CourseImportDialog v-if="canEdit" v-model:open="importOpen" :plan="plan.name" @imported="saved" />
</template>

<script setup>
import { computed, ref } from 'vue'
import { Button } from 'frappe-ui'
import CategoryChip from '@/components/CategoryChip.vue'
import CourseImportDialog from '@/components/courses/CourseImportDialog.vue'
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
import { download, downloadPost } from '@/utils/api'
import { slotName, splitList } from '@/utils/timetable'

const plan = usePlan()
const { pending, filter: pendingFilter, reload: reloadPending } = usePending('TT Section')
const pendingCount = computed(() => pending.value.size)
const { canEdit, canEditRow, schoolAccess, slots } = useEditing('TT Section')
const week = useWeek()
const slotTitle = (n) => slotName(n, week.value.slots, week.value.slots_per_day, week.value.days)
const F = ['serial_no', 'course_code', 'section_number', 'course_name', 'category', 'faculty_ids', 'theory_durations', 'lab_durations', 'required_room_capacity',
  'required_lab_type', 'required_cohorts', 'optional_cohorts', 'allowed_slots', 'allowed_days', 'preferred_slot', 'program_ids', 'term_id',
  'start_date', 'end_date', 'preferred_theory_buildings', 'preferred_theory_layouts', 'preferred_lab_buildings', 'preferred_lab_layouts',
  'school', 'credits', 'group_name', 'remarks']
const list = useRecords('TT Section', F, 'course_code asc, section_number asc')
const rows = computed(() => list.data || [])
const opt = computed(() => plan.options.data || {})
// Course_Plan columns, named as in the Course_Plan sheet of the input workbook (APU workflow doc):
// - always shown and first (cannot be hidden or moved): SI no, Course_ID, section_number, Course_Title, category, faculty_id;
//   SI no and Course_ID are pinned by default; each viewer can pin or unpin any shown column from
//   Columns or a column header's menu (remembered per browser)
// - shown by default, can be hidden: theory_durations, lab_durations, required_room_capacity
// - every other column is listed A–Z for the viewer to add
const columns = [
  { key: 'serial_no', label: 'SI no', width: 4.5, sticky: true, align: 'right' },
  { key: 'course_code', label: 'Course_ID', width: 7.5, sticky: true, class: 'font-medium text-ink-gray-9' },
  { key: 'section_number', label: 'section_number', width: 10, locked: true, align: 'right' },
  { key: 'course_name', label: 'Course_Title', width: 15, locked: true },
  { key: 'category', label: 'category', width: 11, locked: true },
  { key: 'faculty_ids', label: 'faculty_id', width: 14, locked: true, type: 'chips' },
  { key: 'theory_durations', label: 'theory_durations', width: 9, essential: true },
  { key: 'lab_durations', label: 'lab_durations', width: 8, essential: true },
  { key: 'required_room_capacity', label: 'required_room_capacity', width: 12, align: 'right', essential: true, format: (r) => r.required_room_capacity || '' },
  ...[
    { key: 'preferred_theory_layouts', label: 'preferred_theory_layouts', width: 13, type: 'chips' },
    { key: 'preferred_theory_buildings', label: 'preferred_theory_buildings', width: 13.5, type: 'chips' },
    { key: 'required_lab_type', label: 'required_lab_type', width: 9.5 },
    { key: 'required_cohorts', label: 'required_cohorts', width: 12, type: 'chips' },
    { key: 'allowed_slots', label: 'allowed_slots', width: 8, type: 'slots', slotTitle },
    { key: 'program_ids', label: 'program_ids', width: 9, type: 'chips' },
    { key: 'term_id', label: 'term_id', width: 12 },
    { key: 'start_date', label: 'Start date', width: 7.5, type: 'date' },
    { key: 'end_date', label: 'End date', width: 7.5, type: 'date' },
    { key: 'preferred_lab_buildings', label: 'preferred_lab_buildings', width: 12, type: 'chips' },
    { key: 'preferred_lab_layouts', label: 'preferred_lab_layouts', width: 11.5, type: 'chips' },
    { key: 'optional_cohorts', label: 'optional_cohorts', width: 11, type: 'chips' },
    { key: 'school', label: 'school', width: 6.5 },
    { key: 'remarks', label: 'Remarks', width: 14 },
    { key: 'credits', label: 'Credits', width: 5, align: 'right', format: (r) => r.credits || '' },
    { key: 'group_name', label: 'Group', width: 7 },
  ].sort((a, b) => a.label.localeCompare(b.label, undefined, { sensitivity: 'base' })),
]
const uniq = (k) => [...new Set(rows.value.flatMap((r) => splitList(r[k])))].sort()
const filters = computed(() => [
  pendingFilter.value,
  { key: 'category', label: 'category', options: uniq('category') },
  { key: 'program_ids', label: 'program_ids', options: uniq('program_ids'), match: (r, v) => splitList(r.program_ids).includes(v) },
  { key: 'term_id', label: 'term_id', options: uniq('term_id') },
  { key: 'school', label: 'school', options: uniq('school') },
])
const fields = computed(() => [
  { group: 'Course', fieldname: 'course_code', label: 'Course ID', reqd: true },
  { group: 'Course', fieldname: 'section_number', label: 'Section number', type: 'int', reqd: true },
  { group: 'Course', fieldname: 'course_name', label: 'Course title', full: true },
  { group: 'Course', fieldname: 'category', label: 'Category', type: 'select', reqd: true, options: (opt.value.categories || []).map((c) => ({ label: `${c.category_name} (${c.choice_type})`, value: c.category_id })) },
  { group: 'Course', fieldname: 'term_id', label: 'Term', type: 'select', options: [{ label: 'Whole semester', value: 'FULL' }, ...(opt.value.terms || []).map((t) => ({ label: t.term_id, value: t.term_id }))] },
  { group: 'Course', fieldname: 'program_ids', label: 'Programmes', type: 'tags', case: 'upper', options: () => (opt.value.programmes || []).map((p) => ({ label: p.program_name, value: p.program_id })) },
  { group: 'Course', fieldname: 'school', label: 'School' },
  { group: 'Course', fieldname: 'credits', label: 'Credits', type: 'float' },
  { group: 'Course', fieldname: 'group_name', label: 'Group' },
  { group: 'Teaching', fieldname: 'faculty_ids', label: 'Faculty', type: 'tags', case: 'lower', options: () => (opt.value.faculty || []).map((f) => ({ label: `${f.faculty_name} (${f.faculty_id})`, value: f.faculty_id })) },
  { group: 'Teaching', fieldname: 'required_cohorts', label: 'Cohorts', type: 'tags', case: 'upper', options: () => opt.value.cohorts || [], description: 'Student groups that must not clash. Use ALL for every cohort.' },
  { group: 'Teaching', fieldname: 'optional_cohorts', label: 'Optional cohorts', type: 'tags', case: 'upper', options: () => opt.value.cohorts || [] },
  { group: 'Teaching', fieldname: 'theory_durations', label: 'Theory sessions', placeholder: '1,1', description: 'Slots per session; 1,1 = two one-slot sessions, 2 = one double session.' },
  { group: 'Teaching', fieldname: 'lab_durations', label: 'Lab sessions', placeholder: 'e.g. 2' },
  { group: 'Teaching', fieldname: 'required_room_capacity', label: 'Room capacity', type: 'int' },
  { group: 'Teaching', fieldname: 'required_lab_type', label: 'Lab type', type: 'select', options: [{ label: 'None', value: '' }, ...(opt.value.lab_types || []).map((l) => ({ label: l, value: l }))] },
  { group: 'Room & schedule preferences', fieldname: 'preferred_theory_buildings', label: 'Preferred buildings (theory)', type: 'tags', case: 'upper', options: () => opt.value.buildings || [] },
  { group: 'Room & schedule preferences', fieldname: 'preferred_theory_layouts', label: 'Preferred layouts (theory)', type: 'tags', case: 'upper', options: () => opt.value.layouts || [] },
  { group: 'Room & schedule preferences', fieldname: 'preferred_lab_buildings', label: 'Preferred buildings (lab)', type: 'tags', case: 'upper', options: () => opt.value.buildings || [] },
  { group: 'Room & schedule preferences', fieldname: 'preferred_lab_layouts', label: 'Preferred layouts (lab)', type: 'tags', case: 'upper', options: () => opt.value.layouts || [] },
  { group: 'Room & schedule preferences', fieldname: 'allowed_slots', label: 'Allowed start slots (leave empty for the regular weekday slots)', type: 'slots', emptyText: week.value.regularText },
  { group: 'Dates & notes', fieldname: 'start_date', label: 'Start date', type: 'date' },
  { group: 'Dates & notes', fieldname: 'end_date', label: 'End date', type: 'date' },
  { group: 'Dates & notes', fieldname: 'remarks', label: 'Remarks', type: 'textarea' },
])
const open = ref(false)
const importOpen = ref(false)
const current = ref(null)
function edit(row) {
  current.value = row
  open.value = true
}
function saved() {
  reloadPending()
  list.reload()
  plan.reload()
}

// "download all filtered rows into an excel sheet" (APU workflow): the rows the table shows now
const table = ref(null)
const exporting = ref(false)
async function exportFiltered() {
  const shown = table.value?.filteredRows() || []
  exporting.value = true
  try {
    await downloadPost('timetable_app.api.data_io.export_course_plan_rows', { plan: plan.name, rows: shown.map((r) => [r.course_code, r.section_number]) }, 'course_plan_filtered.xlsx')
  } catch {
    // downloadPost showed the error
  } finally {
    exporting.value = false
  }
}
</script>
