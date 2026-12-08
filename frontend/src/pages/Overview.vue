<template>
  <PageHead title="Overview" />
  <div class="tt-view">
    <div class="tt-ph">
      <div>
        <h1>Overview</h1>
        <p>{{ subtitle }}</p>
      </div>
      <div class="tt-actions">
        <router-link class="tt-btn" :to="to('Sections')"><span class="lucide-book-open size-[18px]" aria-hidden="true" /> Course Plan</router-link>
        <router-link class="tt-btn primary" :to="nextStep ? to(nextStep.route) : to('Reports')">
          {{ nextStep ? `Next: ${nextStep.label}` : 'Open outputs' }} <span class="lucide-arrow-right size-[18px]" aria-hidden="true" />
        </router-link>
      </div>
    </div>

    <div v-if="ov?.running" class="tt-notice">
      <span class="ic lucide-loader-circle size-[18px] shrink-0 animate-spin" aria-hidden="true" />
      <span class="flex-1">A timetable is being generated. You can keep working; it appears under Versions when it finishes.</span>
      <router-link class="tt-btn sm" :to="to('Generate')">View progress</router-link>
    </div>
    <div v-else-if="ov?.plan.status === 'Finalised'" class="tt-notice">
      <span class="ic lucide-badge-check size-[18px] shrink-0" aria-hidden="true" />
      <span class="flex-1">This semester plan is finalised. The approved timetable is published and data is locked until the semester plan is reopened.</span>
    </div>

    <div v-if="dash.error" class="tt-card"><ErrorMessage :message="errorMessage(dash.error)" /></div>
    <template v-else-if="!ov || !d">
      <div class="h-[150px] animate-pulse rounded-[10px] bg-surface-gray-2" />
      <div class="tt-tiles"><div v-for="k in 5" :key="k" class="h-[104px] animate-pulse rounded-[10px] bg-surface-gray-2" /></div>
    </template>
    <template v-else>
      <TermProgress :plan="plan.name" :steps="ov.steps" />

      <div class="tt-tiles">
        <router-link class="tt-tile" :to="to('Sections')"><span>Course sections</span><b>{{ ov.counts['TT Section'] }}</b><small>{{ d.cohorts }} cohorts</small></router-link>
        <router-link class="tt-tile" :to="to('Sections')"><span>Sessions per week</span><b>{{ d.sessions }}</b><small>{{ d.slots_per_day }} slots a day</small></router-link>
        <router-link class="tt-tile" :to="to('Faculty')">
          <span>Faculty in Course Plan</span><b>{{ ov.badges?.faculty_in_course_plan ?? ov.counts['TT Faculty'] }}</b>
          <small :class="{ warn: noAvail }">{{ noAvail ? `${noAvail} without availability` : 'All availability entered' }}</small>
        </router-link>
        <router-link class="tt-tile" :to="to('Rooms')"><span>Rooms &amp; labs</span><b>{{ ov.counts['TT Room'] }}</b><small>{{ d.labs }} labs · {{ d.seats.toLocaleString('en-IN') }} seats</small></router-link>
        <router-link class="tt-tile" :to="d.active ? { name: 'Review', params: { plan: plan.name, version: d.active.name } } : to('Generate')">
          <span>Active timetable</span><b :title="d.active?.version_label">{{ d.active ? d.active.version_label : 'None' }}</b>
          <small :class="{ warn: d.active?.hard_issues }">{{ d.active ? `${d.active.entries_count} placed · ${d.active.soft_issues} soft issues · ${d.active.approval_status}` : 'Generate a first draft' }}</small>
        </router-link>
      </div>

      <div class="tt-cols">
        <NeedsAttention :plan="plan.name" :readiness="ov.readiness" />
        <section class="tt-card">
          <div class="tt-card-h"><h2>Recent activity</h2></div>
          <div v-if="d.activity.length" class="tt-rowlist">
            <div v-for="(a, i) in d.activity" :key="i">
              <span class="tt-muted min-w-[110px] text-[12.5px] tabular-nums">{{ fdate(a.at) }}</span>
              <div class="t"><span class="!text-[var(--tt-fg)]">{{ a.message }}</span><span class="!text-xs">{{ a.by }}</span></div>
            </div>
          </div>
          <p v-else class="tt-muted text-[13.5px]">Nothing has changed in this semester plan yet.</p>
        </section>
      </div>

      <PenaltyChart v-if="d.trend.length" :plan="plan.name" :data="d.trend" />

      <section v-if="d.active && d.room_use.length" class="tt-card">
        <div class="tt-card-h">
          <div><h2>Room use · {{ d.active.version_label }}</h2><p>Share of the {{ d.week_slots }} weekly slots each room is booked.</p></div>
          <router-link class="tt-btn sm" :to="to('Reports')">Full report</router-link>
        </div>
        <div class="flex flex-col gap-2.5">
          <div v-for="r in d.room_use" :key="r.room" class="tt-ubar" :title="`${r.room}: ${r.slots} of ${d.week_slots} slots`">
            <span class="tt-mono truncate">{{ r.room }}</span>
            <div class="tt-bar"><i :style="{ width: `${Math.min(100, r.pct)}%` }" /></div>
            <span class="tt-muted text-right tabular-nums">{{ r.pct }}%</span>
          </div>
        </div>
      </section>
    </template>
  </div>
</template>

<script setup>
import { computed, onMounted } from 'vue'
import { createResource, ErrorMessage } from 'frappe-ui'
import NeedsAttention from '@/components/overview/NeedsAttention.vue'
import PenaltyChart from '@/components/overview/PenaltyChart.vue'
import TermProgress from '@/components/overview/TermProgress.vue'
import PageHead from '@/components/PageHead.vue'
import { usePlan } from '@/composables/usePlan'
import { errorMessage } from '@/utils/api'

const plan = usePlan()
const ov = computed(() => plan.overview.data)
const dash = createResource({
  url: 'timetable_app.api.session.get_dashboard',
  method: 'GET',
  makeParams: () => ({ plan: plan.name }),
  auto: true,
  onError: () => {},
})
const d = computed(() => dash.data)
onMounted(() => plan.overview.data && plan.overview.reload().catch(() => {}))

const to = (name) => ({ name, params: { plan: plan.name } })
const nextStep = computed(() => ov.value?.steps.find((s) => s.current))
const noAvail = computed(() => ov.value?.badges?.faculty_no_availability || 0)

const ddate = (s) => (s ? new Date(`${s}T00:00`).toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' }) : 'Not set')
const fdate = (t) => new Date(String(t).replace(' ', 'T')).toLocaleString('en-IN', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' })
const subtitle = computed(() => {
  const p = ov.value?.plan
  if (!p) return ''
  return [p.campus && `${p.campus} campus`, p.academic_year || p.plan_name, `${ddate(p.start_date)} to ${ddate(p.end_date)}`].filter(Boolean).join(' · ')
})
</script>
