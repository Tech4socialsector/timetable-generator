<template>
  <PageHead title="Rules & preferences">
    <Button v-if="canEdit" variant="solid" label="Save" :loading="saving" :disabled="!form" @click="save" />
  </PageHead>
  <div v-if="!form" class="flex justify-center py-20"><Spinner class="size-6" /></div>
  <div v-else class="tt-page tt-narrow space-y-8">
    <PageIntro title="Rules & preferences" icon="lucide-sliders-horizontal" description="Hard rules are always enforced. Preferences are weighed against each other; raise a weight to make it matter more." />
    <section class="space-y-3">
      <h2 class="font-medium text-ink-gray-8">Hard constraints <span class="font-normal text-ink-gray-5">(always enforced)</span></h2>
      <ul class="grid gap-x-6 gap-y-1.5 text-sm text-ink-gray-7 sm:grid-cols-2">
        <li v-for="h in HARD" :key="h" class="flex gap-2"><span class="lucide-lock mt-0.5 size-3.5 shrink-0 text-ink-gray-5" />{{ h }}</li>
      </ul>
      <Switch v-model="form.cross_term_overlap" :disabled="!canEditAll" label="Prevent double booking across overlapping terms"
        description="Recommended. Without it, rooms and faculty can be double booked between different terms whose dates overlap (the original engine's behaviour)." />
    </section>

    <section class="space-y-4">
      <div class="flex flex-wrap items-center gap-3">
        <div>
          <h2 class="font-medium text-ink-gray-8">Preferences <span class="font-normal text-ink-gray-5">(soft constraints)</span></h2>
          <p class="text-sm text-ink-gray-5">Switch off the preferences this cycle should ignore. For the rest, the weight sets how hard the solver tries: 1,00,000 is standard.</p>
        </div>
        <TabButtons class="ml-auto" :model-value="preset" :options="Object.entries(PRESETS).map(([value, p]) => ({ label: p.label, value }))" @update:model-value="applyPreset" />
      </div>
      <div class="tt-notice !block !text-[13.5px]">
        <div class="mb-1.5 flex items-center gap-2 font-semibold"><span class="ic lucide-calculator size-4" aria-hidden="true" /> How weights work</div>
        <p class="mb-1.5"><code class="rounded bg-[var(--tt-surface)] px-1.5 py-0.5 text-[13px]">penalty used = original penalty × weight ÷ 1,00,000</code></p>
        <ul class="list-disc space-y-0.5 pl-5">
          <li>The <b>original penalty</b> is what APU's original solver charges for each miss (shown under each preference).</li>
          <li><b>1,00,000</b> keeps it as it was; <b>2,00,000</b> makes a miss twice as costly; <b>50,000</b> half; <b>0</b> or switching it off ignores it.</li>
          <li>The solver looks for the timetable with the lowest <b>total penalty</b> over all misses; that total is the version's “Penalty” (lower is better).</li>
          <li>Only the sizes relative to each other matter. Hard constraints above are never traded against preferences.</li>
          <li v-if="example">Example: faculty rest at {{ fmt(example.weight) }} → {{ fmt(example.base) }} × {{ fmt(example.weight) }} ÷ 1,00,000 = <b>{{ fmt(example.used) }}</b> per back-to-back class.</li>
        </ul>
      </div>
      <div class="divide-y divide-outline-gray-1 rounded-xl border border-outline-gray-2 bg-surface-base">
        <div v-for="r in RULES" :key="r.field" class="grid items-center gap-3 p-4 sm:grid-cols-[2.75rem_1fr_14rem_8rem]" :class="{ 'bg-[var(--tt-surface-2)]': off.has(r.key) }">
          <Switch :model-value="!off.has(r.key)" :disabled="!canEdit" :aria-label="`Apply ${r.label}`" @update:model-value="(on) => toggle(r.key, on)" />
          <div :class="{ 'opacity-60': off.has(r.key) }">
            <div class="text-sm font-medium text-ink-gray-8">{{ r.label }}</div>
            <div class="text-xs text-ink-gray-5">{{ r.help }}</div>
            <div v-for="(part, i) in penalties[r.key] || []" :key="i" class="mt-1 text-[12px] tabular-nums text-[var(--tt-muted)]">
              <template v-if="off.has(r.key) || !form[r.field]">Ignored ({{ part.what }})</template>
              <template v-else>{{ fmt(part.base) }} × {{ fmt(form[r.field]) }} ÷ 1,00,000 = <b class="text-[var(--tt-fg)]">{{ fmt(used(part.base, form[r.field])) }}</b> per {{ part.what }}</template>
            </div>
          </div>
          <Slider :model-value="[form[r.field]]" :min="0" :max="3 * SCALE" :step="SCALE / 100" :disabled="!canEdit || off.has(r.key)" @update:model-value="(v) => (form[r.field] = v[0])" />
          <div class="text-right text-sm tabular-nums">
            <span v-if="off.has(r.key)" class="tt-pill">Off</span>
            <TextInput v-else :model-value="form[r.field]" type="number" min="0" :max="10 * SCALE" step="1000" :disabled="!canEdit" class="text-right"
              :aria-label="`${r.label} weight`" @update:model-value="(v) => (form[r.field] = Math.max(0, Math.min(10 * SCALE, Math.round(Number(v) || 0))))" />
          </div>
        </div>
      </div>
    </section>

    <section class="space-y-3">
      <h2 class="font-medium text-ink-gray-8">Solver</h2>
      <div class="grid gap-4 sm:grid-cols-2">
        <TextInput v-model.number="form.time_limit" type="number" label="Time limit (minutes)" :disabled="!canEditAll"
          description="Large semester plans need 30–90 minutes to find a good timetable. The best timetable found so far is kept." />
        <TextInput v-model.number="form.num_workers" type="number" label="Solver threads" :disabled="!canEditAll" description="CPU cores used while generating (1–64)." />
      </div>
    </section>
  </div>
