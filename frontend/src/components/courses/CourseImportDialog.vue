<template>
  <Dialog v-model:open="open" title="Import courses" icon="lucide-file-up" size="2xl">
    <div class="flex flex-col gap-5">
      <!-- 1. template -->
      <section class="flex flex-col gap-2">
        <h3 class="text-sm font-semibold text-ink-gray-8">1. Fill the template</h3>
        <p class="text-p-sm text-ink-gray-6">
          One row per section on the <b>Course_Plan</b> sheet, and new categories on <b>Categories</b>. The template has a filled example and a column guide.
          Faculty named on a course are added to Faculty availability with every slot free.
        </p>
        <div class="flex flex-wrap gap-2">
          <Button icon-left="lucide-file-spreadsheet" label="Sample template" @click="download('timetable_app.api.course_plan.download_template', { plan })" />
          <Button variant="ghost" icon-left="lucide-download" label="Current course list" @click="download('timetable_app.api.course_plan.download', { plan })" />
        </div>
      </section>

      <!-- 2. file -->
      <section class="flex flex-col gap-2">
        <h3 class="text-sm font-semibold text-ink-gray-8">2. Choose the file</h3>
        <FileUploader file-types=".xlsx" :validate-file="validate" @success="onUploaded">
          <template #default="{ openFileSelector, uploading, progress, error: uploadError }">
            <div class="flex flex-wrap items-center gap-3">
              <Button :disabled="uploading" icon-left="lucide-upload" :label="uploading ? `Uploading ${progress}%` : file ? 'Choose another file' : 'Choose .xlsx file'" @click="openFileSelector" />
              <span v-if="file" class="min-w-0 truncate text-p-sm text-ink-gray-7">{{ file.file_name }}</span>
            </div>
            <ErrorMessage class="mt-2" :message="uploadError" />
          </template>
        </FileUploader>
      </section>

      <!-- 3. preview -->
      <section v-if="file && !result" class="flex flex-col gap-3">
        <h3 class="text-sm font-semibold text-ink-gray-8">3. Check what will change</h3>
        <div v-if="preview.loading" class="flex items-center gap-2 text-p-sm text-ink-gray-6"><Spinner class="size-4" /> Reading the file…</div>
        <ErrorMessage v-else-if="preview.error" :message="errorMessage(preview.error)" />
        <template v-else-if="preview.data">
          <div class="grid grid-cols-1 gap-2 sm:grid-cols-2">
            <div v-for="(c, sheet) in preview.data.counts" :key="sheet" class="rounded-[8px] border border-[var(--tt-line-soft)] bg-[var(--tt-surface-2)] px-3 py-2">
              <div class="text-[12.5px] text-[var(--tt-muted)]">{{ sheet }}</div>
              <div class="text-[13.5px]"><b>{{ c.add || 0 }}</b> new · <b>{{ c.update || 0 }}</b> changed · {{ c.same || 0 }} same<span v-if="c.error" class="text-[var(--tt-bad)]"> · {{ c.error }} with problems</span></div>
            </div>
          </div>
          <ul v-if="problems.length" class="max-h-36 list-disc overflow-y-auto pl-5 text-p-sm text-[var(--tt-bad)]">
            <li v-for="r in problems" :key="`${r.sheet}${r.row}`">{{ r.sheet }} row {{ r.row }} ({{ r.key }}): {{ r.message }}</li>
          </ul>
          <p v-if="preview.data.errors" class="text-p-sm text-[var(--tt-warn)]">
            {{ preview.data.errors }} Master Data or category {{ preview.data.errors === 1 ? 'problem' : 'problems' }} on the combined data. You can still import and fix them in the app; see Bulk upload for the full list.
          </p>
          <p v-if="!changes" class="text-p-sm text-ink-gray-6">Nothing new in this file: every row is already in the course list. Rows on the example sheets are never imported.</p>
        </template>
      </section>

      <!-- result -->
      <section v-if="result" class="flex flex-col gap-2 rounded-[8px] bg-[var(--tt-surface-2)] p-3 text-[13.5px]">
        <div class="font-semibold">Imported</div>
        <div class="flex flex-wrap gap-x-4 gap-y-1">
          <span v-for="(n, k) in result.counts" :key="k">{{ k }}: <b>{{ n }}</b></span>
        </div>
        <p v-for="n in result.notes || []" :key="n" class="text-[var(--tt-warn)]">{{ n }}</p>
        <div v-if="result.skipped.length">
          <div class="text-[var(--tt-warn)]">{{ result.skipped.length }} {{ result.skipped.length === 1 ? 'row was' : 'rows were' }} skipped:</div>
          <ul class="max-h-32 list-disc overflow-y-auto pl-5 text-[var(--tt-muted)]"><li v-for="s in result.skipped" :key="s">{{ s }}</li></ul>
        </div>
        <p v-if="result.faculty_to_check" class="tt-notice !mt-1">
          <span class="ic lucide-calendar-clock size-4 shrink-0" aria-hidden="true" />
          <span>{{ result.faculty_to_check }} {{ result.faculty_to_check === 1 ? 'faculty member has' : 'faculty have' }} every slot free. Next, mark the slots they're busy in Faculty availability.</span>
        </p>
      </section>
    </div>

    <template #actions>
      <div class="flex flex-wrap justify-end gap-2">
        <template v-if="result">
          <Button label="Close" @click="open = false" />
          <Button v-if="result.faculty_to_check" variant="solid" icon-left="lucide-users" label="Mark faculty busy slots" @click="goFaculty" />
        </template>
        <template v-else>
          <Button label="Cancel" @click="open = false" />
          <Button variant="solid" :loading="importing" :disabled="!changes" :label="changes ? `Import ${changes} ${changes === 1 ? 'row' : 'rows'}` : 'Import'" @click="doImport" />
        </template>
      </div>
    </template>
  </Dialog>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { Button, Dialog, ErrorMessage, FileUploader, Spinner, createResource, toast } from 'frappe-ui'
import { api, download, errorMessage } from '@/utils/api'

// Course_Plan / Categories upload from the Course list: same endpoints and rules as Bulk upload ("add" mode).
const props = defineProps({ plan: { type: String, required: true } })
const emit = defineEmits(['imported'])
const open = defineModel('open', { type: Boolean, default: false })
const router = useRouter()
const file = ref(null)
const result = ref(null)
const importing = ref(false)
const preview = createResource({ url: 'timetable_app.api.course_plan.preview', method: 'GET', onError: () => {} })
const changes = computed(() => Object.values(preview.data?.counts || {}).reduce((n, c) => n + (c.add || 0) + (c.update || 0), 0))
const problems = computed(() => (preview.data?.rows || []).filter((r) => r.action === 'error'))
const validate = (f) => (!f.name.toLowerCase().endsWith('.xlsx') ? 'Choose an .xlsx file' : null)

watch(open, (o) => {
  if (!o) return
  file.value = null
  result.value = null
  preview.reset()
})
function onUploaded(f) {
  file.value = f
  result.value = null
  preview.submit({ plan: props.plan, file_url: f.file_url }).catch(() => {})
}
async function doImport() {
  importing.value = true
  try {
    result.value = await api('timetable_app.api.course_plan.import_upload', { plan: props.plan, file_url: file.value.file_url })
    toast.success('Courses imported')
    emit('imported', result.value)
  } finally {
    importing.value = false
  }
}
function goFaculty() {
  open.value = false
  router.push({ name: 'Faculty', params: { plan: props.plan } })
}
</script>
