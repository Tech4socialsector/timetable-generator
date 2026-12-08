<template>
  <PageHead title="Changes to verify">
    <template v-if="session.is_manager && p">
      <button v-if="p.frozen" type="button" class="tt-btn" @click="unfreeze"><span class="lucide-sun size-4" aria-hidden="true" /> Unfreeze</button>
      <button v-else type="button" class="tt-btn primary" :disabled="!!data?.pending" :title="data?.pending ? 'Settle the pending changes first' : ''" @click="freeze">
        <span class="lucide-snowflake size-4" aria-hidden="true" /> Freeze cycle
      </button>
    </template>
  </PageHead>
  <div class="tt-page space-y-5">
    <PageIntro title="Changes to verify"
      description="A change by a PO is verified by a PC of the same school, and a PC's change by a PO. Changes apply straight away; rejecting one puts the record back as it was." />

    <ErrorMessage v-if="res.error" :message="errorMessage(res.error)" />
    <template v-else-if="data">
      <div class="flex flex-wrap items-center gap-3">
        <div class="tt-seg" role="group" aria-label="Status">
          <button v-for="s in STATUSES" :key="s" type="button" :aria-pressed="status === s" @click="status = s">
            {{ s }}<template v-if="s === 'Pending'"> ({{ data.pending }})</template>
          </button>
        </div>
        <Checkbox v-if="status === 'Pending'" v-model="onlyMine" :label="`Waiting for me (${data.waiting_for_me})`" />
        <label v-if="session.is_manager" class="ml-auto flex cursor-pointer items-center gap-2 text-[13.5px]">
          <Switch :model-value="!!p.require_verification" :disabled="!!p.frozen" @update:model-value="setVerification" />
          Changes need verification
        </label>
      </div>

      <p v-if="p.frozen" class="tt-issue soft"><span class="lucide-snowflake mt-0.5 size-4 shrink-0" aria-hidden="true" />
        <span>Frozen<template v-if="p.frozen_by_name"> by {{ p.frozen_by_name }}, {{ formatDateTime(p.frozen_on) }}</template>. The cycle's data can't be changed until it is unfrozen.</span></p>
      <p v-else-if="!p.require_verification" class="tt-notice"><span class="ic lucide-info size-4 shrink-0" aria-hidden="true" />
        <span>Verification of edits is off: only uploaded Course_Plan rows are listed here, for the other office of their school to verify. The programme office turns verification of edits on after the initial bulk upload.</span></p>

      <div v-if="status === 'Pending' && verifiable.length" class="flex flex-wrap items-center gap-3">
        <button type="button" class="tt-btn sm primary" :disabled="busy || !selected.size" @click="verify([...selected])">
          <span class="lucide-check size-4" aria-hidden="true" /> Verify selected ({{ selected.size }})
        </button>
        <button type="button" class="tt-btn sm" :disabled="busy" @click="selected = new Set(verifiable.map((c) => c.name))">Select all I can verify</button>
        <button v-if="selected.size" type="button" class="tt-btn sm" :disabled="busy" @click="selected = new Set()">Clear selection</button>
        <button v-if="verifiable.length > 1" type="button" class="tt-btn sm ml-auto" :disabled="busy" @click="verify(verifiable.map((c) => c.name))">
          <span class="lucide-check-check size-4" aria-hidden="true" /> Verify all {{ verifiable.length }} I can verify
        </button>
      </div>

      <div v-if="!shown.length" class="tt-card items-center py-10 text-center text-[var(--tt-muted)]">
        <span class="lucide-circle-check-big size-6 text-[var(--tt-accent)]" aria-hidden="true" />
        {{ status === 'Pending' ? (onlyMine ? 'Nothing is waiting for you.' : 'No changes are waiting for verification.') : `No ${status.toLowerCase()} changes yet.` }}
      </div>

      <article v-for="c in shown" :key="c.name" class="tt-card !gap-3">
        <header class="flex flex-wrap items-start gap-x-3 gap-y-2">
          <input v-if="c.status === 'Pending' && c.can_check" type="checkbox" class="mt-1 rounded border-outline-gray-3" :checked="selected.has(c.name)"
            :aria-label="`Select ${c.title}`" @change="toggleSelected(c.name)" />
          <div class="min-w-0 flex-1">
            <div class="flex flex-wrap items-center gap-2">
              <b class="text-[15px]">{{ c.title }}</b>
              <span class="tt-pill" :class="{ acc: c.action === 'Added', warn: c.action === 'Changed', bad: c.action === 'Deleted' }">{{ c.action }}</span>
              <span class="tt-pill">{{ LABEL[c.ref_doctype] || c.ref_doctype }}</span>
              <span v-for="s in c.schools" :key="s" class="tt-pill acc">{{ s }}</span>
            </div>
            <p class="mt-1 text-[13px] text-[var(--tt-muted)]">
              {{ c.mine ? 'You' : c.maker_name }} ({{ c.maker_group }}) · {{ formatDateTime(c.changed_on) }}
              <template v-if="c.status !== 'Pending'"> · {{ c.status }} by {{ c.checker_name }}, {{ formatDateTime(c.checked_on) }}</template>
            </p>
          </div>
          <div v-if="c.status === 'Pending'" class="flex items-center gap-2">
            <template v-if="c.can_check">
              <button type="button" class="tt-btn sm" :disabled="busy" @click="reject(c)">Reject</button>
              <button type="button" class="tt-btn sm primary" :disabled="busy" @click="verify([c.name])"><span class="lucide-check size-4" aria-hidden="true" /> Verified</button>
            </template>
            <span v-else class="text-[12.5px] text-[var(--tt-muted)]">{{ c.mine ? 'Your change: ' : '' }}waits for a {{ c.maker_group === 'PO' ? 'PC' : 'PO' }} of {{ c.schools.join(', ') || 'the school' }}</span>
          </div>
        </header>
        <p v-if="c.comment" class="tt-issue" :class="c.status === 'Rejected' ? 'hard' : 'ok'"><span class="lucide-message-square mt-0.5 size-4 shrink-0" aria-hidden="true" />{{ c.comment }}</p>
        <div v-if="c.diff.length" class="tt-tbl-wrap">
          <table class="tt-tbl">
            <thead><tr><th class="w-[28%]">Field</th><th v-if="c.action !== 'Added'">Before</th><th v-if="c.action !== 'Deleted'">After</th></tr></thead>
            <tbody>
              <tr v-for="d in c.diff" :key="d.field">
                <td class="text-[var(--tt-muted)]">{{ d.label }}</td>
                <td v-if="c.action !== 'Added'" class="break-words" :class="{ 'line-through decoration-[var(--tt-bad)]': c.action === 'Changed' }">{{ show(d.before) }}</td>
                <td v-if="c.action !== 'Deleted'" class="break-words font-medium">{{ show(d.after) }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </article>
    </template>
    <div v-else class="h-40 animate-pulse rounded-[10px] bg-surface-gray-2" />
  </div>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { Checkbox, ErrorMessage, Switch, createResource, dialog, toast } from 'frappe-ui'
import PageHead from '@/components/PageHead.vue'
import PageIntro from '@/components/PageIntro.vue'
import { usePlan } from '@/composables/usePlan'
import { session } from '@/session'
import { api, errorMessage } from '@/utils/api'
import { formatDateTime } from '@/utils/time'

const STATUSES = ['Pending', 'Verified', 'Rejected']
const LABEL = { 'TT Section': 'Course', 'TT Category': 'Category', 'TT Faculty': 'Faculty', 'TT Meeting': 'Meeting' }
const plan = usePlan()
const status = ref('Pending')
const onlyMine = ref(false)
const busy = ref(false)
const res = createResource({ url: 'timetable_app.api.changes.get_changes', method: 'GET', onError: () => {} })
const load = () => res.submit({ plan: plan.name, status: status.value }).catch(() => {})
watch(status, load, { immediate: true })
const data = computed(() => res.data)
const p = computed(() => data.value?.plan)
const shown = computed(() => (data.value?.changes || []).filter((c) => !onlyMine.value || c.can_check))
const verifiable = computed(() => shown.value.filter((c) => c.can_check))
const show = (v) => (v === null || v === undefined || v === '' ? '—' : v)

function refresh() {
  load()
  plan.reload()
}
// several changes can be picked and verified at once (APU workflow)
const selected = ref(new Set())
function toggleSelected(name) {
  const next = new Set(selected.value)
  next.has(name) ? next.delete(name) : next.add(name)
  selected.value = next
}
async function verify(names) {
  busy.value = true
  try {
    const n = await api('timetable_app.api.changes.verify', { changes: names })
    toast.success(n === 1 ? 'Change verified' : `${n} changes verified`)
    selected.value = new Set()
    refresh()
  } finally {
    busy.value = false
  }
}
function reject(c) {
  dialog.prompt({
    title: `Reject the change to ${c.title}?`,
    message: c.action === 'Added' ? 'The added record is removed.' : c.action === 'Deleted' ? 'The deleted record is put back.' : 'The record goes back to its values before this change.',
    fields: [{ name: 'comment', label: 'Why', type: 'textarea', required: true, placeholder: 'So the person who made it knows what to fix' }],
    confirmLabel: 'Reject change',
    onConfirm: async ({ values }) => {
      await api('timetable_app.api.changes.reject', { change: c.name, comment: values.comment }, { silent: true })
      toast.success('Change rejected and undone')
      refresh()
    },
  })
}
async function setVerification(on) {
  try {
    await api('timetable_app.api.changes.set_verification', { plan: plan.name, enabled: on ? 1 : 0 })
    toast.success(on ? 'Changes now need verification' : 'Verification turned off')
    refresh()
  } catch {
    // api() showed the error
  }
}
function freeze() {
  dialog.confirm({
    title: 'Freeze this cycle?',
    message: 'Courses, categories, faculty, rooms, meeting slots and terms can no longer be changed or uploaded until the cycle is unfrozen. Generating and approving timetables still works.',
    confirmLabel: 'Freeze',
    onConfirm: async () => {
      await api('timetable_app.api.changes.freeze', { plan: plan.name }, { silent: true })
      toast.success('Cycle frozen')
      refresh()
    },
  })
}
async function unfreeze() {
  try {
    await api('timetable_app.api.changes.unfreeze', { plan: plan.name })
    toast.success('Cycle unfrozen')
    refresh()
  } catch {
    // api() showed the error
  }
}
</script>
