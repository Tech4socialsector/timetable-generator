<template>
  <PageHead title="Check & generate" />
  <div class="tt-page tt-narrow space-y-6">
    <PageIntro title="Check & generate" icon="lucide-play" description="Validate the data, then let the solver build a clash-free timetable in the background." />
    <!-- Running -->
    <section v-if="runningVersion" class="tt-card !gap-4 border-[var(--tt-accent)]">
      <div class="flex items-start gap-3">
        <Spinner class="mt-1 size-5 text-[var(--tt-accent)]" />
        <div class="min-w-0 flex-1">
          <h2 class="text-[17px] font-semibold">Generating {{ runningLabel }}</h2>
          <p class="text-[14px] font-medium text-[var(--tt-accent-strong)]">{{ stepNow.title }}</p>
        </div>
        <Button v-if="session.is_manager" theme="red" variant="subtle" label="Stop" :loading="cancelling" @click="cancel" />
      </div>

      <ol class="grid grid-cols-7 gap-1" aria-label="Steps">
        <li v-for="(st, n) in STEPS" :key="st.key" class="flex flex-col gap-1">
          <span class="h-1.5 rounded-full" :class="n < stepIndex ? 'bg-[var(--tt-brand)]' : n === stepIndex ? 'animate-pulse bg-[var(--tt-brand-2)]' : 'bg-[var(--tt-line-soft)]'" />
          <span class="text-[11.5px] leading-tight" :class="n === stepIndex ? 'font-semibold text-[var(--tt-fg)]' : 'text-[var(--tt-muted)]'">{{ st.label }}</span>
        </li>
      </ol>

      <p class="tt-notice !text-[13.5px]"><span class="ic lucide-info size-4 shrink-0" aria-hidden="true" /><span>{{ stepNow.explain }}</span></p>

      <div class="tt-bar"><i :style="{ width: `${pct}%` }" /></div>
      <div class="grid grid-cols-2 gap-3 text-[13.5px] sm:grid-cols-3 lg:grid-cols-6">
        <div><div class="text-[12px] text-[var(--tt-muted)]">Elapsed</div><div class="tabular-nums">{{ formatDuration(elapsed) }} / {{ formatDuration(progress?.time_limit) }}</div></div>
        <div><div class="text-[12px] text-[var(--tt-muted)]">Timetables found</div><div class="tabular-nums">{{ progress?.solutions ?? 0 }}</div></div>
        <div><div class="text-[12px] text-[var(--tt-muted)]">Best penalty</div><div class="font-semibold tabular-nums">{{ formatNumber(progress?.objective) }}</div></div>
        <div :title="'No timetable can score lower than this'"><div class="text-[12px] text-[var(--tt-muted)]">Best possible</div><div class="tabular-nums">{{ formatNumber(progress?.bound) }}</div></div>
        <div :title="'How much lower the penalty could still go, at most'"><div class="text-[12px] text-[var(--tt-muted)]">Room to improve</div><div class="tabular-nums">{{ gap == null ? '—' : `≤ ${gap}%` }}</div></div>
        <div><div class="text-[12px] text-[var(--tt-muted)]">Last improvement</div><div class="tabular-nums">{{ lastImproved == null ? '—' : `${formatDuration(lastImproved)} ago` }}</div></div>
      </div>

      <div v-if="chart" class="flex flex-col gap-1">
        <div class="text-[12px] text-[var(--tt-muted)]">Penalty of each better timetable found (lower is better)</div>
        <svg :viewBox="`0 0 ${chart.w} ${chart.h}`" class="h-20 w-full" preserveAspectRatio="none" role="img" :aria-label="`Penalty fell from ${formatNumber(chart.first)} to ${formatNumber(chart.last)}`">
          <polyline :points="chart.points" fill="none" stroke="var(--tt-accent)" stroke-width="2" vector-effect="non-scaling-stroke" />
        </svg>
        <div class="flex justify-between text-[11.5px] tabular-nums text-[var(--tt-muted)]"><span>{{ formatNumber(chart.first) }} at {{ formatDuration(chart.t0) }}</span><span>{{ formatNumber(chart.last) }} at {{ formatDuration(chart.t1) }}</span></div>
      </div>

      <p v-if="progress?.data" class="text-[12.5px] text-[var(--tt-muted)]">
        Working on {{ progress.sessions ?? '…' }} sessions · {{ progress.data.sections }} sections · {{ progress.data.cohorts }} cohorts · {{ progress.data.faculty }} faculty · {{ progress.data.rooms }} rooms
        <template v-if="progress.model"> · model of {{ formatNumber(progress.model.variables) }} variables, {{ formatNumber(progress.model.constraints) }} constraints and {{ formatNumber(progress.model.penalties) }} preference penalties</template>
        <template v-if="progress.hint_loaded"> · started from a previous timetable ({{ progress.hint_loaded }} sessions reused)</template>.
      </p>
      <p class="text-[12px] text-[var(--tt-muted)]">You can leave this page; the run continues on the server. Stopping keeps the best timetable found so far.</p>
      <p v-if="progress?.stage === 'queued' && queuedLong" class="tt-issue soft">Still queued. Make sure a background worker is running (<code>bench start</code> or the long-queue worker in production).</p>
    </section>

    <!-- Readiness -->
    <section class="rounded-xl border border-outline-gray-2 bg-surface-base p-5">
      <div class="flex flex-wrap items-center gap-3">
        <div>
          <h2 class="font-medium text-ink-gray-8">1. Readiness check</h2>
          <p class="text-sm text-ink-gray-5">Validates the data and finds problems that would make a timetable impossible.</p>
        </div>
        <Button class="ml-auto" icon-left="lucide-list-checks" :loading="checking" label="Run check" @click="runCheck" />
      </div>
      <div v-if="readiness" class="mt-4 space-y-4">
        <div class="flex flex-wrap items-center gap-3 text-sm">
          <Badge :theme="readiness.ok ? 'blue' : 'red'" size="lg" :label="readiness.ok ? 'Ready to generate' : `${readiness.errors} blocking problems`" />
          <span v-if="readiness.stats?.sessions" class="text-ink-gray-6">{{ readiness.stats.sessions }} sessions · {{ readiness.stats.sections }} sections · {{ readiness.stats.cohorts }} cohorts · {{ readiness.stats.faculty }} faculty · {{ readiness.stats.rooms }} rooms</span>
          <span class="text-ink-gray-5">Checked {{ timeAgo(readiness.checked_on) }}</span>
        </div>
        <IssueList :issues="readiness.issues" />
      </div>
    </section>

    <!-- Generate -->
    <section class="rounded-xl border border-outline-gray-2 bg-surface-base p-5">
      <h2 class="font-medium text-ink-gray-8">2. Generate a timetable</h2>
      <p class="text-sm text-ink-gray-5">Runs the CP-SAT solver in the background with the current <router-link class="underline" :to="{ name: 'Rules', params: { plan: plan.name } }">rules & preferences</router-link>.</p>
      <div class="mt-4 grid gap-4 sm:grid-cols-3">
        <TextInput v-model="form.label" label="Version name" placeholder="e.g. Draft 1" />
        <TextInput v-model.number="form.time_limit" type="number" label="Time limit (minutes)" />
        <Select v-model="form.hint_from" class="w-full" label="Start from" description="Re-using a previous timetable makes the solver much faster."
          :options="[{ label: 'Scratch', value: '' }, ...completed.map((v) => ({ label: v.version_label, value: v.name }))]" />
      </div>
      <div class="mt-4 grid gap-4 sm:grid-cols-3">
        <Select v-model="form.programme" class="w-full" label="Programme" description="Schedule only the courses of one programme."
          :options="[{ label: 'All programmes', value: '' }, ...programmeOptions]" />
        <Select v-if="form.programme" v-model="form.keep_from" class="w-full sm:col-span-2" label="Other programmes"
          description="Keep them where they are in a version to get a full, clash-free timetable; or leave them out for a draft of this programme only."
          :options="[{ label: 'Leave out (this programme only)', value: '' }, ...completed.map((v) => ({ label: `Keep from ${v.version_label}`, value: v.name }))]" />
      </div>
      <TextInput v-model="form.notes" class="mt-4" label="Notes (optional)" placeholder="What changed in this run?" />
      <div class="mt-4 flex items-center gap-3">
        <Button variant="solid" icon-left="lucide-play" label="Generate" :loading="starting"
          :disabled="!session.is_manager || !!runningVersion || (readiness && !readiness.ok) || finalised" @click="generate" />
        <span v-if="finalised" class="text-sm text-ink-gray-6">The semester plan is finalised; reopen it from Versions to generate again.</span>
        <span v-else-if="!readiness" class="text-sm text-ink-gray-6">Run the readiness check first.</span>
        <span v-else-if="!readiness.ok" class="text-sm text-ink-red-7">Fix the blocking problems first.</span>
      </div>
    </section>
  </div>
