<template>
  <PageHead :title="v?.version_label || 'Timetable'" :trail="[{ label: 'Versions', route: { name: 'Versions', params: { plan: plan.name } } }]">
    <template v-if="v">
      <Badge :theme="RUN_THEME[v.run_status]" :label="v.run_status" />
      <Badge v-if="v.run_status === 'Completed'" :theme="APPROVAL_THEME[v.approval_status]" :label="v.approval_status" />
      <Button v-if="v.run_status === 'Completed'" icon-left="lucide-download" label="Excel" @click="download('timetable_app.api.reports.download', { version, report: 'full' })" />
      <Dropdown v-if="menu.length" :button="{ label: 'Actions', iconRight: 'lucide-chevron-down', variant: 'solid' }" :options="menu" />
    </template>
  </PageHead>

  <div v-if="ver.loading && !v" class="flex justify-center py-20"><Spinner class="size-6" /></div>
  <div v-else-if="ver.error" class="p-6"><ErrorMessage :message="ver.error" /></div>
  <div v-else-if="v && v.run_status !== 'Completed'" class="tt-view"><div class="mx-auto flex w-full max-w-3xl flex-col gap-4">
    <Alert :theme="v.run_status === 'Failed' ? 'red' : v.run_status === 'Cancelled' ? 'amber' : 'blue'"
      :title="v.run_status === 'Failed' ? 'Generation failed' : v.run_status === 'Cancelled' ? 'Generation was cancelled' : 'Generation in progress'"
      :description="(v.error || '').split('\n')[0] || 'Follow progress on the Check & generate page.'"
      :primary-action="{ label: 'Check & generate', onClick: () => router.push({ name: 'Generate', params: { plan: plan.name } }) }" />
    <details v-if="v.error" class="tt-card !p-3 text-xs"><summary class="cursor-pointer text-[var(--tt-muted)]">Technical details</summary><pre class="mt-2 whitespace-pre-wrap">{{ v.error }}</pre></details>
  </div></div>

  <div v-else-if="v" class="tt-view">
    <div class="tt-ph">
      <div class="min-w-0">
        <h1>Review &amp; adjust</h1>
        <p>{{ v.version_label }} · {{ v.source }}<template v-if="v.programme"> · {{ v.keep_from ? `${v.programme} re-generated, other programmes kept` : `${v.programme} only (draft, cannot be submitted)` }}</template>. {{ v.editable ? 'Drag a session to another slot, or click it to choose a slot and room.' : 'This version is read only.' }}<template v-if="v.editable && v.source !== 'Manual edit'"> Your first move saves a new version, “Manual edit of {{ v.version_label }}”, and keeps this one as generated.</template></p>
      </div>
    </div>
    <div class="tt-tiles">
      <div class="tt-tile"><span>Sessions</span><b>{{ v.entries_count }}</b><small>placed in the week</small></div>
      <div class="tt-tile" :class="{ '!border-[var(--tt-bad)]': v.hard_issues }"><span>Hard issues</span>
        <b :class="{ 'text-[var(--tt-bad)]': v.hard_issues }">{{ v.hard_issues }}</b><small>{{ v.hard_issues ? 'Clashes that break a rule' : 'Every hard rule is met' }}</small></div>
      <div class="tt-tile" :class="{ '!border-[var(--tt-brand-2)]': v.soft_issues }"><span>Preference misses</span>
        <b :class="{ 'text-[var(--tt-warn)]': v.soft_issues }">{{ v.soft_issues }}</b><small :class="{ warn: v.soft_issues }">{{ v.soft_issues ? 'Soft rules not met' : 'All preferences met' }}</small></div>
      <div class="tt-tile"><span>Penalty</span><b>{{ v.source === 'Imported' ? '—' : formatNumber(v.objective) }}</b><small>Lower is better</small></div>
      <div class="tt-tile"><span>Run time</span><b>{{ v.source === 'Imported' ? 'Imported' : formatDuration(v.wall_time) }}</b><small>{{ v.solver_status && v.source !== 'Imported' ? v.solver_status.toLowerCase() : '\u00a0' }}</small></div>
    </div>

    <div class="flex flex-col gap-5 xl:flex-row xl:items-start">
      <div class="min-w-0 flex-1 overflow-hidden rounded-[10px] border border-[var(--tt-line)] bg-[var(--tt-surface)]">
        <div class="flex flex-wrap items-center gap-2.5 border-b border-[var(--tt-line)] px-4 py-3">
          <div class="tt-seg" role="group" aria-label="View by">
            <button v-for="o in VIEWS" :key="o.value" type="button" :aria-pressed="view === o.value" @click="view = o.value">{{ o.label }}</button>
          </div>
          <Combobox v-if="view !== 'all'" v-model="value" class="w-64" :options="valueOptions" :placeholder="`Choose ${viewLabel.toLowerCase()}`" />
          <Select v-model="term" :options="termOptions" placeholder="All terms" />
          <TextInput v-if="view === 'all'" v-model="search" type="search" placeholder="Course, faculty, room" class="w-56" :debounce="200" />
          <div class="ml-auto flex items-center gap-2">
            <span class="tt-pill acc tabular-nums">{{ shown.length }} sessions</span>
            <Button :icon="showIssues ? 'lucide-panel-right-close' : 'lucide-panel-right-open'" :label="showIssues ? 'Hide issues' : 'Show issues'" variant="ghost" @click="showIssues = !showIssues" />
          </div>
        </div>
        <div v-if="view !== 'all' && !value" class="p-6">
          <EmptyState icon="lucide-mouse-pointer-click" :title="`Choose a ${viewLabel.toLowerCase()}`" :description="`Pick a ${viewLabel.toLowerCase()} above to see its weekly timetable, or switch to All for the skeleton view.`" />
        </div>
        <TimetableGrid v-else :entries="shown" :slots="v.slots" :week="v.week" :issues="byEntry" :faculty="data?.faculty || {}"
          :dense="view === 'all' && !search" :editable="v.editable" :highlight-free="['cohort', 'faculty', 'room'].includes(view)"
          :show-faculty="view !== 'faculty'" :selected="selected?.name" @open="openEntry" @drop="onDrop" :hints="hints" @drag-start="dragStart" @drag-end="hints = null" @pick-category="(c) => { view = 'category'; setTimeout(() => (value = c)) }" />
        <div class="tt-legend border-t border-[var(--tt-line)] px-4 py-3">
          <span><i class="!border-2 !border-[var(--tt-bad)] bg-[var(--tt-bad-soft)]" /> clash</span>
          <span><span class="lucide-hand size-3.5" aria-hidden="true" /> moved by hand</span>
          <span><i style="background: repeating-linear-gradient(135deg, var(--tt-surface-2) 0 3px, var(--tt-line) 3px 4px)" /> non-regular slot or day</span>
          <span v-if="['cohort', 'faculty', 'room'].includes(view)" class="font-medium text-[var(--tt-accent)]">free = nothing scheduled</span>
          <template v-if="hints"><span><i class="!border-2 !border-[var(--tt-accent)] bg-[var(--tt-accent-soft)]" /> can go here</span><span><i class="!border-2 !border-[var(--tt-brand-2)] bg-[var(--tt-warn-soft)]" /> needs another room</span><span><i class="bg-[var(--tt-bad-soft)]" /> clashes for its students or faculty</span></template>
          <span class="ml-auto">{{ v.editable ? 'Click a session to move it, or drag it to another slot.' : view === 'all' && !search ? 'Skeleton view: categories per slot. Click one to see its sessions.' : 'Read only.' }}</span>
        </div>
      </div>

      <aside v-if="showIssues" class="w-full shrink-0 space-y-3 xl:w-96">
        <div class="overflow-hidden rounded-[10px] border border-[var(--tt-line)] bg-[var(--tt-surface)] text-[var(--tt-fg)]">
          <div class="flex border-b border-[var(--tt-line)]" role="tablist" aria-label="Issues">
            <button v-for="t in [{ label: 'Hard issues', n: checks.length, value: 'hard' }, { label: 'Preferences', n: violations.length, value: 'soft' }]" :key="t.value"
              type="button" role="tab" :aria-selected="issueTab === t.value"
              class="-mb-px flex min-h-11 flex-1 items-center justify-center gap-2 border-b-2 border-transparent text-[13.5px] font-medium text-[var(--tt-muted)] hover:text-[var(--tt-fg)] aria-selected:border-[var(--tt-accent)] aria-selected:text-[var(--tt-accent-strong)]"
              @click="issueTab = t.value">
              {{ t.label }} <span class="tt-pill !px-1.5 tabular-nums" :class="t.n ? (t.value === 'hard' ? 'bad' : 'warn') : ''">{{ t.n }}</span>
            </button>
          </div>
          <div v-if="ruleChips.length > 2" class="flex flex-wrap gap-1.5 border-b border-[var(--tt-line-soft)] p-3">
            <button v-for="c in ruleChips" :key="c.value" type="button" class="tt-fchip" :aria-pressed="(ruleFilter || '__all') === c.value"
              @click="ruleFilter = c.value === '__all' ? null : c.value">{{ c.label }}<span class="n">{{ c.n }}</span></button>
          </div>
          <ul class="flex max-h-[60vh] flex-col gap-2 overflow-y-auto p-3">
            <li v-if="!issueList.length" class="tt-issue ok justify-center py-6 text-center">
              <span class="lucide-circle-check-big size-[18px] shrink-0" aria-hidden="true" />
              {{ issueTab === 'hard' ? 'No clashes. Every hard rule is satisfied.' : 'No preference misses.' }}
            </li>
            <li v-for="(i, n) in issueList.slice(0, issueLimit)" :key="n">
              <button type="button" class="tt-issue w-full text-left hover:brightness-[.97]" :class="issueTab" @click="focusIssue(i)">
                <span :class="issueTab === 'hard' ? 'lucide-circle-x' : 'lucide-circle-alert'" class="mt-0.5 size-4 shrink-0" aria-hidden="true" />
                <span class="min-w-0">
                  <b class="block text-[12.5px] font-semibold">{{ ruleLabel(i.rule) }}</b>
                  <span class="block text-[var(--tt-fg)]">{{ i.message }}</span>
                </span>
              </button>
            </li>
            <li v-if="issueList.length > issueLimit" class="text-center"><button type="button" class="tt-btn sm" @click="issueLimit += 100">Show more</button></li>
          </ul>
          <div class="border-t border-[var(--tt-line)] p-3">
            <button type="button" class="tt-btn w-full" :disabled="rechecking" @click="recheck">
              <span class="lucide-refresh-cw size-4" :class="{ 'animate-spin': rechecking }" aria-hidden="true" /> Re-run checks
            </button>
          </div>
        </div>
        <div v-if="v.notes || v.review_comment" class="tt-card !gap-3 text-[13.5px]">
          <div v-if="v.notes"><div class="text-[12px] font-semibold uppercase tracking-[.06em] text-[var(--tt-muted)]">Notes</div>{{ v.notes }}</div>
          <div v-if="v.review_comment" class="tt-issue soft"><span class="lucide-message-square-warning mt-0.5 size-4 shrink-0" aria-hidden="true" />
            <span><b class="block text-[12.5px]">Reviewer comment</b><span class="text-[var(--tt-fg)]">{{ v.review_comment }}</span></span></div>
        </div>
      </aside>
    </div>
  </div>

  <Dialog v-model:open="clash.open" title="This move creates clashes" size="xl">
    <div class="flex flex-col gap-3">
      <p class="text-[13.5px] text-[var(--tt-muted)]">
        Moving <b class="text-[var(--tt-fg)]">{{ clash.label }}</b> to <b class="text-[var(--tt-fg)]">{{ clash.where }}</b>:
        the room may be free, but these people already have classes then.
      </p>
      <ul class="flex max-h-72 flex-col gap-1.5 overflow-y-auto">
        <li v-for="(i, n) in clash.issues" :key="n" class="tt-issue hard !py-2"><span class="lucide-circle-x mt-0.5 size-4 shrink-0" aria-hidden="true" />
          <span><b class="block text-[12.5px]">{{ ruleLabel(i.rule) }}</b><span class="text-[var(--tt-fg)]">{{ i.message }}</span></span></li>
      </ul>
      <div class="flex flex-wrap justify-end gap-2 pt-1">
        <button type="button" class="tt-btn" @click="clashChoose">Choose slot &amp; room…</button>
        <button type="button" class="tt-btn" @click="clash.open = false">Cancel</button>
        <button type="button" class="tt-btn primary" :disabled="clash.busy" @click="clashForce">Move anyway</button>
      </div>
    </div>
  </Dialog>

  <EntryDialog v-model:open="entryOpen" :entry="selected" :slots="v?.slots || []" :week="v?.week" :faculty="data?.faculty || {}" :rooms="data?.rooms || []"
    :issues="selected ? byEntry[selected.name] || [] : []" :editable="!!v?.editable" @moved="afterMove" />
