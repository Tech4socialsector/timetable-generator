<template>
  <PageHead title="Change requests">
    <button v-if="published" type="button" class="tt-btn primary sm" @click="openNew"><span class="lucide-plus size-4" aria-hidden="true" /> New request</button>
  </PageHead>
  <div class="tt-view">
    <div class="tt-ph">
      <div>
        <h1>Change requests</h1>
        <p>Ask to move a class in the published timetable. The programme office checks the move against the timetable as it is now before applying it.</p>
      </div>
    </div>

    <p v-if="!published && ctx.data" class="tt-notice"><span class="ic lucide-info size-4 shrink-0" aria-hidden="true" />
      <span>There is no published (approved) timetable yet. Draft versions are changed directly on Review &amp; adjust.</span></p>

    <div class="tt-seg" role="group" aria-label="Status">
      <button v-for="s in STATUSES" :key="s" type="button" :aria-pressed="status === s" @click="status = s">{{ s }}<template v-if="s === 'Open' && res.data"> ({{ res.data.open }})</template></button>
    </div>

    <ErrorMessage v-if="res.error" :message="errorMessage(res.error)" />
    <div v-else-if="res.data && !res.data.requests.length" class="tt-card items-center py-10 text-center text-[var(--tt-muted)]">No {{ status.toLowerCase() }} requests.</div>
    <article v-for="r in res.data?.requests || []" :key="r.name" class="tt-card !gap-3">
      <header class="flex flex-wrap items-start gap-3">
        <div class="min-w-0 flex-1">
          <b class="text-[15px]">{{ r.title }}</b>
          <p class="mt-1 text-[13.5px]"><span class="text-[var(--tt-muted)] line-through decoration-[var(--tt-muted)]">{{ r.from_label }}</span> → <b>{{ r.to_label }}</b></p>
          <p class="mt-1 text-[13px] text-[var(--tt-muted)]">
            {{ r.requested_by }} · {{ formatDateTime(r.creation) }}
            <template v-if="r.decided_by"> · {{ r.status }} by {{ r.decided_by_name }}, {{ formatDateTime(r.decided_on) }}</template>
          </p>
        </div>
        <div v-if="r.status === 'Open' && session.is_manager" class="flex gap-2">
          <button type="button" class="tt-btn sm" :disabled="busy" @click="reject(r)">Reject</button>
          <button type="button" class="tt-btn sm primary" :disabled="busy" @click="apply(r)">Check &amp; apply</button>
        </div>
      </header>
      <p class="tt-notice !py-2"><span class="ic lucide-message-square size-4 shrink-0" aria-hidden="true" />{{ r.reason }}</p>
      <p v-if="r.decision_comment" class="tt-issue" :class="r.status === 'Rejected' ? 'hard' : 'ok'"><span class="lucide-reply mt-0.5 size-4 shrink-0" aria-hidden="true" />{{ r.decision_comment }}</p>
      <div v-if="r.status === 'Open' && r.issues.length">
        <div class="mb-1.5 text-[12.5px] font-semibold text-[var(--tt-bad)]">Clashes when requested</div>
        <ul class="flex flex-col gap-1.5"><li v-for="(i, n) in r.issues" :key="n" class="tt-issue hard !py-2"><span class="lucide-circle-x mt-0.5 size-4 shrink-0" aria-hidden="true" />{{ i.message }}</li></ul>
      </div>
    </article>
  </div>

  <Dialog v-model:open="showNew" title="Request a class move" size="xl">
    <template #default>
      <div v-if="data" class="flex flex-col gap-3">
        <Combobox v-model="form.entry" :options="sessionOptions" label="Class" placeholder="Search course, faculty, room…" />
        <div class="grid gap-3 sm:grid-cols-3">
          <Select v-model="form.day" :options="(data.week.days || []).map((d, i) => ({ label: d, value: i }))" label="Move to day" />
          <Select v-model="form.slot" :options="(data.slots || []).map((s, i) => ({ label: s.label, value: i }))" label="Slot" />
          <Select v-model="form.room" :options="roomOptions" label="Room" />
        </div>
        <Textarea v-model="form.reason" label="Why" :rows="3" placeholder="e.g. Faculty travels on Thursdays this semester" />
        <ErrorMessage :message="formError" />
      </div>
      <div v-else class="h-40 animate-pulse rounded-[10px] bg-surface-gray-2" />
    </template>
    <template #actions>
      <div class="flex justify-end gap-2">
        <button type="button" class="tt-btn" @click="showNew = false">Cancel</button>
        <button type="button" class="tt-btn primary" :disabled="sending || !form.entry || form.day === null || form.slot === null || !form.reason.trim()" @click="send">Send request</button>
      </div>
    </template>
  </Dialog>