</template>

<script setup>
import { computed, ref } from 'vue'
import { Button, Slider, Spinner, Switch, TabButtons, TextInput, call, createResource, toast } from 'frappe-ui'
import PageHead from '@/components/PageHead.vue'
import PageIntro from '@/components/PageIntro.vue'
import { useEditing } from '@/composables/useEditing'
import { usePlan } from '@/composables/usePlan'
import { api } from '@/utils/api'
import { session } from '@/session'

const plan = usePlan()
// weights and switches: programme office or a school PO editor; the other settings: programme office only
const { open: planOpen } = useEditing()
const canEdit = computed(() => planOpen.value && !!session.can_edit_preferences)
const canEditAll = computed(() => planOpen.value && session.is_manager)
const HARD = [
  'No room double booking', 'No student (cohort) clash', 'Room capacity fits the section', 'Faculty only when available',
  'Multiple sessions of a section on different days', 'Right room type (classroom / lab)', 'Rooms only when available',
  'Only regular slots unless a section or category allows others',
]
const RULES = [
  { key: 'meeting', field: 'w_meeting', label: 'Keep meeting slots free', help: 'Avoid classes in programme meeting slots (highest priority).' },
  { key: 'faculty_rest', field: 'w_faculty_rest', label: 'Faculty rest', help: 'No back-to-back classes for a faculty member.' },
  { key: 'faculty_free_day', field: 'w_faculty_free_day', label: 'Faculty free day', help: 'At least one day per week without classes or meetings.' },
  { key: 'session_gap', field: 'w_session_gap', label: 'Gap between sessions', help: 'Sessions of a section more than a day apart (Mon–Wed, Tue–Thu).' },
  { key: 'balance', field: 'w_balance', label: 'Balanced week', help: 'Avoid days without classes for a cohort.' },
  { key: 'building', field: 'w_building', label: 'Preferred building', help: 'Use the section’s preferred building.' },
  { key: 'layout', field: 'w_layout', label: 'Preferred room layout', help: 'Use a room with the requested layout.' },
]
// weight that keeps the original solver's penalty (engine/runner.py WEIGHT_SCALE)
const SCALE = 100000
const PRESETS = {
  balanced: { label: 'Standard', w: { w_meeting: 100000, w_faculty_rest: 100000, w_faculty_free_day: 100000, w_session_gap: 100000, w_balance: 100000, w_building: 100000, w_layout: 100000 } },
  faculty: { label: 'Faculty-friendly', w: { w_meeting: 100000, w_faculty_rest: 200000, w_faculty_free_day: 200000, w_session_gap: 100000, w_balance: 60000, w_building: 100000, w_layout: 100000 } },
  student: { label: 'Student-friendly', w: { w_meeting: 100000, w_faculty_rest: 60000, w_faculty_free_day: 60000, w_session_gap: 150000, w_balance: 200000, w_building: 80000, w_layout: 80000 } },
}
const form = ref(null)
const saving = ref(false)
// the original solver's penalty per miss for each preference (engine/runner.py), scaled by the weight
const penaltyInfo = createResource({ url: 'timetable_app.api.scheduler.get_penalty_info', method: 'GET', auto: true, onError: () => {} })
const penalties = computed(() => penaltyInfo.data || {})
const used = (base, weight) => Math.max(0, Math.round((base * Number(weight || 0)) / SCALE))
const fmt = (n) => Number(n).toLocaleString('en-IN')
const example = computed(() => {
  const base = penalties.value.faculty_rest?.[0]?.base
  const weight = form.value?.w_faculty_rest
  return base && weight != null && !off.value.has('faculty_rest') ? { base, weight, used: used(base, weight) } : null
})
// preferences switched off for this cycle; their weights are kept for when they are switched back on
const off = ref(new Set())
function toggle(key, on) {
  const s = new Set(off.value)
  on ? s.delete(key) : s.add(key)
  off.value = s
}
const preset = computed(() => {
  if (!form.value) return null
  return Object.keys(PRESETS).find((k) => Object.entries(PRESETS[k].w).every(([f, v]) => form.value[f] === v)) || null
})
function applyPreset(k) {
  if (canEdit.value) Object.assign(form.value, PRESETS[k].w)
}
async function load() {
  const d = await call('frappe.client.get', { doctype: 'TT Plan', name: plan.name })
  off.value = new Set((d.preferences_off || '').split(',').map((x) => x.trim()).filter(Boolean))
  form.value = Object.fromEntries([...RULES.map((r) => [r.field, d[r.field] ?? 100]), ['time_limit', d.time_limit], ['num_workers', d.num_workers], ['cross_term_overlap', !!d.cross_term_overlap]])
}
load()
async function save() {
  saving.value = true
  try {
    const weights = Object.fromEntries(RULES.map((r) => [r.field, form.value[r.field]]))
    const values = { ...weights, preferences_off: RULES.filter((r) => off.value.has(r.key)).map((r) => r.key).join(',') }
    if (canEditAll.value) Object.assign(values, { cross_term_overlap: form.value.cross_term_overlap ? 1 : 0, time_limit: form.value.time_limit, num_workers: form.value.num_workers })
    await api('timetable_app.api.scheduler.save_preferences', { plan: plan.name, values })
    toast.success('Rules saved')
    plan.reload()
  } finally {
    saving.value = false
  }
}
</script>
