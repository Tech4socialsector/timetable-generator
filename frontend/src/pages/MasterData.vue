<template>
  <PageHead title="Master Data" />
  <div class="tt-view">
    <div class="tt-ph">
      <div>
        <h1>Master Data</h1>
        <p>Lists shared by every timetable cycle on a campus: schools, programmes, cohorts, classrooms, faculty and slots. Set them up once; each cycle’s upload is checked against them.</p>
      </div>
      <div v-if="campus" class="tt-actions items-center">
        <Select v-model="campusModel" class="min-w-[180px]" :options="campuses" aria-label="Campus" />
        <button v-if="canCopy" type="button" class="tt-btn" @click="uploadOpen = true">
          <span class="lucide-file-spreadsheet size-[18px]" aria-hidden="true" /> Upload Excel
        </button>
        <button v-if="canCopy" type="button" class="tt-btn" @click="copyOpen = true">
          <span class="lucide-copy size-[18px]" aria-hidden="true" /> Copy from a plan
        </button>
      </div>
    </div>

    <div v-if="summary.error" class="tt-card"><ErrorMessage :message="errorMessage(summary.error)" /></div>
    <div v-else-if="!summary.data" class="grid gap-5 lg:grid-cols-[280px_minmax(0,1fr)]">
      <div class="h-80 animate-pulse rounded-[10px] bg-surface-gray-2" /><div class="h-80 animate-pulse rounded-[10px] bg-surface-gray-2" />
    </div>

    <section v-else-if="!campus" class="tt-card">
      <EmptyState icon="lucide-map-pin" title="No campus yet" description="Master data is kept per campus. Add the first campus to start.">
        <form v-if="summary.data.can_add_campus" class="flex gap-2" @submit.prevent="addCampus">
          <TextInput v-model="newCampus" placeholder="Campus name, e.g. Bangalore" aria-label="Campus name" />
          <button type="submit" class="tt-btn primary" :disabled="!newCampus.trim()">Add campus</button>
        </form>
      </EmptyState>
    </section>

    <div v-else class="grid items-start gap-5 lg:grid-cols-[280px_minmax(0,1fr)]">
      <nav class="tt-card !gap-1 !p-2" aria-label="Master lists">
        <div v-for="g in MASTER_GROUPS" :key="g.group">
          <button type="button" class="flex w-full items-center gap-2 rounded-[7px] px-2.5 py-2 text-left text-[12px] font-semibold uppercase tracking-[.07em] text-[var(--tt-muted)] hover:bg-[var(--tt-surface-2)]"
            :aria-expanded="!closed.has(g.group)" @click="toggle(g.group)">
            <span :class="closed.has(g.group) ? 'lucide-chevron-right' : 'lucide-chevron-down'" class="size-4" aria-hidden="true" />
            <span class="flex-1">{{ g.group }}</span>
          </button>
          <div v-show="!closed.has(g.group)" class="mb-1 ml-3 border-l border-[var(--tt-line-soft)] pl-2">
            <router-link v-for="k in g.lists" :key="k" :to="{ name: 'MasterData', params: { list: k }, query: { campus } }"
              :aria-current="k === active ? 'page' : undefined"
              class="flex min-h-10 items-center gap-2.5 rounded-[7px] border border-transparent px-2.5 py-2 text-[14px] text-[var(--tt-fg)] hover:bg-[var(--tt-surface-2)] aria-[current=page]:border-[var(--tt-accent)] aria-[current=page]:bg-[var(--tt-accent-soft)] aria-[current=page]:font-medium">
              <span :class="defs[k].icon" class="size-[18px] text-[var(--tt-muted)]" aria-hidden="true" />
              <span class="flex-1 truncate">{{ defs[k].label }}</span>
              <span class="tt-pill tabular-nums">{{ summary.data.counts[k] ?? '–' }}</span>
            </router-link>
          </div>
        </div>
      </nav>
      <MasterList :key="`${campus}:${active}:${reloads}`" :campus="campus" :list-key="active" :def="defs[active]"
        :can-edit="!!summary.data.can_edit[active]" @changed="refresh" />
    </div>

    <MasterUpload v-if="campus" v-model:open="uploadOpen" :campus="campus" @imported="afterImport" />
    <Dialog v-model:open="copyOpen" title="Copy master data from a plan" size="md">
      <div class="space-y-4">
        <p class="text-p-sm text-ink-gray-6">Adds the plan’s schools, programmes, cohorts, rooms, faculty and slots to <b>{{ campus }}</b>. Records that already exist are left unchanged.</p>
        <Select v-model="copyPlan" class="w-full" label="Plan" :options="(plans.data || []).map((p) => ({ label: p.plan_name, value: p.name }))" placeholder="Choose a plan" />
        <ErrorMessage :message="copyError" />
        <div class="flex justify-end gap-2">
          <Button label="Cancel" @click="copyOpen = false" />
          <Button variant="solid" label="Copy" :loading="copying" :disabled="!copyPlan" @click="copy" />
        </div>
      </div>
    </Dialog>
  </div>