</template>

<script setup>
import { computed, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Alert, Badge, Button, Combobox, Dialog, Dropdown, ErrorMessage, Select, Spinner, TextInput, call, createResource, toast } from 'frappe-ui'
import EmptyState from '@/components/EmptyState.vue'
import EntryDialog from '@/components/EntryDialog.vue'
import PageHead from '@/components/PageHead.vue'
import TimetableGrid from '@/components/TimetableGrid.vue'
import { usePlan } from '@/composables/usePlan'
import { useVersionActions } from '@/composables/useVersionActions'
import { session } from '@/session'
import { api, download, errorMessage } from '@/utils/api'
import { filterEntries, issuesByEntry } from '@/utils/grid'
import { APPROVAL_THEME, RUN_THEME, formatDuration, formatNumber, ruleLabel } from '@/utils/timetable'

const props = defineProps({ version: { type: String, required: true } })
const plan = usePlan()
const route = useRoute()
const router = useRouter()
const ver = createResource({ url: 'timetable_app.api.review.get_version', params: { version: props.version }, auto: true, onError: () => {} })
const ents = createResource({ url: 'timetable_app.api.review.get_entries', params: { version: props.version }, auto: true, onError: () => {} })
const v = computed(() => ver.data)
const data = computed(() => ents.data)
const entries = computed(() => data.value?.entries || [])
const checks = computed(() => v.value?.checks || [])
const violations = computed(() => v.value?.violations || [])
const byEntry = computed(() => issuesByEntry(checks.value))
const actions = useVersionActions(() => ver.reload())

