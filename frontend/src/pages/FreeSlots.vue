<template>
  <PageHead title="Free slots">
    <Select v-if="options.length" v-model="version" class="w-64" :options="options" aria-label="Timetable version" />
  </PageHead>
  <div class="tt-view">
    <div class="tt-ph">
      <div>
        <h1>Free slots</h1>
        <p>When a cohort, faculty member or room has nothing timetabled, e.g. to fit in an extra class, a meeting or a make-up session. Faculty and room availability are taken into account.</p>
      </div>
    </div>

    <div v-if="empty" class="tt-card items-center py-10 text-center text-[var(--tt-muted)]">No finished timetable yet.</div>
    <template v-else>
      <section class="tt-card">
        <div class="flex flex-wrap items-center gap-3">
          <div class="tt-seg" role="group" aria-label="Look up">
            <button v-for="k in KINDS" :key="k.value" type="button" :aria-pressed="kind === k.value" @click="kind = k.value">{{ k.label }}</button>
          </div>
          <Combobox v-model="key" class="w-96" :options="keyOptions" :loading="ents.loading"
            :placeholder="`Choose ${KINDS.find((k) => k.value === kind).one} (${keyOptions.length})`" />
          <span v-if="free.data" class="tt-pill acc ml-auto tabular-nums">{{ free.data.length }} of {{ total }} slots free</span>
        </div>
        <ErrorMessage :message="free.error ? errorMessage(free.error) : ''" />
        <p v-if="!key" class="text-[13.5px] text-[var(--tt-muted)]">Choose {{ KINDS.find((k) => k.value === kind).one }} to see their week.</p>
        <div v-else-if="free.loading && !free.data" class="h-48 animate-pulse rounded-[8px] bg-surface-gray-2" />
        <div v-else-if="free.data && week" class="overflow-x-auto">
          <table class="w-full min-w-[36rem] border-separate border-spacing-1 text-[12.5px]">
            <thead><tr><th class="w-28" /><th v-for="d in week.days" :key="d" class="px-1 text-left font-semibold text-[var(--tt-muted)]">{{ d }}</th></tr></thead>
            <tbody>
              <tr v-for="s in week.slots_per_day" :key="s">
                <th class="pr-2 text-left font-medium">{{ slots[s - 1]?.label || `Slot ${s - 1}` }}<small v-if="slots[s - 1]?.start_time" class="block font-normal text-[var(--tt-muted)]">{{ slots[s - 1].start_time }}–{{ slots[s - 1].end_time }}</small></th>
                <td v-for="(d, di) in week.days" :key="d">
                  <div v-if="isFree(di, s - 1)" class="grid h-10 place-items-center rounded-[7px] bg-[var(--tt-accent-soft)] font-medium text-[var(--tt-accent-strong)]">Free</div>
                  <button v-else type="button" class="grid h-10 w-full place-items-center rounded-[7px] border border-[var(--tt-line)] bg-[var(--tt-surface-2)] font-medium text-[var(--tt-muted)] hover:border-[var(--tt-accent)] hover:text-[var(--tt-fg)]"
                    :title="`See what is in ${d} · ${slots[s - 1]?.label || `Slot ${s - 1}`}`" @click="openBusy(di, s - 1)">
                    <span>Busy<span v-if="occupants(di, s - 1).length" class="ml-1 text-[11px] tabular-nums">· {{ occupants(di, s - 1).length }}</span></span>
                  </button>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>
    </template>
  </div>

  <Dialog v-model:open="busyOpen" :title="busyTitle" size="2xl">
    <div v-if="busyCell" class="flex flex-col gap-3">
      <p v-if="!busyCell.items.length" class="tt-issue soft">
        <span class="lucide-calendar-off mt-0.5 size-4 shrink-0" aria-hidden="true" />
        No class is timetabled then: {{ kind === 'room' ? 'the room is marked unavailable at this time (Classrooms & labs).' : kind === 'faculty' ? 'the faculty member is marked unavailable at this time (Faculty availability).' : 'the slot is blocked for this cohort.' }}
      </p>
      <div v-for="e in busyCell.items" :key="e.name" class="rounded-[8px] border border-[var(--tt-line)] p-3">
        <div class="flex flex-wrap items-center gap-2">
          <b class="text-[15px]">{{ sessionLabel(e) }}</b>
          <span class="text-[var(--tt-fg)]">{{ e.course_name }}</span>
          <span class="tt-pill">{{ e.session_type === 'LAB' ? 'Lab' : 'Theory' }}</span>
          <span v-if="(e.duration || 1) > 1" class="tt-pill acc">{{ e.duration }} slots</span>
        </div>
        <dl class="mt-2 grid gap-x-4 gap-y-1 text-[13px] sm:grid-cols-[7rem_minmax(0,1fr)]">
          <dt class="text-[var(--tt-muted)]">Room</dt><dd>{{ e.room_name || e.room_id || 'No room' }}</dd>
          <dt class="text-[var(--tt-muted)]">Faculty</dt><dd>{{ e.faculty_ids.map((f) => ents.data.faculty[f] || f).join(', ') || '—' }}</dd>
          <dt class="text-[var(--tt-muted)]">Cohorts</dt><dd>{{ e.cohorts.join(', ') || '—' }}</dd>
          <dt class="text-[var(--tt-muted)]">Sub-term</dt><dd>{{ e.term_id }}</dd>
          <dt class="text-[var(--tt-muted)]">Category</dt><dd>{{ e.category || '—' }}</dd>
        </dl>
      </div>
      <div class="flex justify-end">
        <router-link class="tt-btn sm" :to="{ name: 'Review', params: { plan: planName, version }, query: { view: kind === 'room' ? 'room' : kind, value: key } }">Open in Review &amp; adjust</router-link>
      </div>
    </div>
  </Dialog>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { Combobox, Dialog, ErrorMessage, Select, createResource } from 'frappe-ui'
