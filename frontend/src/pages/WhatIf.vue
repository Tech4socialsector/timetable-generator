<template>
  <PageHead title="What-if">
    <Select v-if="options.length" v-model="version" class="w-64" :options="options" aria-label="Timetable version" />
  </PageHead>
  <div class="tt-view">
    <div class="tt-ph">
      <div>
        <h1>What-if</h1>
        <p>Try moving classes, or see what a faculty absence or a room closure would hit. Nothing is saved unless you apply moves.</p>
      </div>
    </div>

    <div v-if="empty" class="tt-card items-center py-10 text-center text-[var(--tt-muted)]">No finished timetable yet to try changes on.</div>
    <template v-else-if="data">
      <div class="tt-seg" role="group" aria-label="What to try">
        <button type="button" :aria-pressed="mode === 'moves'" @click="mode = 'moves'">Move classes</button>
        <button type="button" :aria-pressed="mode === 'absence'" @click="mode = 'absence'">Absence or closure</button>
      </div>

      <template v-if="mode === 'absence'">
        <section class="tt-card">
          <div class="tt-card-h"><div><h2>Who or what is unavailable</h2><p>A faculty member away for a day or one slot, or a room closed for the week, a day or a slot.</p></div></div>
          <div class="grid gap-3 md:grid-cols-[10rem_minmax(0,2fr)_repeat(2,minmax(0,1fr))_auto] md:items-end">
            <Select v-model="abs.kind" :options="[{ label: 'Faculty away', value: 'faculty' }, { label: 'Room closed', value: 'room' }]" label="Case" />
            <Combobox v-model="abs.key" :options="abs.kind === 'faculty' ? facultyOptions : roomChoices" :label="abs.kind === 'faculty' ? 'Faculty member' : 'Room'" />
            <Select v-model="abs.day" :options="[...(abs.kind === 'room' ? [{ label: 'Whole week', value: 'all' }] : []), ...dayOptions]" label="Day" />
            <Select v-model="abs.slot" :options="[{ label: 'Whole day', value: 'all' }, ...slotOptions]" label="Slot" :disabled="abs.day === 'all'" />
            <button type="button" class="tt-btn primary" :disabled="!abs.key || (abs.kind === 'faculty' && abs.day === 'all') || absBusy" @click="tryAbsence">See effect</button>
          </div>
        </section>
        <section v-if="absResult" class="tt-card">
          <div class="tt-card-h"><div><h2>{{ absResult.affected.length }} {{ absResult.affected.length === 1 ? 'class is' : 'classes are' }} hit</h2>
            <p>{{ absResult.kind === 'faculty' ? 'Clash-free slots each class could move to, keeping its room.' : 'Suitable rooms free at the same time.' }}</p></div></div>
          <p v-if="!absResult.affected.length" class="tt-issue ok"><span class="lucide-circle-check-big size-4 shrink-0" aria-hidden="true" />Nothing is timetabled then.</p>
          <div v-else class="tt-tbl-wrap">
            <table class="tt-tbl">
              <thead><tr><th>Class</th><th>Now</th><th>{{ absResult.kind === 'faculty' ? 'Could move to' : 'Free rooms' }}</th><th v-if="absResult.kind === 'faculty'"><span class="sr-only">Try</span></th></tr></thead>
              <tbody>
                <tr v-for="a in absResult.affected" :key="a.entry">
                  <td><b>{{ a.session_key }}</b> <span class="text-[var(--tt-muted)]">{{ a.course_name }}</span></td>
                  <td>{{ a.where }}</td>
                  <td>
                    <span v-if="!a.options.length" class="tt-pill bad">None</span>
                    <template v-else><span v-for="o in a.options.slice(0, 8)" :key="o" class="tt-pill acc mb-1 mr-1">{{ o }}</span><span v-if="a.options.length > 8" class="text-[12px] text-[var(--tt-muted)]">+{{ a.options.length - 8 }} more</span></template>
                  </td>
                  <td v-if="absResult.kind === 'faculty'" class="text-right"><button type="button" class="tt-btn sm" @click="pickFromAbsence(a)">Try a move</button></td>
                </tr>
              </tbody>
            </table>
          </div>
        </section>
      </template>

      <template v-else>
      <section class="tt-card">
        <div class="tt-card-h"><div><h2>1. Choose a move</h2><p>Pick a session, then where it should go.</p></div></div>
        <div class="grid gap-3 md:grid-cols-[minmax(0,2fr)_repeat(3,minmax(0,1fr))_auto] md:items-end">
          <Combobox v-model="pick.entry" :options="sessionOptions" label="Session" placeholder="Search course, faculty, room…" />
          <Select v-model="pick.day" :options="dayOptions" label="Day" />
          <Select v-model="pick.slot" :options="slotOptions" label="Slot" />
          <Select v-model="pick.room" :options="roomOptions" label="Room" />
          <button type="button" class="tt-btn primary" :disabled="!pick.entry || pick.day === null || pick.slot === null" @click="addMove">
            <span class="lucide-plus size-4" aria-hidden="true" /> Add
          </button>
        </div>
        <p v-if="chosen" class="text-[13px] text-[var(--tt-muted)]">Now: {{ data.week.days[chosen.day_index] }} · {{ slotLabel(chosen.slot_index) }}{{ chosen.room_id ? ` · ${chosen.room_id}` : '' }}</p>
      </section>

      <section class="tt-card">
        <div class="tt-card-h">
          <div><h2>2. Moves to try ({{ moves.length }})</h2><p>Moves are checked together, as if made at the same time.</p></div>
          <div class="tt-actions">
            <button type="button" class="tt-btn" :disabled="!moves.length || checking" @click="check"><span class="lucide-flask-conical size-4" aria-hidden="true" /> Check</button>
            <button v-if="editable" type="button" class="tt-btn primary" :disabled="!result || applying" :title="!result ? 'Check the moves first' : ''" @click="apply">Apply to this version</button>
          </div>
        </div>
        <p v-if="!moves.length" class="text-[13.5px] text-[var(--tt-muted)]">No moves yet.</p>
        <div v-else class="tt-tbl-wrap">
          <table class="tt-tbl">
            <thead><tr><th>Session</th><th>From</th><th>To</th><th><span class="sr-only">Remove</span></th></tr></thead>
            <tbody>
              <tr v-for="(m, i) in moves" :key="m.entry">
                <td><b>{{ m.label }}</b></td><td class="text-[var(--tt-muted)]">{{ m.from }}</td><td class="font-medium">{{ m.to }}</td>
                <td class="text-right"><button type="button" class="tt-btn sm" @click="removeMove(i)">Remove</button></td>
              </tr>
            </tbody>
          </table>
        </div>
        <p v-if="!editable && moves.length" class="text-[12.5px] text-[var(--tt-muted)]">This version can't be changed here{{ isPublished ? '; ask for the move on Change requests' : ' (only draft versions, by the programme office)' }}.</p>
      </section>

      <section v-if="result" class="tt-card">
        <div class="tt-card-h"><div><h2>3. Effect</h2></div></div>
        <div class="tt-tiles">
          <div class="tt-tile"><span>Hard issues now</span><b>{{ result.before }}</b></div>
          <div class="tt-tile" :class="result.after > result.before ? '!border-[var(--tt-bad)]' : result.after < result.before ? '!border-[var(--tt-accent)]' : ''">
            <span>After the moves</span><b :class="{ 'text-[var(--tt-bad)]': result.after > result.before, 'text-[var(--tt-accent)]': result.after < result.before }">{{ result.after }}</b>
            <small>{{ result.after === result.before ? 'No change' : result.after > result.before ? `${result.after - result.before} more` : `${result.before - result.after} fewer` }}</small>
          </div>
        </div>
        <ul class="flex flex-col gap-2">
          <li v-for="(i, n) in result.new" :key="`n${n}`" class="tt-issue hard"><span class="lucide-circle-x mt-0.5 size-4 shrink-0" aria-hidden="true" /><span><b class="block text-[12.5px]">New: {{ ruleLabel(i.rule) }}</b><span class="text-[var(--tt-fg)]">{{ i.message }}</span></span></li>
          <li v-for="(i, n) in result.resolved" :key="`r${n}`" class="tt-issue ok"><span class="lucide-circle-check mt-0.5 size-4 shrink-0" aria-hidden="true" /><span><b class="block text-[12.5px]">Resolved: {{ ruleLabel(i.rule) }}</b>{{ i.message }}</span></li>
          <li v-if="!result.new.length && !result.resolved.length" class="tt-notice"><span class="ic lucide-info size-4 shrink-0" aria-hidden="true" />The moves neither add nor remove clashes.</li>
        </ul>
      </section>
      </template>
    </template>
    <div v-else class="h-40 animate-pulse rounded-[10px] bg-surface-gray-2" />
  </div>