const VIEWS = [
  // Course: every section of one course (APU workflow: course-wise timetable)
  { label: 'Cohort', value: 'cohort' }, { label: 'Course', value: 'course' }, { label: 'Faculty', value: 'faculty' }, { label: 'Room', value: 'room' },
  { label: 'Programme', value: 'programme' }, { label: 'Category', value: 'category' }, { label: 'All', value: 'all' },
]
const view = ref(route.query.view || 'cohort')
const value = ref(route.query.value || null)
const term = ref(null)
const search = ref('')
watch(view, () => (value.value = null))
watch([view, value], () => router.replace({ query: { ...route.query, view: view.value, value: value.value || undefined } }))
const viewLabel = computed(() => VIEWS.find((x) => x.value === view.value)?.label || '')

const valueOptions = computed(() => {
  const e = entries.value
  const uniq = (arr) => [...new Set(arr)].filter(Boolean).sort()
  switch (view.value) {
    case 'cohort': return uniq(e.flatMap((x) => x.cohorts)).filter((c) => c !== 'ALL')
    case 'faculty': return uniq(e.flatMap((x) => x.faculty_ids)).map((f) => ({ label: data.value.faculty[f] || f, value: f })).sort((a, b) => a.label.localeCompare(b.label))
    case 'room': return (data.value?.rooms || []).map((r) => ({ label: `${r.room_name} (${r.capacity || 0})`, value: r.room_id }))
    case 'programme': return uniq(e.flatMap((x) => x.program_ids))
    case 'category': return uniq(e.map((x) => x.category))
    case 'course': {
      const names = Object.fromEntries(e.map((x) => [x.course_code, x.course_name]))
      return uniq(e.map((x) => x.course_code)).map((c) => ({ label: names[c] ? `${c} · ${names[c]}` : c, value: c }))
    }
    default: return []
  }
})
const termOptions = computed(() => [{ label: 'All terms', value: 'ALL' }, ...[...new Set(entries.value.map((e) => e.term_id))].sort().map((t) => ({ label: t, value: t }))])
const shown = computed(() => {
  let list = filterEntries(entries.value, view.value, value.value, term.value)
  const q = search.value.trim().toLowerCase()
  if (view.value === 'all' && q)
    list = list.filter((e) => [e.course_code, e.course_name, e.room_name, e.category, ...e.faculty_ids, ...e.cohorts].some((x) => String(x || '').toLowerCase().includes(q)))
  return list
})