</template>

<script setup>
import { computed, onBeforeUnmount, reactive, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { Badge, Button, Select, Spinner, TextInput, call, createResource, toast } from 'frappe-ui'
import IssueList from '@/components/IssueList.vue'
import PageHead from '@/components/PageHead.vue'
import PageIntro from '@/components/PageIntro.vue'
import { usePlan } from '@/composables/usePlan'
import { useProgress } from '@/composables/useProgress'
import { session } from '@/session'
import { api } from '@/utils/api'
import { timeAgo } from '@/utils/time'
import { formatDuration, formatNumber } from '@/utils/timetable'

const plan = usePlan()
const router = useRouter()
const checking = ref(false)
const starting = ref(false)
const cancelling = ref(false)
const readiness = ref(null)
const versions = createResource({ url: 'timetable_app.api.review.list_versions', params: { plan: plan.name }, auto: true, onError: () => {} })
const completed = computed(() => (versions.data || []).filter((v) => v.run_status === 'Completed'))
const finalised = computed(() => plan.overview.data?.plan?.status === 'Finalised')
const form = reactive({ label: '', time_limit: null, hint_from: '', notes: '', programme: '', keep_from: '' })
const programmes = createResource({ url: 'timetable_app.api.scheduler.list_programmes', method: 'GET', params: { plan: plan.name }, auto: true, onError: () => {} })
const programmeOptions = computed(() =>
  (programmes.data || []).filter((p) => p.sections).map((p) => ({ label: `${p.program_id} · ${p.program_name} (${p.sections} sections)`, value: p.program_id })),
)
watch(() => form.programme, (p) => { if (!p) form.keep_from = '' })
watch(() => plan.overview.data?.plan?.time_limit, (t) => form.time_limit ??= t, { immediate: true })

// last saved readiness result
call('frappe.client.get_value', { doctype: 'TT Plan', filters: plan.name, fieldname: 'readiness' })
  .then((r) => { if (r?.readiness && !readiness.value) readiness.value = JSON.parse(r.readiness) })
  .catch(() => {})

const runningVersion = ref(null)
const runningLabel = computed(() => (versions.data || []).find((v) => v.name === runningVersion.value)?.version_label || '')
watch(() => plan.overview.data?.running, (v) => { if (v) runningVersion.value = v }, { immediate: true })
const live = useProgress(runningVersion, onDone)
const progress = computed(() => live.value?.progress)
const elapsed = computed(() => {
  const p = progress.value
  if (!p) return 0
  if (p.stage === 'solving' && p.started) return Math.max(0, now.value / 1000 - p.started)
  return p.elapsed || 0
})
const pct = computed(() => {
  const p = progress.value
  if (!p || !p.time_limit) return ['saving', 'checking'].includes(p?.stage) ? 100 : 2
  return ['saving', 'checking'].includes(p.stage) ? 100 : Math.min(99, Math.round((100 * elapsed.value) / p.time_limit))
})
// what the run is doing, step by step (stages from scheduler.run_version)
const STEPS = [
  { key: 'queued', label: 'Queued', title: 'Waiting to start', explain: 'The run is in the queue until a background worker picks it up.' },
  { key: 'reading', label: 'Read data', title: 'Reading the semester plan’s data', explain: 'Loading the courses, cohorts, faculty availability, rooms, categories and rules, and checking them again.' },
  { key: 'building', label: 'Build model', title: 'Building the scheduling model', explain: 'Turning every session, room, cohort and rule into variables and constraints the solver can work with. Large semester plans take a minute.' },
  { key: 'first', label: 'First timetable', title: 'Looking for a first timetable', explain: 'Searching for any timetable that meets every hard rule: no cohort, faculty or room clashes, rooms that fit, faculty only when available. On a large term this can take several minutes.' },
  { key: 'improving', label: 'Improve', title: 'Improving the timetable', explain: '' },
  { key: 'saving', label: 'Save', title: 'Saving the best timetable', explain: 'Writing the best timetable found as a new version.' },
  { key: 'checking', label: 'Check clashes', title: 'Checking the timetable', explain: 'Re-checking the saved timetable for clashes so its issues show on Review and Timetable checks.' },
]
const stepKey = computed(() => {
  const p = progress.value
  if (!p || p.stage === 'queued') return 'queued'
  if (p.stage === 'building') return p.message?.startsWith('Reading') ? 'reading' : 'building'
  if (p.stage === 'solving') return p.solutions ? 'improving' : 'first'
  return STEPS.some((x) => x.key === p.stage) ? p.stage : 'saving'
})
const stepIndex = computed(() => STEPS.findIndex((x) => x.key === stepKey.value))
const stepNow = computed(() => {
  const st = STEPS[stepIndex.value]
  if (st.key !== 'improving') return st
  const p = progress.value
  return { ...st, explain: `${p.solutions} timetables found so far, each with a lower penalty than the last. Every one meets the hard rules; the solver is now reducing missed preferences (meeting slots, faculty rest and free days, gaps, balance, buildings, layouts). It keeps going until the time limit${gap.value != null ? ` or until it proves no better timetable exists (at most ${gap.value}% lower is still possible)` : ''}.` }
})
const gap = computed(() => {
  const p = progress.value
  if (p?.objective == null || p?.bound == null || p.objective <= 0) return null
  return Math.max(0, Math.round((1000 * (p.objective - p.bound)) / p.objective) / 10)
})
const lastImproved = computed(() => {
  const p = progress.value
  return p?.last_at != null && p.stage === 'solving' ? Math.max(0, elapsed.value - p.last_at) : null
})
const chart = computed(() => {
  const h = progress.value?.history
  if (!h || h.length < 2) return null
  const w = 600, ht = 80
  const t0 = h[0][0], t1 = h[h.length - 1][0] || 1
  const vals = h.map((x) => x[1])
  const lo = Math.min(...vals), hi = Math.max(...vals)
  // higher penalty at the top, so each improvement steps the line down
  const pts = h.map(([t, v]) => `${((t - t0) / Math.max(1e-6, t1 - t0)) * w},${hi === lo ? ht / 2 : 4 + ((hi - v) / (hi - lo)) * (ht - 8)}`)
  return { w, h: ht, points: pts.join(' '), first: vals[0], last: vals[vals.length - 1], t0, t1 }
})
const queuedSince = ref(Date.now())
const now = ref(Date.now())
const tick = setInterval(() => (now.value = Date.now()), 1000)
onBeforeUnmount(() => clearInterval(tick))
const queuedLong = computed(() => now.value - queuedSince.value > 30000)

function onDone(v) {
  runningVersion.value = null
  plan.reload()
  versions.reload()
  call('timetable_app.api.scheduler.get_progress', { version: v }).then((r) => {
    if (r.run_status === 'Completed') {
      toast.success('Timetable generated', { action: { label: 'Open', onClick: () => router.push({ name: 'Review', params: { plan: plan.name, version: v } }) } })
      router.push({ name: 'Review', params: { plan: plan.name, version: v } })
    } else toast.error(`Generation ${r.run_status.toLowerCase()}`, { description: (r.error || '').split('\n')[0], duration: 10000 })
  })
}

async function runCheck() {
  checking.value = true
  try {
    readiness.value = await api('timetable_app.api.scheduler.check_readiness', { plan: plan.name })
    plan.reload()
  } finally {
    checking.value = false
  }
}
async function generate() {
  starting.value = true
  try {
    const v = await api('timetable_app.api.scheduler.generate', { plan: plan.name, label: form.label || null, time_limit: form.time_limit || null, hint_from: form.hint_from || null, notes: form.notes || null, programme: form.programme || null, keep_from: (form.programme && form.keep_from) || null })
    queuedSince.value = Date.now()
    runningVersion.value = v
    versions.reload()
    plan.reload()
    toast.success('Generation started')
  } finally {
    starting.value = false
  }
}
async function cancel() {
  cancelling.value = true
  try {
    await api('timetable_app.api.scheduler.cancel', { version: runningVersion.value })
    toast.info('Stopping… the best timetable found so far will be kept.')
  } finally {
    cancelling.value = false
  }
}
</script>
