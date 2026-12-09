<template>
  <PageHead title="Campuses" />
  <div class="tt-view">
    <div class="tt-ph">
      <div>
        <h1>Campuses</h1>
        <p>Choose a campus to see its semester plans and Master Data. Each campus has its own schools, programmes, rooms, faculty and slots, and a semester plan for every timetable cycle.</p>
      </div>
      <div class="tt-actions items-center">
        <TextInput v-if="campuses.length > 6" v-model="q" type="search" placeholder="Search campuses" class="w-56" aria-label="Search campuses" />
        <button v-if="masters.data?.can_add_campus" type="button" class="tt-btn primary" @click="newCampus">
          <span class="lucide-map-pin-plus size-[18px]" aria-hidden="true" /> New campus
        </button>
      </div>
    </div>

    <div v-if="plans.error || masters.error" class="tt-card"><ErrorMessage :message="errorMessage(plans.error || masters.error)" /></div>
    <div v-else-if="!plans.data || !masters.data" class="tt-card-grid">
      <div v-for="n in 3" :key="n" class="h-40 animate-pulse rounded-[10px] bg-surface-gray-2" />
    </div>
    <section v-else-if="!campuses.length" class="tt-card">
      <EmptyState icon="lucide-map-pin" title="Start with a campus"
        description="Create the campus first, fill its Master Data (schools, programmes, rooms, faculty, slots), then create a semester plan for the cycle.">
        <button v-if="masters.data.can_add_campus" type="button" class="tt-btn primary" @click="newCampus"><span class="lucide-map-pin-plus size-[18px]" aria-hidden="true" /> New campus</button>
      </EmptyState>
    </section>
    <template v-else>
      <div class="tt-card-grid">
        <router-link v-for="c in shown" :key="c.name" :to="{ name: 'Campus', params: { campus: c.name } }" class="tt-card tt-plan">
          <div class="flex items-start gap-3">
            <span class="grid size-11 shrink-0 place-items-center rounded-[10px] bg-[var(--tt-accent-soft)] text-[var(--tt-accent)]">
              <span class="lucide-map-pin size-5" aria-hidden="true" />
            </span>
            <div class="min-w-0 flex-1">
              <h2 class="tt-heading truncate text-[18px] font-semibold">{{ c.name }}</h2>
              <p class="text-[13.5px] text-[var(--tt-muted)]">{{ c.terms.length }} {{ c.terms.length === 1 ? 'term' : 'terms' }}</p>
            </div>
            <span class="lucide-arrow-right size-[18px] text-[var(--tt-accent)]" aria-hidden="true" />
          </div>
          <div v-if="c.latest" class="mt-auto rounded-[8px] border border-[var(--tt-line-soft)] bg-[var(--tt-surface-2)] px-3 py-2">
            <div class="text-[12px] text-[var(--tt-muted)]">Latest semester plan</div>
            <div class="flex items-center gap-2"><b class="min-w-0 flex-1 truncate text-[14px]">{{ c.latest.plan_name }}</b><span class="tt-pill" :class="STATUS_PILL[c.latest.status]">{{ c.latest.status }}</span></div>
          </div>
          <p v-else class="mt-auto text-[13px] text-[var(--tt-muted)]">No semester plans yet. Open the campus to set up its Master Data and create the first semester plan.</p>
        </router-link>
      </div>

      <section v-if="orphans.length" class="flex flex-col gap-3">
        <div class="flex items-center gap-2 border-b border-[var(--tt-line)] pb-2">
          <h2 class="tt-heading text-[17px] font-semibold">Semester plans without a campus</h2>
          <span class="text-[13px] text-[var(--tt-muted)]">Set the campus in each semester plan's Semester plan setup.</span>
        </div>
        <div class="tt-card-grid"><TermCard v-for="t in orphans" :key="t.name" :term="t" /></div>
      </section>
    </template>
  </div>
</template>

<script setup>
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ErrorMessage, TextInput, call, createResource, dialog, toast } from 'frappe-ui'
import EmptyState from '@/components/EmptyState.vue'
import PageHead from '@/components/PageHead.vue'
import TermCard from '@/components/terms/TermCard.vue'
import { errorMessage } from '@/utils/api'

const STATUS_PILL = { Setup: '', Ready: 'acc', Generated: 'warn', Finalised: 'ok' }
const router = useRouter()
const plans = createResource({ url: 'timetable_app.api.session.list_plans', auto: true, onError: () => {} })
const masters = createResource({ url: 'timetable_app.api.master_data.get_summary', method: 'GET', auto: true, onError: () => {} })
const q = ref('')
const campuses = computed(() => {
  const names = [...new Set([...(masters.data?.campuses || []), ...(plans.data || []).map((p) => p.campus).filter(Boolean)])].sort()
  return names.map((name) => {
    const terms = (plans.data || []).filter((p) => p.campus === name)
    return { name, terms, latest: [...terms].sort((a, b) => String(b.start_date || '').localeCompare(String(a.start_date || '')))[0] || null }
  })
})
const shown = computed(() => campuses.value.filter((c) => !q.value || c.name.toLowerCase().includes(q.value.toLowerCase())))
const orphans = computed(() => (plans.data || []).filter((p) => !p.campus))

function newCampus() {
  dialog.prompt({
    title: 'New campus',
    message: 'A campus has its own Master Data (schools, programmes, cohorts, rooms, faculty, slots) and its own semester plans.',
    fields: [{ name: 'name', label: 'Campus name', placeholder: 'e.g. Bhopal', required: true }],
    confirmLabel: 'Create campus',
    onConfirm: async ({ values }) => {
      const doc = await call('frappe.client.insert', { doc: { doctype: 'TT Campus', campus_name: values.name.trim() } })
      toast.success(`${doc.name} created`)
      router.push({ name: 'Campus', params: { campus: doc.name } })
    },
  })
}
</script>
