<template>
  <PageHead title="Timetable checks">
    <Select v-if="options.length" v-model="version" class="w-64" :options="options" aria-label="Timetable version" />
  </PageHead>
  <div class="tt-view">
    <div class="tt-ph">
      <div>
        <h1>Timetable checks</h1>
        <p>Clashes and missed preferences in a timetable version, where they happen in the week, and sessions it does not place.</p>
      </div>
      <div v-if="version" class="tt-actions">
        <router-link class="tt-btn" :to="{ name: 'Review', params: { plan: plan.name, version } }"><span class="lucide-grid-3x3 size-[18px]" aria-hidden="true" /> Review &amp; adjust</router-link>
      </div>
    </div>

    <div v-if="empty" class="tt-card items-center py-10 text-center text-[var(--tt-muted)]">
      No finished timetable yet. Generate one on <router-link class="text-[var(--tt-accent)] underline" :to="{ name: 'Generate', params: { plan: plan.name } }">Check &amp; generate</router-link>.
    </div>
    <ErrorMessage v-else-if="res.error" :message="errorMessage(res.error)" />
    <template v-else-if="d">
      <div class="tt-tiles">
        <div class="tt-tile"><span>Sessions</span><b>{{ d.sessions }}</b><small>in {{ d.version.version_label || d.version.name }}</small></div>
        <div class="tt-tile" :class="{ '!border-[var(--tt-bad)]': d.hard.length }"><span>Hard issues</span><b :class="{ 'text-[var(--tt-bad)]': d.hard.length }">{{ d.hard.length }}</b><small>{{ d.hard.length ? 'Clashes that break a rule' : 'Every hard rule is met' }}</small></div>
        <div class="tt-tile" :class="{ '!border-[var(--tt-brand-2)]': d.soft.length }"><span>Preference misses</span><b :class="{ 'text-[var(--tt-warn)]': d.soft.length }">{{ d.soft.length }}</b><small>Switched-off preferences are not counted</small></div>
        <div class="tt-tile" :class="{ '!border-[var(--tt-bad)]': unplacedCount }"><span>Unplaced sessions</span><b :class="{ 'text-[var(--tt-bad)]': unplacedCount }">{{ unplacedCount }}</b><small>{{ d.unplaced.length }} courses</small></div>
      </div>

      <section class="tt-card">
        <div class="tt-card-h">
          <div><h2>Week heatmap</h2><p>How many classes run at the same time in each day and slot, across the campus. Click a slot to list its classes and any clashes; a red outline marks slots with clashes.</p></div>
        </div>
        <div class="overflow-x-auto">
          <table class="w-full min-w-[36rem] border-separate border-spacing-1 text-[12.5px]">
            <thead><tr><th class="w-28" /><th v-for="(s, i) in d.slots" :key="i" class="px-1 text-left font-medium text-[var(--tt-muted)]">{{ s.label }}</th></tr></thead>
            <tbody>
              <tr v-for="(day, di) in d.heat" :key="di">
                <th class="pr-2 text-left font-semibold">{{ d.week.days[di] }}</th>
                <td v-for="(cell, si) in day" :key="si">
                  <button type="button" class="flex h-12 w-full flex-col items-center justify-center rounded-[7px] border text-[12px] transition"
                    :class="[cell.clashes ? 'border-2 border-[var(--tt-bad)]' : 'border-[var(--tt-line-soft)]', picked === `${di}-${si}` ? 'outline outline-2 outline-offset-1 outline-[var(--tt-accent)]' : '']"
                    :style="{ background: heatColor(cell.sessions) }" :aria-label="`${d.week.days[di]} ${d.slots[si]?.label}: ${cell.sessions} sessions, ${cell.clashes} clashes`"
                    @click="picked = picked === `${di}-${si}` ? null : `${di}-${si}`">
                    <b class="text-[15px] tabular-nums">{{ cell.sessions }}</b>
                    <span v-if="cell.clashes" class="text-[11px] font-semibold text-[var(--tt-bad)]">{{ cell.clashes }} clash{{ cell.clashes === 1 ? '' : 'es' }}</span>
                  </button>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
        <div class="tt-legend">
          <span><i style="background: var(--tt-surface-2)" /> no sessions</span>
          <span><i style="background: color-mix(in srgb, var(--tt-accent) 55%, var(--tt-surface))" /> busiest slot</span>
          <span><i class="!border-2 !border-[var(--tt-bad)]" /> has clashes</span>
          <button v-if="picked" type="button" class="tt-btn sm ml-auto" @click="picked = null">Show all issues</button>
        </div>
      </section>

      <section v-if="picked" class="tt-card">
        <div class="tt-card-h">
          <div>
            <h2>{{ cellClasses.length }} {{ cellClasses.length === 1 ? 'class' : 'classes' }} on {{ cellLabel }}</h2>
            <p>Every session running in this slot, across all programmes and rooms. Two-slot sessions are listed in both slots.</p>
          </div>
          <div class="tt-actions items-center">
            <TextInput v-model="cellQ" type="search" placeholder="Course, faculty, room, cohort" class="w-60" />
            <button type="button" class="tt-btn sm" @click="picked = null">Close</button>
          </div>
        </div>
        <div v-if="ents.loading && !ents.data" class="h-32 animate-pulse rounded-[8px] bg-surface-gray-2" />
        <div v-else class="tt-tbl-wrap max-h-[26rem] overflow-y-auto">
          <table class="tt-tbl">
            <thead class="sticky top-0"><tr><th>Course</th><th>Title</th><th>Room</th><th>Faculty</th><th>Cohorts</th><th>Sub-term</th></tr></thead>
            <tbody>
              <tr v-for="e in shownCellClasses" :key="e.name">
                <td class="whitespace-nowrap font-medium">{{ sessionLabel(e) }}</td>
                <td>{{ e.course_name }}</td>
                <td class="whitespace-nowrap">{{ e.room_name || e.room_id || '—' }}</td>
                <td>{{ e.faculty_ids.map((f) => ents.data.faculty[f] || f).join(', ') || '—' }}</td>
                <td class="text-[var(--tt-muted)]">{{ e.cohorts.join(', ') }}</td>
                <td class="whitespace-nowrap text-[var(--tt-muted)]">{{ e.term_id }}</td>
              </tr>
              <tr v-if="!shownCellClasses.length"><td colspan="6" class="py-6 text-center text-[var(--tt-muted)]">No classes match.</td></tr>
            </tbody>
          </table>
        </div>
      </section>

      <section class="tt-card">
        <div class="tt-card-h">
          <div class="tt-seg" role="tablist" aria-label="Issues">
            <button type="button" role="tab" :aria-pressed="tab === 'hard'" @click="setTab('hard')">Hard issues ({{ d.hard.length }})</button>
            <button type="button" role="tab" :aria-pressed="tab === 'soft'" @click="setTab('soft')">Preference misses ({{ d.soft.length }})</button>
          </div>
          <span v-if="picked" class="tt-pill acc">{{ d.week.days[+picked.split('-')[0]] }} · {{ d.slots[+picked.split('-')[1]]?.label }}</span>
        </div>
        <div v-if="byRule.length > 1" class="flex flex-wrap gap-1.5">
          <button type="button" class="tt-fchip" :aria-pressed="!rule" @click="rule = null">All<span class="n">{{ (tab === 'hard' ? d.hard : d.soft).length }}</span></button>
          <button v-for="r in byRule" :key="r.rule" type="button" class="tt-fchip" :aria-pressed="rule === r.rule" @click="rule = r.rule">{{ ruleLabel(r.rule) }}<span class="n">{{ r.count }}</span></button>
        </div>
        <ul class="flex flex-col gap-2">
          <li v-if="!list.length" class="tt-issue ok"><span class="lucide-circle-check-big size-4 shrink-0" aria-hidden="true" />{{ tab === 'hard' ? 'No clashes here.' : 'No preference misses here.' }}</li>
          <li v-for="(i, n) in list.slice(0, limit)" :key="n" class="tt-issue" :class="tab">
            <span :class="tab === 'hard' ? 'lucide-circle-x' : 'lucide-circle-alert'" class="mt-0.5 size-4 shrink-0" aria-hidden="true" />
            <span class="min-w-0"><b class="block text-[12.5px]">{{ ruleLabel(i.rule) }}</b><span class="text-[var(--tt-fg)]">{{ i.message }}</span></span>
          </li>
          <li v-if="list.length > limit" class="text-center"><button type="button" class="tt-btn sm" @click="limit += 100">Show more</button></li>
        </ul>
      </section>

      <section v-if="d.unplaced.length" class="tt-card">
        <div class="tt-card-h"><div><h2>Sessions not placed</h2><p>Courses in the Course Plan with fewer sessions in this version than they need.</p></div></div>
        <div class="tt-tbl-wrap">
          <table class="tt-tbl">
            <thead><tr><th>Course</th><th class="num">Needs</th><th class="num">Missing</th><th>Why</th></tr></thead>
            <tbody>
              <tr v-for="u in d.unplaced" :key="u.section_key">
                <td><b>{{ u.course_code }}</b> · {{ u.section_number }} <span class="text-[var(--tt-muted)]">{{ u.course_name }}</span></td>
                <td class="num">{{ u.expected }}</td><td class="num font-semibold text-[var(--tt-bad)]">{{ u.missing }}</td>
                <td class="text-[var(--tt-muted)]">{{ u.reason }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>
    </template>
    <div v-else class="h-60 animate-pulse rounded-[10px] bg-surface-gray-2" />
  </div>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { ErrorMessage, Select, TextInput, createResource } from 'frappe-ui'
import PageHead from '@/components/PageHead.vue'
import { usePlan } from '@/composables/usePlan'
import { useVersionChoice } from '@/composables/useVersionChoice'
import { errorMessage } from '@/utils/api'
import { sessionLabel } from '@/utils/grid'
import { ruleLabel } from '@/utils/timetable'

const plan = usePlan()
const { version, options, empty } = useVersionChoice()
const res = createResource({ url: 'timetable_app.api.timetable_checks.get_checks', method: 'GET', onError: () => {} })
watch(version, (v) => v && res.submit({ version: v }).catch(() => {}), { immediate: true })
const d = computed(() => (res.data?.version?.name === version.value ? res.data : null))

// classes in the clicked heatmap cell (loaded once per version, on first click)
const ents = createResource({ url: 'timetable_app.api.review.get_entries', onError: () => {} })
const cellQ = ref('')
const cellLabel = computed(() => {
  if (!picked.value || !d.value) return ''
  const [di, si] = picked.value.split('-').map(Number)
  return `${d.value.week.days[di]} · ${d.value.slots[si]?.label || `Slot ${si}`}`
})
const cellClasses = computed(() => {
  if (!picked.value || !ents.data) return []
  const [di, si] = picked.value.split('-').map(Number)
  return ents.data.entries
    .filter((e) => e.day_index === di && e.slot_index <= si && si < e.slot_index + (e.duration || 1))
    .sort((a, b) => sessionLabel(a).localeCompare(sessionLabel(b)))
})
const shownCellClasses = computed(() => {
  const q = cellQ.value.trim().toLowerCase()
  if (!q) return cellClasses.value
  return cellClasses.value.filter((e) => [e.course_code, e.course_name, e.room_id, e.room_name, ...e.faculty_ids, ...e.cohorts, ...e.faculty_ids.map((f) => ents.data.faculty[f])].some((x) => String(x || '').toLowerCase().includes(q)))
})

const tab = ref('hard')
const rule = ref(null)
const picked = ref(null)
watch(picked, (p) => {
  if (p && version.value && ents.params?.version !== version.value) ents.submit({ version: version.value }).catch(() => {})
})
watch(version, () => (picked.value = null))
const limit = ref(100)
function setTab(t) {
  tab.value = t
  rule.value = null
  limit.value = 100
}
const unplacedCount = computed(() => (d.value?.unplaced || []).reduce((n, u) => n + u.missing, 0))
const maxSessions = computed(() => Math.max(1, ...(d.value?.heat || []).flat().map((c) => c.sessions)))
const heatColor = (n) => (n ? `color-mix(in srgb, var(--tt-accent) ${Math.round(8 + (47 * n) / maxSessions.value)}%, var(--tt-surface))` : 'var(--tt-surface-2)')

// issues in the picked heatmap cell: those naming a session that sits in that day and slot
const cellIssue = (i) => {
  if (!picked.value) return true
  const [di, si] = picked.value.split('-').map(Number)
  return (i.cells || []).includes(di * d.value.week.slots_per_day + si)
}
const base = computed(() => (d.value ? (tab.value === 'hard' ? d.value.hard : d.value.soft) : []).filter(cellIssue))
const byRule = computed(() => (d.value ? (tab.value === 'hard' ? d.value.hard_by_rule : d.value.soft_by_rule) : []))
const list = computed(() => base.value.filter((i) => !rule.value || i.rule === rule.value))
</script>
