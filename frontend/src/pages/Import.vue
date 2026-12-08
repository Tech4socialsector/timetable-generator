<template>
  <PageHead title="Bulk upload">
    <Button icon-left="lucide-file-spreadsheet" label="Course_Plan template" @click="download('timetable_app.api.course_plan.download_template', { plan: plan.name })" />
    <Button icon-left="lucide-download" label="Current Course_Plan" @click="download('timetable_app.api.course_plan.download', { plan: plan.name })" />
    <Button icon-left="lucide-file-down" label="Full template" @click="download('timetable_app.api.data_io.download_template')" />
  </PageHead>
  <div class="tt-page tt-narrow space-y-6">
    <PageIntro title="Bulk upload" icon="lucide-upload"
      description="Upload each school's Course_Plan and Categories. Every upload adds to this cycle: new courses are added, changed cells are updated, nothing is deleted." />

    <div class="tt-seg" role="group" aria-label="Upload type">
      <button type="button" :aria-pressed="mode === 'add'" @click="setMode('add')">Add Course_Plan &amp; Categories</button>
      <button v-if="session.is_manager" type="button" :aria-pressed="mode === 'replace'" @click="setMode('replace')">Replace with a full workbook</button>
    </div>

    <p v-if="!canUpload" class="tt-issue soft"><span class="lucide-lock mt-0.5 size-4 shrink-0" aria-hidden="true" />
      {{ mode === 'add' ? 'You can view this page but not upload: you need rights to add courses, and the semester plan must not be finalised.' : 'Only the programme office can replace a semester plan’s data, and not while it is finalised.' }}</p>

    <section>
      <h2>1. Choose the file</h2>
      <p v-if="mode === 'add'" class="mt-1 text-[13.5px] text-[var(--tt-muted)]">
        An .xlsx file with a <b>Course_Plan</b> sheet, a <b>Categories</b> sheet, or both (older files with a <b>Sections</b> sheet work too).
        Other sheets are ignored: programmes, rooms and faculty names come from <router-link :to="{ name: 'MasterData' }" class="text-[var(--tt-accent)] underline">Master Data</router-link>.
        Start from <b>Current Course_Plan</b> above to get this cycle's latest data.
      </p>
      <p v-else class="mt-1 text-[13.5px] text-[var(--tt-muted)]">
        An .xlsx file with the sheets <b>Programs, Terms, Categories, Rooms, Faculty, Meeting Slots</b> and <b>Course_Plan</b>.
        If it also has a <b>Timetable</b> sheet, that timetable can be imported as a version.
      </p>
      <FileUploader class="mt-4" file-types=".xlsx" :validate-file="validate" @success="onUploaded">
        <template #default="{ openFileSelector, uploading, progress, error }">
          <div class="flex items-center gap-3">
            <button type="button" class="tt-btn" :disabled="!canUpload || uploading" @click="openFileSelector">
              <span class="lucide-upload size-4" aria-hidden="true" /> {{ uploading ? `Uploading ${progress}%` : file ? 'Choose another file' : 'Choose file' }}
            </button>
            <span v-if="file" class="text-[13.5px]">{{ file.file_name }}</span>
          </div>
          <ErrorMessage class="mt-2" :message="error" />
        </template>
      </FileUploader>
    </section>

    <section v-if="file">
      <h2>2. Check what will change</h2>
      <div v-if="pv.loading" class="flex items-center gap-2 py-6 text-[13.5px] text-[var(--tt-muted)]"><Spinner class="size-4" /> Reading the file…</div>
      <ErrorMessage v-else-if="pv.error" :message="errorMessage(pv.error)" />
      <div v-else-if="pv.data && mode === 'add'" class="mt-3 space-y-4">
        <div class="tt-tiles">
          <div v-for="(c, sheet) in pv.data.counts" :key="sheet" class="tt-tile">
            <span>{{ sheet }}</span>
            <b>{{ (c.add || 0) + (c.update || 0) }}</b>
            <small>{{ c.add || 0 }} new · {{ c.update || 0 }} changed · {{ c.same || 0 }} same<template v-if="c.error"> · <span class="text-[var(--tt-bad)]">{{ c.error }} with problems</span></template></small>
          </div>
        </div>
        <p v-if="pv.data.ignored_sheets.length" class="tt-notice"><span class="ic lucide-info size-4 shrink-0" aria-hidden="true" />
          <span>Ignored sheets: {{ pv.data.ignored_sheets.join(', ') }}. Only Course_Plan and Categories are read.</span></p>
        <p v-if="!pv.data.campus" class="tt-issue soft"><span class="lucide-map-pin mt-0.5 size-4 shrink-0" aria-hidden="true" />
          This semester plan has no campus, so programmes and rooms can't be taken from Master Data. Set the campus in Semester plan setup first.</p>
        <div v-if="pv.data.rows.length" class="tt-tbl-wrap max-h-80 overflow-y-auto">
          <table class="tt-tbl">
            <thead class="sticky top-0"><tr><th>Sheet</th><th>Row</th><th>Course / category</th><th>What happens</th></tr></thead>
            <tbody>
              <tr v-for="r in pv.data.rows" :key="`${r.sheet}${r.row}`">
                <td>{{ r.sheet }}</td><td class="tabular-nums">{{ r.row }}</td><td class="font-medium">{{ r.key }}</td>
                <td>
                  <span v-if="r.action === 'add'" class="tt-pill acc">New</span>
                  <span v-else-if="r.action === 'update'" class="tt-pill warn" :title="r.changes.join(', ')">Changes {{ r.changes.length }} {{ r.changes.length === 1 ? 'field' : 'fields' }}</span>
                  <span v-else class="text-[var(--tt-bad)]">{{ r.message }}</span>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
        <div>
          <h3 class="mb-2 text-[14px] font-semibold">Upload checks on the combined data</h3>
          <IssueList :issues="pv.data.issues" empty-text="Categories and Master Data checks pass." />
        </div>
      </div>
      <div v-else-if="pv.data" class="mt-3 space-y-4">
        <div class="grid grid-cols-2 gap-2 sm:grid-cols-4">
          <div v-for="(n, s) in pv.data.sheets" :key="s" class="tt-tile !p-3">
            <span>{{ s }}</span>
            <b class="!text-[18px]" :class="{ 'text-[var(--tt-bad)]': pv.data.missing_sheets.includes(s) }">{{ pv.data.missing_sheets.includes(s) ? 'missing' : n }}</b>
          </div>
        </div>
        <IssueList :issues="pv.data.issues" empty-text="The workbook looks good." />
      </div>
    </section>

    <section v-if="pv.data">
      <h2>3. {{ mode === 'add' ? 'Add to this cycle' : 'Replace' }}</h2>
      <p class="mt-1 text-[13.5px] text-[var(--tt-muted)]">
        <template v-if="mode === 'add'">New rows are added and filled cells update existing rows; empty cells keep what is stored. Rows with problems are skipped and listed. Nothing is deleted.</template>
        <template v-else>Importing <b>replaces</b> all programmes, terms, categories, rooms, faculty, meeting slots and courses in this semester plan. Existing timetable versions are kept.</template>
      </p>
      <Checkbox v-if="mode === 'replace' && pv.data.timetable_rows" v-model="withTimetable" class="mt-3"
        :label="`Also import the existing timetable (${pv.data.timetable_rows} sessions) as a version`" />
      <div class="mt-4 flex flex-wrap items-center gap-3">
        <button type="button" class="tt-btn primary" :disabled="!canUpload || importing || (mode === 'add' && !changes)" @click="mode === 'add' ? doAdd() : confirmReplace()">
          <Spinner v-if="importing" class="size-4" /> {{ mode === 'add' ? (changes ? `Add ${changes} rows to this cycle` : 'Nothing new to add') : 'Replace semester plan data' }}
        </button>
        <span v-if="pv.data.errors" class="text-[13.5px] text-[var(--tt-warn)]">{{ pv.data.errors }} blocking problems; you can still upload and fix them in the app.</span>
      </div>
      <div v-if="result" class="mt-4 space-y-2 rounded-[8px] bg-[var(--tt-surface-2)] p-3 text-[13.5px]">
        <div class="font-semibold">Done</div>
        <div class="flex flex-wrap gap-x-4 gap-y-1">
          <span v-for="(n, k) in result.counts" :key="k">{{ k.replace('TT ', '') }}: <b>{{ n }}</b></span>
        </div>
        <p v-for="n in result.notes || []" :key="n" class="text-[var(--tt-warn)]">{{ n }}</p>
        <p v-if="result.faculty_to_check" class="text-[var(--tt-warn)]">{{ result.faculty_to_check }} {{ result.faculty_to_check === 1 ? 'faculty member has' : 'faculty have' }} every slot free: mark their busy slots in Faculty availability.</p>
        <div v-if="result.skipped.length">
          <div class="text-[var(--tt-warn)]">{{ result.skipped.length }} rows were skipped:</div>
          <ul class="max-h-40 list-disc overflow-y-auto pl-5 text-[var(--tt-muted)]"><li v-for="s in result.skipped" :key="s">{{ s }}</li></ul>
        </div>
        <div class="flex gap-2 pt-1">
          <router-link class="tt-btn sm primary" :to="{ name: 'Sections', params: { plan: plan.name } }">Open course list</router-link>
          <router-link v-if="result.faculty_to_check" class="tt-btn sm" :to="{ name: 'Faculty', params: { plan: plan.name } }">Mark faculty busy slots</router-link>
          <router-link class="tt-btn sm" :to="{ name: 'Generate', params: { plan: plan.name } }">Check readiness</router-link>
          <router-link v-if="result.version" class="tt-btn sm" :to="{ name: 'Review', params: { plan: plan.name, version: result.version } }">Open imported timetable</router-link>
        </div>
      </div>
    </section>
  </div>