</template>

<script setup>
import { computed, reactive, ref, watch } from 'vue'
import { Combobox, Select, createResource, dialog, toast } from 'frappe-ui'
import PageHead from '@/components/PageHead.vue'
import { usePlan } from '@/composables/usePlan'
import { useVersionChoice } from '@/composables/useVersionChoice'
import { api } from '@/utils/api'
import { sessionLabel } from '@/utils/grid'
import { ruleLabel } from '@/utils/timetable'

const plan = usePlan()
const { version, options, empty, current } = useVersionChoice()
const ver = createResource({ url: 'timetable_app.api.review.get_version', onError: () => {} })
const ents = createResource({ url: 'timetable_app.api.review.get_entries', onError: () => {} })
const moves = ref([])
const result = ref(null)
const checking = ref(false)
const applying = ref(false)
const pick = reactive({ entry: null, day: null, slot: null, room: '__keep' })
const mode = ref('moves')
const abs = reactive({ kind: 'faculty', key: null, day: 0, slot: 'all' })
const absResult = ref(null)
const absBusy = ref(false)
watch(() => abs.kind, (k) => {
  abs.key = null
  abs.day = k === 'room' ? 'all' : 0
  abs.slot = 'all'
  absResult.value = null
})
async function tryAbsence() {
  absBusy.value = true
  try {
    absResult.value = await api('timetable_app.api.timetable_checks.try_absence', {
      version: version.value, kind: abs.kind, key: abs.key, day_index: abs.day === 'all' ? null : abs.day, slot_index: abs.slot === 'all' || abs.day === 'all' ? null : abs.slot,
    })
  } finally {
    absBusy.value = false
  }
}
function pickFromAbsence(a) {
  mode.value = 'moves'
  pick.entry = a.entry
}
function load(v) {
  if (!v) return
  moves.value = []
  result.value = null
  absResult.value = null
  ver.submit({ version: v }).catch(() => {})
  ents.submit({ version: v }).catch(() => {})
}
watch(version, load, { immediate: true })
const data = computed(() => (ver.data?.name === version.value && ents.data ? { ...ver.data, ...ents.data } : null))
const editable = computed(() => !!data.value?.editable)
const isPublished = computed(() => current.value?.approval_status === 'Approved')
const slotLabel = (i) => data.value?.slots?.[i]?.label || `Slot ${i}`

