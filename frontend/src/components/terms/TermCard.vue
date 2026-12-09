<template>
  <router-link :to="{ name: 'Overview', params: { plan: term.name } }" class="tt-card tt-plan">
    <div class="flex items-start gap-3">
      <span class="grid size-10 shrink-0 place-items-center rounded-[8px] bg-[var(--tt-accent-soft)] text-[var(--tt-accent)]">
        <span class="lucide-calendar-days size-5" aria-hidden="true" />
      </span>
      <div class="min-w-0 flex-1">
        <h3 class="truncate text-[16px] font-semibold" :title="term.plan_name">{{ term.plan_name }}</h3>
        <p class="truncate text-[13.5px] text-[var(--tt-muted)]">{{ term.academic_year || 'Cycle not set' }}</p>
      </div>
      <span class="tt-pill" :class="term.running ? 'acc' : STATUS_PILL[term.status]">{{ term.running ? 'Generating' : term.status }}</span>
    </div>
    <div>
      <div class="mb-1.5 flex justify-between text-[12.5px] text-[var(--tt-muted)]"><span>Progress</span><span class="tabular-nums">{{ term.progress }} of 8 steps</span></div>
      <div class="flex gap-1" role="img" :aria-label="`${term.progress} of 8 steps complete`">
        <span v-for="n in 8" :key="n" class="h-1.5 flex-1 rounded-full" :class="n <= term.progress ? 'bg-[var(--tt-brand)]' : n === term.progress + 1 ? 'bg-[var(--tt-brand-2)]' : 'bg-[var(--tt-line-soft)]'" />
      </div>
    </div>
    <dl class="grid grid-cols-3 gap-2">
      <div v-for="t in [['Sections', term.sections], ['Faculty', term.faculty], ['Versions', term.versions]]" :key="t[0]" class="rounded-[8px] border border-[var(--tt-line-soft)] bg-[var(--tt-surface-2)] px-3 py-2">
        <dt class="text-[12px] text-[var(--tt-muted)]">{{ t[0] }}</dt>
        <dd class="text-[20px] font-semibold tabular-nums">{{ t[1] }}</dd>
      </div>
    </dl>
    <!-- next cycle: last cycle's inputs (same Excel format as the upload) and its published timetable (APU workflow) -->
    <div class="flex flex-wrap gap-2 text-[12.5px]">
      <button type="button" class="tt-btn sm" @click.stop.prevent="download('timetable_app.api.data_io.export_inputs', { plan: term.name })">
        <span class="lucide-file-spreadsheet size-3.5" aria-hidden="true" /> Inputs (Excel)
      </button>
      <button v-if="term.active_version" type="button" class="tt-btn sm" @click.stop.prevent="download('timetable_app.api.reports.download', { version: term.active_version, report: 'full' })">
        <span class="lucide-calendar-range size-3.5" aria-hidden="true" /> Timetable (Excel)
      </button>
    </div>
    <div class="mt-auto flex items-center text-[12.5px] text-[var(--tt-muted)]">
      <span>{{ term.start_date ? `${fmtDate(term.start_date)} to ${fmtDate(term.end_date)}` : 'Dates not set' }}</span>
      <span class="ml-auto inline-flex items-center gap-1 font-medium text-[var(--tt-accent)]">Open <span class="lucide-arrow-right size-3.5" aria-hidden="true" /></span>
    </div>
  </router-link>
</template>

<script setup>
import { download } from '@/utils/api'

defineProps({ term: { type: Object, required: true } })
const STATUS_PILL = { Setup: '', Ready: 'acc', Generated: 'warn', Finalised: 'ok' }
const fmtDate = (d) => (d ? new Date(`${d}T00:00`).toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' }) : '…')
</script>