</template>

<script setup>
import { computed, ref } from 'vue'
import { Button, Checkbox, ErrorMessage, FileUploader, Spinner, createResource, dialog, toast } from 'frappe-ui'
import IssueList from '@/components/IssueList.vue'
import PageHead from '@/components/PageHead.vue'
import PageIntro from '@/components/PageIntro.vue'
import { useEditing } from '@/composables/useEditing'
import { usePlan } from '@/composables/usePlan'
import { session } from '@/session'
import { api, download, errorMessage } from '@/utils/api'

const plan = usePlan()
const { canEdit: canAddCourses } = useEditing('TT Section')
const { canEdit: canReplace } = useEditing()
const mode = ref('add')
const canUpload = computed(() => (mode.value === 'add' ? canAddCourses.value : canReplace.value))
const file = ref(null)
const withTimetable = ref(true)
const importing = ref(false)
const result = ref(null)
const addPreview = createResource({ url: 'timetable_app.api.course_plan.preview', method: 'GET', onError: () => {} })
const replacePreview = createResource({ url: 'timetable_app.api.data_io.preview_workbook', onError: () => {} })
const pv = computed(() => (mode.value === 'add' ? addPreview : replacePreview))
const changes = computed(() => Object.values(addPreview.data?.counts || {}).reduce((n, c) => n + (c.add || 0) + (c.update || 0), 0))
const validate = (f) => (!f.name.toLowerCase().endsWith('.xlsx') ? 'Choose an .xlsx file' : null)