</template>

<script setup>
import { computed, reactive, ref, shallowRef, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Button, call, createListResource, createResource, Dialog, ErrorMessage, Select, TextInput, toast } from 'frappe-ui'
import EmptyState from '@/components/EmptyState.vue'
import MasterList from '@/components/master/MasterList.vue'
import MasterUpload from '@/components/master/MasterUpload.vue'
import PageHead from '@/components/PageHead.vue'
import { MASTER_GROUPS, masterLists } from '@/config/masterData'
import { errorMessage } from '@/utils/api'

const props = defineProps({ list: { type: String, default: '' } })
const route = useRoute()
const router = useRouter()

const summary = createResource({
  url: 'timetable_app.api.master_data.get_summary',
  method: 'GET',
  makeParams: () => (campus.value ? { campus: campus.value } : {}), // GET would send a missing value as 'undefined'
  onError: () => {},
})
const campuses = computed(() => summary.data?.campuses || [])
const campus = computed(() => {
  const q = route.query.campus
  return campuses.value.includes(q) ? q : campuses.value[0] || ''
})
const campusModel = computed({
  get: () => campus.value,
  set: (c) => router.replace({ name: 'MasterData', params: { list: active.value }, query: { campus: c } }),
})
const active = computed(() => (defs.value[props.list] ? props.list : 'schools'))

// display names for linked records, and options for the edit forms
const linked = (doctype, fields) =>
  createListResource({ doctype, fields: ['name', ...fields], filters: { campus: campus.value }, pageLength: 5000, onError: () => {} })
const schools = shallowRef(null)
const programmes = shallowRef(null)
function loadLookups() {
  if (!campus.value) return
  schools.value = linked('TT School', ['school_code', 'school_name'])
  programmes.value = linked('TT Programme Master', ['program_id', 'program_name'])
  schools.value.reload()
  programmes.value.reload()
}
const defs = computed(() => {
  const s = schools.value?.data || []
  const p = programmes.value?.data || []
  const byName = (rows, label) => Object.fromEntries(rows.map((r) => [r.name, label(r)]))
  const sName = byName(s, (r) => r.school_code)
  const pName = byName(p, (r) => r.program_id)
  return masterLists(
    { school: (n) => sName[n] || '', programme: (n) => pName[n] || '' },
    {
      schools: s.map((r) => ({ label: `${r.school_code} · ${r.school_name}`, value: r.name })),
      programmes: p.map((r) => ({ label: `${r.program_id} · ${r.program_name}`, value: r.name })),
      layouts: [],
    },
  )
})

function refresh() {
  summary.reload().catch(() => {})
  loadLookups()
}
summary.reload().catch(() => {})
watch(campus, (c, old) => {
  if (c && c !== old) refresh()
})

const closed = reactive(new Set())
const toggle = (g) => (closed.has(g) ? closed.delete(g) : closed.add(g))

const newCampus = ref('')
async function addCampus() {
  try {
    const doc = await call('frappe.client.insert', { doc: { doctype: 'TT Campus', campus_name: newCampus.value.trim() } })
    newCampus.value = ''
    await router.replace({ name: 'MasterData', query: { campus: doc.name } })
    summary.reload().catch(() => {})
  } catch (e) {
    toast.error(errorMessage(e))
  }
}

const uploadOpen = ref(false)
const reloads = ref(0) // re-mounts the visible list after an import or copy
function afterImport() {
  reloads.value++
  refresh()
}

const canCopy = computed(() => Object.values(summary.data?.can_edit || {}).every(Boolean))
const plans = createResource({ url: 'timetable_app.api.session.list_plans', auto: true, onError: () => {} })
const copyOpen = ref(false)
const copyPlan = ref('')
const copying = ref(false)
const copyError = ref('')
async function copy() {
  copying.value = true
  copyError.value = ''
  try {
    const r = await call('timetable_app.api.master_data.copy_from_plan', { plan: copyPlan.value, campus: campus.value })
    const added = Object.values(r.created).reduce((a, b) => a + b, 0)
    const kept = Object.values(r.existing).reduce((a, b) => a + b, 0)
    toast.success(`Added ${added} records${kept ? `; ${kept} already existed` : ''}`)
    copyOpen.value = false
    afterImport()
  } catch (e) {
    copyError.value = errorMessage(e)
  } finally {
    copying.value = false
  }
}
</script>