const sessionOptions = computed(() =>
  (data.value?.entries || []).map((e) => ({ label: `${sessionLabel(e)} · ${e.course_name || ''}`, value: e.name, description: e.faculty_ids.map((f) => data.value.faculty[f] || f).join(', ') })),
)
const chosen = computed(() => data.value?.entries.find((e) => e.name === pick.entry) || null)
watch(chosen, (e) => {
  if (!e) return
  pick.day = e.day_index
  pick.slot = e.slot_index
  pick.room = '__keep'
})
const facultyOptions = computed(() => Object.entries(data.value?.faculty || {}).map(([id, name]) => ({ label: name || id, value: id })).sort((a, b) => a.label.localeCompare(b.label)))
const roomChoices = computed(() => (data.value?.rooms || []).map((r) => ({ label: r.room_name || r.room_id, value: r.room_id })))
const dayOptions = computed(() => (data.value?.week.days || []).map((d, i) => ({ label: d, value: i })))
const slotOptions = computed(() => (data.value?.slots || []).map((s, i) => ({ label: `${s.label}${s.start_time ? ` (${s.start_time})` : ''}`, value: i })))
const roomOptions = computed(() => [
  { label: 'Keep its room', value: '__keep' }, { label: 'No room', value: '__none' },
  ...(data.value?.rooms || []).map((r) => ({ label: `${r.room_name || r.room_id} (${r.capacity || 0})`, value: r.room_id })),
])

function addMove() {
  const e = chosen.value
  const room = pick.room === '__keep' ? e.room_id : pick.room === '__none' ? '' : pick.room
  const where = (d, s, r) => `${data.value.week.days[d]} · ${slotLabel(s)}${r ? ` · ${r}` : ''}`
  moves.value = [
    ...moves.value.filter((m) => m.entry !== e.name),
    { entry: e.name, day_index: pick.day, slot_index: pick.slot, room_id: room, label: sessionLabel(e), from: where(e.day_index, e.slot_index, e.room_id), to: where(pick.day, pick.slot, room) },
  ]
  result.value = null
  pick.entry = null
}
function removeMove(i) {
  moves.value = moves.value.filter((_m, n) => n !== i)
  result.value = null
}
async function check() {
  checking.value = true
  try {
    result.value = await api('timetable_app.api.timetable_checks.simulate', {
      version: version.value,
      moves: moves.value.map(({ entry, day_index, slot_index, room_id }) => ({ entry, day_index, slot_index, room_id })),
    })
  } finally {
    checking.value = false
  }
}
function apply() {
  dialog.confirm({
    title: `Apply ${moves.value.length} move${moves.value.length === 1 ? '' : 's'}?`,
    message: result.value.after > result.value.before ? `This adds ${result.value.after - result.value.before} clashes to the version.` : 'The moves are saved to this draft version.',
    confirmLabel: 'Apply',
    onConfirm: async () => {
      applying.value = true
      try {
        for (const m of moves.value) await api('timetable_app.api.review.move_entry', { entry: m.entry, day_index: m.day_index, slot_index: m.slot_index, room_id: m.room_id, force: 1 }, { silent: true })
        toast.success('Moves applied')
        load(version.value)
        plan.reload()
      } finally {
        applying.value = false
      }
    },
  })
}
</script>
