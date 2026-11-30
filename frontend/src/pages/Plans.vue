<template>
  <PageHead title="All plans" />
  <div class="tt-view">
    <div class="tt-ph">
      <div>
        <h1>Timetable plans</h1>
        <p>Each plan is one campus and cycle: its course plan, faculty availability, rooms and timetable versions. Shared lists live in <router-link :to="{ name: 'MasterData' }" class="text-[var(--tt-accent)] underline-offset-2 hover:underline">Master Data</router-link>.</p>
      </div>
      <div class="tt-actions items-center">
        <TextInput v-if="(plans.data || []).length > 3" v-model="q" type="search" placeholder="Search plans" class="w-56" aria-label="Search plans" />
        <button v-if="session.is_manager" type="button" class="tt-btn primary" @click="openNew()">
          <span class="lucide-plus size-[18px]" aria-hidden="true" /> New plan
        </button>
      </div>
    </div>

    <div v-if="plans.error" class="tt-card"><ErrorMessage :message="errorMessage(plans.error)" /></div>
    <div v-else-if="plans.loading && !plans.data" class="tt-cols">
      <div v-for="n in 3" :key="n" class="h-56 animate-pulse rounded-[10px] bg-surface-gray-2" />
    </div>
    <section v-else-if="!plans.data?.length" class="tt-card">
      <EmptyState icon="lucide-calendar-plus" title="No plans yet"
        description="Set up Master Data for the campus first, then create a plan for the cycle and upload its Course_Plan and Categories.">
        <router-link class="tt-btn" :to="{ name: 'MasterData' }"><span class="lucide-database size-[18px]" aria-hidden="true" /> Master Data</router-link>
        <button v-if="session.is_manager" type="button" class="tt-btn primary" @click="openNew()">Create the first plan</button>
      </EmptyState>
    </section>
    <div v-else class="tt-cols">
      <router-link v-for="p in shown" :key="p.name" :to="{ name: 'Overview', params: { plan: p.name } }" class="tt-card tt-plan">
        <div class="flex items-start gap-3">
          <span class="grid size-10 shrink-0 place-items-center rounded-[8px] bg-[var(--tt-accent-soft)] text-[var(--tt-accent)]">
            <span class="lucide-calendar-days size-5" aria-hidden="true" />
          </span>
          <div class="min-w-0 flex-1">
            <h2 class="truncate text-[16px] font-semibold">{{ p.plan_name }}</h2>
            <p class="truncate text-[13.5px] text-[var(--tt-muted)]">{{ [p.campus && `${p.campus} campus`, p.academic_year].filter(Boolean).join(' · ') || '—' }}</p>
          </div>
          <span class="tt-pill" :class="p.running ? 'acc' : STATUS_PILL[p.status]">{{ p.running ? 'Generating' : p.status }}</span>
        </div>
        <div>
          <div class="mb-1.5 flex justify-between text-[12.5px] text-[var(--tt-muted)]"><span>Term progress</span><span class="tabular-nums">{{ p.progress }} of 8 steps</span></div>
          <div class="flex gap-1" role="img" :aria-label="`${p.progress} of 8 steps complete`">
            <span v-for="n in 8" :key="n" class="h-1.5 flex-1 rounded-full" :class="n <= p.progress ? 'bg-[var(--tt-brand)]' : n === p.progress + 1 ? 'bg-[var(--tt-brand-2)]' : 'bg-[var(--tt-line-soft)]'" />
          </div>
        </div>
        <dl class="grid grid-cols-3 gap-2">
          <div v-for="t in [['Sections', p.sections], ['Faculty', p.faculty], ['Versions', p.versions]]" :key="t[0]" class="rounded-[8px] border border-[var(--tt-line-soft)] bg-[var(--tt-surface-2)] px-3 py-2">
            <dt class="text-[12px] text-[var(--tt-muted)]">{{ t[0] }}</dt>
            <dd class="text-[20px] font-semibold tabular-nums">{{ t[1] }}</dd>
          </div>
        </dl>
        <div class="flex items-center text-[12.5px] text-[var(--tt-muted)]">
          <span>{{ p.start_date ? `${fmtDate(p.start_date)} to ${fmtDate(p.end_date)}` : 'Dates not set' }}</span>
          <span class="ml-auto inline-flex items-center gap-1 font-medium text-[var(--tt-accent)]">Open <span class="lucide-arrow-right size-3.5" aria-hidden="true" /></span>
        </div>
      </router-link>
    </div>

    <Dialog v-model:open="showNew" title="New plan" size="lg">
      <form class="space-y-4" @submit.prevent="create">
        <TextInput v-model="form.plan_name" label="Plan name" placeholder="Bangalore January 2027" required />
        <div class="grid grid-cols-2 gap-3">
          <Select v-if="campusOptions.length" v-model="form.campus" class="w-full" label="Campus" :options="campusOptions"
            :description="form.copy_from ? 'Time slots are copied from the plan you start from.' : 'Time slots come from this campus\'s Master Data.'" />
          <p v-else class="self-end text-[13px] text-[var(--tt-muted)]">No campus yet. Add one in <router-link :to="{ name: 'MasterData' }" class="text-[var(--tt-accent)] underline">Master Data</router-link> to link this plan to it.</p>
          <TextInput v-model="form.academic_year" label="Cycle" placeholder="January 2027" />
          <TextInput v-model="form.start_date" type="date" label="Cycle starts" />
          <TextInput v-model="form.end_date" type="date" label="Cycle ends" />
        </div>
        <Select v-if="plans.data?.length" v-model="form.copy_from" class="w-full" label="Start from"
          description="Copying brings over programmes, terms, categories, rooms, faculty, meetings and sections."
          :options="[{ label: 'An empty plan', value: '' }, ...plans.data.map((p) => ({ label: `Copy of ${p.plan_name}`, value: p.name }))]" />
        <ErrorMessage :message="error" />
        <div class="flex justify-end gap-2 pt-2">
          <Button label="Cancel" @click="showNew = false" />
          <Button type="submit" variant="solid" label="Create plan" :loading="creating" />
        </div>
      </form>
    </Dialog>
  </div>