</template>

<script setup>
import { computed, reactive, ref, watch } from 'vue'
import { Combobox, Dialog, ErrorMessage, Select, Textarea, createResource, dialog, toast } from 'frappe-ui'
import PageHead from '@/components/PageHead.vue'
import { usePlan } from '@/composables/usePlan'
import { session } from '@/session'
import { api, errorMessage } from '@/utils/api'
import { sessionLabel } from '@/utils/grid'
import { formatDateTime } from '@/utils/time'

const STATUSES = ['Open', 'Applied', 'Rejected']
const plan = usePlan()
const status = ref('Open')
const busy = ref(false)
const res = createResource({ url: 'timetable_app.api.change_requests.get_requests', method: 'GET', onError: () => {} })
const load = () => res.submit({ plan: plan.name, status: status.value }).catch(() => {})
watch(status, load, { immediate: true })

// the published version: requests are only for it
const ctx = createResource({ url: 'timetable_app.api.calendar.get_my_context', method: 'GET', params: { plan: plan.name }, auto: true, onError: () => {} })
const ver = createResource({ url: 'timetable_app.api.review.get_version', onError: () => {} })
const ents = createResource({ url: 'timetable_app.api.review.get_entries', onError: () => {} })
watch(() => ctx.data?.version, (v) => v && ver.submit({ version: v }).catch(() => {}), { immediate: true })
const published = computed(() => ver.data?.approval_status === 'Approved')
const data = computed(() => (ents.data && ver.data ? { ...ver.data, ...ents.data } : null))

const showNew = ref(false)
const sending = ref(false)
const formError = ref('')
const form = reactive({ entry: null, day: null, slot: null, room: '__keep', reason: '' })
function openNew() {
  Object.assign(form, { entry: null, day: null, slot: null, room: '__keep', reason: '' })
  formError.value = ''
  if (!ents.data) ents.submit({ version: ver.data.name }).catch(() => {})
  showNew.value = true
}
const sessionOptions = computed(() => (data.value?.entries || []).map((e) => ({ label: `${sessionLabel(e)} · ${e.course_name || ''}`, value: e.name })))
watch(() => form.entry, (name) => {
  const e = data.value?.entries.find((x) => x.name === name)
  if (e) Object.assign(form, { day: e.day_index, slot: e.slot_index, room: '__keep' })
})
const roomOptions = computed(() => [{ label: 'Keep its room', value: '__keep' }, ...(data.value?.rooms || []).map((r) => ({ label: r.room_name || r.room_id, value: r.room_id }))])
async function send() {
  sending.value = true
  formError.value = ''
  try {
    const r = await api('timetable_app.api.change_requests.create_request', {
      entry: form.entry, day_index: form.day, slot_index: form.slot, reason: form.reason, room_id: form.room === '__keep' ? null : form.room,
    }, { silent: true })
    toast.success(r.issues.length ? `Request sent; the move has ${r.issues.length} clash${r.issues.length === 1 ? '' : 'es'} for the office to resolve` : 'Request sent')
    showNew.value = false
    status.value = 'Open'
    load()
    plan.reload()
  } catch (e) {
    formError.value = errorMessage(e)
  } finally {
    sending.value = false
  }
}

async function apply(r, force = 0) {
  busy.value = true
  try {
    const out = await api('timetable_app.api.change_requests.apply_request', { name: r.name, force })
    if (!out.applied) {
      dialog.confirm({
        title: 'The move clashes now',
        message: out.issues.map((i) => `• ${i.message}`).join('\n'),
        confirmLabel: 'Apply anyway',
        onConfirm: () => apply(r, 1),
      })
      return
    }
    toast.success('Class moved in the published timetable')
    load()
    plan.reload()
  } finally {
    busy.value = false
  }
}
function reject(r) {
  dialog.prompt({
    title: `Reject ${r.title}?`,
    fields: [{ name: 'comment', label: 'Why', type: 'textarea', required: true }],
    confirmLabel: 'Reject',
    onConfirm: async ({ values }) => {
      await api('timetable_app.api.change_requests.reject_request', { name: r.name, comment: values.comment }, { silent: true })
      toast.success('Request rejected')
      load()
      plan.reload()
    },
  })
}
</script>