const issueTab = ref('hard')
const ruleFilter = ref(null)
const issueLimit = ref(100)
watch(issueTab, () => ((ruleFilter.value = null), (issueLimit.value = 100)))
const ruleChips = computed(() => {
  const list = issueTab.value === 'hard' ? checks.value : violations.value
  const counts = list.reduce((m, i) => ((m[i.rule] = (m[i.rule] || 0) + 1), m), {})
  return [{ label: 'All', n: list.length, value: '__all' }, ...Object.entries(counts).sort((a, b) => b[1] - a[1]).map(([r, n]) => ({ label: ruleLabel(r), n, value: r }))]
})
const showIssues = ref(true)
const setTimeout = window.setTimeout.bind(window)
const issueList = computed(() => {
  const list = issueTab.value === 'hard' ? checks.value : violations.value
  return ruleFilter.value && ruleFilter.value !== '__all' ? list.filter((i) => i.rule === ruleFilter.value) : list
})

const selected = ref(null)
const entryOpen = ref(false)
function openEntry(e) {
  selected.value = entries.value.find((x) => x.name === e.name) || e
  entryOpen.value = true
}
function focusIssue(i) {
  const name = i.entries?.[0] || entries.value.find((e) => e.session_key === i.session_key)?.name
  const e = entries.value.find((x) => x.name === name)
  if (e) {
    // show the context: cohort view for cohort clashes, room for rooms, faculty otherwise
    if (i.rule?.startsWith('room') && e.room_id) { view.value = 'room'; setTimeout(() => (value.value = e.room_id)) }
    else if (i.rule === 'cohort_clash' && i.message.match(/Cohort ([^ ]+?)[,:]/)) { view.value = 'cohort'; setTimeout(() => (value.value = i.message.match(/Cohort ([^ ]+?)[,:]/)[1])) }
    else if (e.faculty_ids[0]) { view.value = 'faculty'; setTimeout(() => (value.value = e.faculty_ids[0])) }
    openEntry(e)
  } else if (i.faculty_id) { view.value = 'faculty'; setTimeout(() => (value.value = i.faculty_id)) }
  else if (i.cohort) { view.value = 'cohort'; setTimeout(() => (value.value = i.cohort)) }
}