</template>

<script setup>
import { computed, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { Button, Dialog, ErrorMessage, Select, TextInput, call, createResource } from 'frappe-ui'
import EmptyState from '@/components/EmptyState.vue'
import PageHead from '@/components/PageHead.vue'
import { session } from '@/session'
import { errorMessage } from '@/utils/api'

const router = useRouter()
const STATUS_PILL = { Setup: '', Ready: 'acc', Generated: 'warn', Finalised: 'ok' }
const plans = createResource({ url: 'timetable_app.api.session.list_plans', auto: true, onError: () => {} })
const masters = createResource({ url: 'timetable_app.api.master_data.get_summary', method: 'GET', auto: true, onError: () => {} })
const campusOptions = computed(() => (masters.data?.campuses || []).map((c) => ({ label: c, value: c })))
const q = ref('')
const shown = computed(() => (plans.data || []).filter((p) => !q.value || `${p.plan_name} ${p.campus || ''}`.toLowerCase().includes(q.value.toLowerCase())))
const showNew = ref(false)
const creating = ref(false)
const error = ref('')
const form = reactive({ plan_name: '', campus: '', academic_year: '', start_date: '', end_date: '', copy_from: '' })
const fmtDate = (d) => (d ? new Date(`${d}T00:00`).toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' }) : '…')

function openNew() {
  Object.assign(form, { plan_name: '', campus: campusOptions.value[0]?.value || '', academic_year: '', start_date: '', end_date: '', copy_from: '' })
  error.value = ''
  showNew.value = true
}
async function create() {
  if (!form.plan_name.trim()) return (error.value = 'Give the plan a name.')
  creating.value = true
  error.value = ''
  try {
    const name = await call('timetable_app.api.data_io.create_plan', { ...form, copy_from: form.copy_from || null, start_date: form.start_date || null, end_date: form.end_date || null })
    showNew.value = false
    router.push({ name: form.copy_from ? 'Overview' : 'Import', params: { plan: name } })
  } catch (e) {
    error.value = errorMessage(e)
  } finally {
    creating.value = false
  }
}
</script>
