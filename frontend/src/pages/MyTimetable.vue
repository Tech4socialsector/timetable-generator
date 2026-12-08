<template>
  <PageHead title="My timetable">
    <Select v-if="options.length" v-model="version" class="w-64" :options="options" aria-label="Timetable version" />
  </PageHead>
  <div class="tt-view">
    <div class="tt-ph">
      <div>
        <h1>My timetable</h1>
        <p>The weekly timetable of a cohort, faculty member, room or programme, as students and faculty see it.</p>
      </div>
      <div v-if="value" class="tt-actions">
        <button type="button" class="tt-btn" @click="download('timetable_app.api.calendar.download_ics', { plan: plan.name, kind: view, key: value, version })">
          <span class="lucide-calendar-plus size-[18px]" aria-hidden="true" /> Add to calendar (.ics)
        </button>
      </div>
    </div>

    <div v-if="empty" class="tt-card items-center py-10 text-center text-[var(--tt-muted)]">No timetable has been made for this cycle yet.</div>
    <template v-else-if="data">
      <div class="flex flex-wrap items-center gap-2.5">
        <div class="tt-seg" role="group" aria-label="Whose timetable">
          <button v-for="o in VIEWS" :key="o.value" type="button" :aria-pressed="view === o.value" @click="setView(o.value)">{{ o.label }}</button>
        </div>
        <Combobox v-model="value" class="w-72" :options="valueOptions" :placeholder="`Choose ${viewLabel.toLowerCase()}`" />
        <button v-if="ctx.data?.me && !(view === 'faculty' && value === ctx.data.me.key)" type="button" class="tt-btn sm" @click="showMe">Show mine</button>
        <span class="tt-pill acc ml-auto tabular-nums">{{ shown.length }} sessions a week</span>
      </div>

      <div class="flex flex-col gap-5 xl:flex-row xl:items-start">
        <div class="min-w-0 flex-1 overflow-hidden rounded-[10px] border border-[var(--tt-line)] bg-[var(--tt-surface)]">
          <div v-if="!value" class="p-10 text-center text-[var(--tt-muted)]">Choose a {{ viewLabel.toLowerCase() }} above.</div>
          <TimetableGrid v-else :entries="shown" :slots="data.slots" :week="data.week" :faculty="data.faculty" :show-faculty="view !== 'faculty'" @open="() => {}" />
        </div>
        <aside class="flex w-full shrink-0 flex-col gap-4 xl:w-80">
          <section class="tt-card !gap-2">
            <h2 class="text-[15px] font-semibold">Holidays</h2>
            <p v-if="!ctx.data?.holidays.length" class="text-[13px] text-[var(--tt-muted)]">None set. They are kept on the Semester calendar.</p>
            <ul v-else class="flex flex-col gap-1.5 text-[13.5px]">
              <li v-for="h in ctx.data.holidays" :key="h.date" class="flex justify-between gap-2"><span>{{ h.description }}</span><span class="text-[var(--tt-muted)] tabular-nums">{{ formatDate(h.date) }}</span></li>
            </ul>
          </section>
          <section v-if="meetings.length" class="tt-card !gap-2">
            <h2 class="text-[15px] font-semibold">Programme meetings</h2>
            <ul class="flex flex-col gap-1.5 text-[13.5px]">
              <li v-for="(m, i) in meetings" :key="i"><b>{{ m.program_id }}</b> · {{ m.description || 'Meeting' }}<br /><span class="text-[var(--tt-muted)]">{{ meetingSlots(m) }}</span></li>
            </ul>
          </section>
        </aside>
      </div>
    </template>
    <div v-else class="h-60 animate-pulse rounded-[10px] bg-surface-gray-2" />
  </div>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { Combobox, Select, createResource } from 'frappe-ui'
import PageHead from '@/components/PageHead.vue'
import TimetableGrid from '@/components/TimetableGrid.vue'
import { usePlan } from '@/composables/usePlan'
import { useVersionChoice } from '@/composables/useVersionChoice'
import { download } from '@/utils/api'
import { filterEntries } from '@/utils/grid'
import { slotName, splitList } from '@/utils/timetable'

const VIEWS = [{ label: 'Cohort', value: 'cohort' }, { label: 'Faculty', value: 'faculty' }, { label: 'Room', value: 'room' }, { label: 'Programme', value: 'programme' }]
const plan = usePlan()
const { version, options, empty } = useVersionChoice()
const ctx = createResource({ url: 'timetable_app.api.calendar.get_my_context', method: 'GET', params: { plan: plan.name }, auto: true, onError: () => {} })
const ver = createResource({ url: 'timetable_app.api.review.get_version', onError: () => {} })
const ents = createResource({ url: 'timetable_app.api.review.get_entries', onError: () => {} })
watch(version, (v) => {
  if (!v) return
  ver.submit({ version: v }).catch(() => {})
  ents.submit({ version: v }).catch(() => {})
}, { immediate: true })
const data = computed(() => (ver.data?.name === version.value && ents.data ? { ...ver.data, ...ents.data } : null))

const view = ref('cohort')
const value = ref(null)
const viewLabel = computed(() => VIEWS.find((v) => v.value === view.value)?.label || '')
function setView(v) {
  view.value = v
  value.value = null
}
function showMe() {
  view.value = 'faculty'
  value.value = ctx.data.me.key
}
watch(() => ctx.data, (c) => { if (c?.me && !value.value) showMe() }, { immediate: true })

const valueOptions = computed(() => {
  const e = data.value?.entries || []
  const uniq = (arr) => [...new Set(arr)].filter(Boolean).sort()
  switch (view.value) {
    case 'cohort': return uniq(e.flatMap((x) => x.cohorts)).filter((c) => c !== 'ALL')
    case 'faculty': return uniq(e.flatMap((x) => x.faculty_ids)).map((f) => ({ label: data.value.faculty[f] || f, value: f })).sort((a, b) => a.label.localeCompare(b.label))
    case 'room': return (data.value?.rooms || []).map((r) => ({ label: r.room_name || r.room_id, value: r.room_id }))
    default: return uniq(e.flatMap((x) => x.program_ids))
  }
})
const shown = computed(() => (value.value ? filterEntries(data.value?.entries || [], view.value, value.value, null) : []))
const programmes = computed(() => new Set(shown.value.flatMap((e) => e.program_ids)))
const meetings = computed(() => (ctx.data?.meetings || []).filter((m) => programmes.value.has((m.program_id || '').toUpperCase())))
const meetingSlots = (m) =>
  parseIntsList(m.meeting_slots).map((n) => slotName(n, data.value.slots, data.value.week.slots_per_day, data.value.week.days)).join(', ')
const parseIntsList = (v) => splitList(v).map((x) => parseInt(x, 10)).filter((x) => !Number.isNaN(x))
const formatDate = (d) => new Date(`${d}T00:00`).toLocaleDateString(undefined, { day: 'numeric', month: 'short' })
</script>