// while dragging: colour each slot by whether the session can go there (same check as "Choose slot & room")
const hints = ref(null)
async function dragStart(e) {
  if (!v.value?.editable) return
  try {
    const r = await call('timetable_app.api.review.move_options', { entry: e.name })
    const out = {}
    for (const o of r.options) out[`${o.day_index}-${o.slot_index}`] = o.issues.length ? 'clash' : !r.needs_room || o.current_room_free ? 'ok' : o.free_rooms.length ? 'room' : 'clash'
    hints.value = out
  } catch {
    hints.value = null
  }
}
const clash = reactive({ open: false, busy: false, issues: [], entry: null, day_index: 0, slot_index: 0, label: '', where: '' })
function clashChoose() {
  clash.open = false
  openEntry(clash.entry)
}
async function clashForce() {
  clash.busy = true
  try {
    const r = await api('timetable_app.api.review.move_entry', { entry: clash.entry.name, day_index: clash.day_index, slot_index: clash.slot_index, force: 1 }, { silent: true })
    if (!r.new_version) toast.success('Moved with clashes')
    clash.open = false
    afterMove(r)
  } catch (e) {
    toast.error(errorMessage(e))
  } finally {
    clash.busy = false
  }
}

async function onDrop({ entry, day_index, slot_index }) {
  hints.value = null
  try {
    const r = await call('timetable_app.api.review.move_entry', { entry: entry.name, day_index, slot_index })
    if (r.saved) {
      if (!r.new_version) toast.success('Session moved')
      return afterMove(r)
    }
    Object.assign(clash, {
      open: true, busy: false, issues: r.issues, entry, day_index, slot_index,
      label: `${entry.course_code} · ${entry.course_name || ''}`.trim(), where: `${v.value.week.days[day_index]} · ${v.value.slots[slot_index]?.label || `Slot ${slot_index}`}`,
    })
  } catch (e) {
    toast.error(e.messages?.[0] || e.message)
  }
}