import PageHead from '@/components/PageHead.vue'
import { usePlan } from '@/composables/usePlan'
import { useVersionChoice } from '@/composables/useVersionChoice'
import { sessionLabel } from '@/utils/grid'
import { errorMessage } from '@/utils/api'

const KINDS = [{ label: 'Cohort', value: 'cohort', one: 'a cohort' }, { label: 'Faculty', value: 'faculty', one: 'a faculty member' }, { label: 'Room', value: 'room', one: 'a room' }]
const { version, options, empty } = useVersionChoice()
const kind = ref('cohort')
const key = ref('')
// the version's cohorts, faculty and rooms to choose from, and its week
const ents = createResource({ url: 'timetable_app.api.review.get_entries', onError: () => {} })
const ver = createResource({ url: 'timetable_app.api.review.get_version', onError: () => {} })
const free = createResource({ url: 'timetable_app.api.review.get_free_slots', onError: () => {} })
watch(version, (v) => {
  key.value = ''
  free.reset()
  if (!v) return
  ents.submit({ version: v }).catch(() => {})
  ver.submit({ version: v }).catch(() => {})
}, { immediate: true })
watch(kind, () => {
  key.value = ''
  free.reset()
})
watch(key, (k) => (k ? free.submit({ version: version.value, kind: kind.value, key: k }).catch(() => {}) : free.reset()))

const week = computed(() => ver.data?.week || null)
const slots = computed(() => ver.data?.slots || [])
const total = computed(() => (week.value ? week.value.days.length * week.value.slots_per_day : 0))
const isFree = (d, s) => (free.data || []).includes(d * week.value.slots_per_day + s)
// the chosen cohort's / faculty member's / room's classes covering a day and slot
const mine = (e) => (kind.value === 'cohort' ? e.cohorts.includes(key.value) || e.cohorts.includes('ALL') : kind.value === 'faculty' ? e.faculty_ids.includes(key.value) : e.room_id === key.value)
const occupants = (d, s) => (ents.data?.entries || []).filter((e) => mine(e) && e.day_index === d && e.slot_index <= s && s < e.slot_index + (e.duration || 1))
const busyOpen = ref(false)
const busyCell = ref(null)
const keyLabel = computed(() => keyOptions.value.find((o) => o.value === key.value)?.label || key.value)
const busyTitle = computed(() => (busyCell.value ? `${keyLabel.value} · ${busyCell.value.where}` : ''))
function openBusy(d, s) {
  busyCell.value = { where: `${week.value.days[d]} · ${slots.value[s]?.label || `Slot ${s}`}`, items: occupants(d, s) }
  busyOpen.value = true
}
const plan = usePlan()
const planName = plan.name
const keyOptions = computed(() => {
  const d = ents.data
  if (!d) return []
  const uniq = (arr) => [...new Set(arr)].filter(Boolean).sort()
  if (kind.value === 'cohort') return uniq(d.entries.flatMap((e) => e.cohorts)).filter((c) => c !== 'ALL').map((c) => ({ label: c, value: c }))
  if (kind.value === 'faculty')
    return uniq(d.entries.flatMap((e) => e.faculty_ids)).map((f) => ({ label: d.faculty[f] || f, value: f, description: f })).sort((a, b) => a.label.localeCompare(b.label))
  return (d.rooms || []).map((r) => ({ label: `${r.room_name || r.room_id} (${r.capacity || 0})`, value: r.room_id, description: r.building || '' }))
})
</script>