function runPreview() {
  if (!file.value) return
  result.value = null
  const r = mode.value === 'add' ? addPreview : replacePreview
  r.submit({ file_url: file.value.file_url, plan: plan.name }).catch(() => {})
}
function setMode(m) {
  mode.value = m
  runPreview()
}
function onUploaded(f) {
  file.value = f
  runPreview()
}
async function doAdd() {
  importing.value = true
  try {
    result.value = await api('timetable_app.api.course_plan.import_upload', { plan: plan.name, file_url: file.value.file_url })
    toast.success('Added to this cycle')
    plan.reload()
    addPreview.submit({ file_url: file.value.file_url, plan: plan.name }).catch(() => {})
  } finally {
    importing.value = false
  }
}
function confirmReplace() {
  dialog.confirm({
    title: 'Replace semester plan data?',
    message: 'All current setup data in this semester plan will be replaced by the workbook contents.',
    confirmLabel: 'Replace',
    onConfirm: doReplace,
  })
}
async function doReplace() {
  importing.value = true
  try {
    result.value = await api('timetable_app.api.data_io.import_workbook', { plan: plan.name, file_url: file.value.file_url, import_timetable: withTimetable.value ? 1 : 0 })
    toast.success('Workbook imported')
    plan.reload()
  } finally {
    importing.value = false
  }
}
</script>