// the first manual move on a generated version goes into a new "Manual edit of ..." version: open it
function afterMove(r) {
  if (r?.new_version) {
    toast.success('Saved as a new version, "Manual edit of …"; the generated timetable is unchanged')
    return router.push({ name: 'Review', params: { plan: plan.name, version: r.version }, query: route.query })
  }
  reloadAll()
}

function reloadAll() {
  ver.reload().catch(() => {})
  ents.reload().catch(() => {})
  plan.reload()
}
const rechecking = ref(false)
async function recheck() {
  rechecking.value = true
  try {
    await api('timetable_app.api.scheduler.rerun_checks', { version: props.version })
    await ver.reload()
    toast.success('Checks updated')
  } finally {
    rechecking.value = false
  }
}

const menu = computed(() => {
  const x = v.value
  if (!x || x.run_status !== 'Completed') return []
  const row = { ...x, name: x.name }
  const m = []
  const editable = ['Draft', 'Changes Requested'].includes(x.approval_status)
  if (session.is_manager && editable && !(x.programme && !x.keep_from)) m.push({ label: 'Submit for approval', icon: 'lucide-send', onClick: () => actions.submit(row) })
  if (session.is_approver && x.approval_status === 'Submitted') {
    m.push({ label: 'Approve', icon: 'lucide-badge-check', onClick: () => actions.approve(row) })
    m.push({ label: 'Request changes', icon: 'lucide-message-square-warning', onClick: () => actions.requestChanges(row) })
  }
  if (session.is_manager && x.plan_status !== 'Finalised') m.push({ label: 'Create editable copy', icon: 'lucide-copy', onClick: () => actions.copy(row) })
  if (session.is_manager) m.push({ label: 'Rename', icon: 'lucide-pencil', onClick: () => actions.rename(row) })
  m.push({ label: 'Reports', icon: 'lucide-file-spreadsheet', onClick: () => router.push({ name: 'Reports', params: { plan: plan.name }, query: { version: x.name } }) })
  if (x.has_log) m.push({ label: 'Solver log', icon: 'lucide-scroll-text', onClick: showLog })
  return m
})
async function showLog() {
  const log = await api('timetable_app.api.review.get_log', { version: props.version })
  const w = window.open('', '_blank')
  if (w) {
    w.document.title = 'Solver log'
    const pre = w.document.createElement('pre')
    pre.textContent = log || '(empty)'
    w.document.body.appendChild(pre)
  }
}
</script>
