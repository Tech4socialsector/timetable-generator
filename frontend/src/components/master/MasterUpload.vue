<template>
  <SidePanel v-model:open="open" title="Upload master data" :subtitle="`${campus} campus`" width="44rem">
    <div class="space-y-6 text-[14px] text-[var(--tt-fg)]">
      <section class="space-y-2">
        <h3 class="text-[13px] font-semibold">1. Get the workbook</h3>
        <p class="text-[13.5px] text-[var(--tt-muted)]">
          One sheet per list: <b>Schools, Programmes, Cohorts, Rooms, Faculty, Slots</b>. Rows are matched by code: new codes are added,
          existing ones are updated, and empty cells keep what is stored. Nothing is deleted.
        </p>
        <div class="flex flex-wrap gap-2">
          <button type="button" class="tt-btn sm" @click="download('timetable_app.api.master_upload.download_template')">
            <span class="lucide-file-down size-4" aria-hidden="true" /> Blank template
          </button>
          <button type="button" class="tt-btn sm" @click="download('timetable_app.api.master_upload.download_template', { campus })">
            <span class="lucide-download size-4" aria-hidden="true" /> Current {{ campus }} data
          </button>
        </div>
      </section>

      <section class="space-y-2">
        <h3 class="text-[13px] font-semibold">2. Upload it</h3>
        <FileUploader file-types=".xlsx" :validate-file="validate" @success="onUploaded">
          <template #default="{ openFileSelector, uploading, progress, error }">
            <div class="flex flex-wrap items-center gap-3">
              <button type="button" class="tt-btn primary sm" :disabled="uploading" @click="openFileSelector">
                <span class="lucide-upload size-4" aria-hidden="true" /> {{ uploading ? `Uploading ${progress}%` : file ? 'Choose another file' : 'Choose .xlsx file' }}
              </button>
              <span v-if="file" class="text-[13.5px] text-[var(--tt-muted)]">{{ file.file_name }}</span>
            </div>
            <ErrorMessage class="mt-2" :message="error" />
          </template>
        </FileUploader>
      </section>

      <section v-if="file" class="space-y-3">
        <h3 class="text-[13px] font-semibold">3. Check and import</h3>
        <div v-if="preview.loading" class="flex items-center gap-2 text-[13.5px] text-[var(--tt-muted)]"><Spinner class="size-4" /> Checking the workbook…</div>
        <ErrorMessage v-else-if="preview.error" :message="errorMessage(preview.error)" />
        <template v-else-if="report">
          <div class="tt-tbl-wrap">
            <table class="tt-tbl">
              <thead><tr><th>Sheet</th><th class="num">New</th><th class="num">Update</th><th class="num">Problems</th></tr></thead>
              <tbody>
                <tr v-for="(l, k) in report.lists" :key="k">
                  <td>{{ l.sheet }}<span v-if="!l.found" class="tt-muted"> · not in file</span></td>
                  <td class="num">{{ result ? result.created[k] : l.create }}</td>
                  <td class="num">{{ result ? result.updated[k] : l.update }}</td>
                  <td class="num" :class="{ 'font-semibold text-[var(--tt-bad)]': l.errors }">{{ l.errors || '' }}</td>
                </tr>
              </tbody>
            </table>
          </div>
          <div v-if="shownErrors.length" class="space-y-1.5">
            <p class="text-[13.5px] font-medium text-[var(--tt-bad)]">
              {{ shownTotal }} row{{ shownTotal === 1 ? '' : 's' }} {{ result ? 'were not imported' : 'will be skipped' }}. Fix them in Excel and upload again.
            </p>
            <div class="tt-tbl-wrap max-h-64 overflow-y-auto">
              <table class="tt-tbl">
                <thead><tr><th>Sheet</th><th class="num">Row</th><th>Code</th><th>Problem</th></tr></thead>
                <tbody><tr v-for="(e, i) in shownErrors" :key="i"><td>{{ e.sheet }}</td><td class="num">{{ e.row }}</td><td class="tt-mono">{{ e.code }}</td><td>{{ e.message }}</td></tr></tbody>
              </table>
            </div>
          </div>
          <div v-if="result" class="tt-issue ok">
            <span class="lucide-check mt-0.5 size-4 shrink-0" aria-hidden="true" />
            <span>Imported: {{ sum(result.created) }} added, {{ sum(result.updated) }} updated.</span>
          </div>
        </template>
      </section>
    </div>
    <template #footer>
      <div class="ml-auto flex gap-2">
        <Button :label="result ? 'Close' : 'Cancel'" @click="open = false" />
        <Button v-if="!result" variant="solid" :label="importLabel" :loading="importing" :disabled="!validRows" @click="doImport" />
      </div>
    </template>
  </SidePanel>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { Button, createResource, ErrorMessage, FileUploader, Spinner, toast } from 'frappe-ui'
import SidePanel from '@/components/SidePanel.vue'
import { api, download, errorMessage } from '@/utils/api'

const open = defineModel('open', { type: Boolean, default: false })
const props = defineProps({ campus: { type: String, required: true } })
const emit = defineEmits(['imported'])

const file = ref(null)
const result = ref(null)
const importing = ref(false)
const preview = createResource({ url: 'timetable_app.api.master_upload.preview', method: 'GET', onError: () => {} })
const report = computed(() => preview.data)
const sum = (o) => Object.values(o || {}).reduce((a, b) => a + b, 0)
const validRows = computed(() => (report.value ? Object.values(report.value.lists).reduce((n, l) => n + l.create + l.update, 0) : 0))
const importLabel = computed(() => (validRows.value ? `Import ${validRows.value} row${validRows.value === 1 ? '' : 's'}` : 'Import'))
const shownErrors = computed(() => (result.value ? result.value.errors : report.value?.errors) || [])
const shownTotal = computed(() => (result.value ? result.value.total_errors : report.value?.total_errors) || 0)
const validate = (f) => (!f.name.toLowerCase().endsWith('.xlsx') ? 'Choose an .xlsx file' : null)

watch(open, (o) => {
  if (o) {
    file.value = null
    result.value = null
    preview.reset()
  }
})

function onUploaded(f) {
  file.value = f
  result.value = null
  preview.submit({ campus: props.campus, file_url: f.file_url }).catch(() => {})
}

async function doImport() {
  importing.value = true
  try {
    result.value = await api('timetable_app.api.master_upload.import_file', { campus: props.campus, file_url: file.value.file_url })
    toast.success(`Master data imported: ${sum(result.value.created)} added, ${sum(result.value.updated)} updated`)
    emit('imported')
  } catch {
    // api() already showed the error
  } finally {
    importing.value = false
  }
}
</script>
