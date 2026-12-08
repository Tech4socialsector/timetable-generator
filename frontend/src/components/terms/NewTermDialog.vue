<template>
  <Dialog v-model:open="open" :title="campus ? `New semester plan · ${campus}` : 'New semester plan'" icon="lucide-calendar-plus" size="lg">
    <form id="tt-new-term" class="flex flex-col gap-5" novalidate @submit.prevent="create">
      <p class="-mt-3 text-p-sm text-ink-gray-6">A semester plan holds one timetable cycle. Its programmes, rooms, faculty and slots come from the campus's Master Data.</p>

      <Select v-if="!campus" v-model="form.campus" class="w-full" label="Campus" required :error="errors.campus"
        :options="campuses.map((c) => ({ label: c, value: c }))" />

      <TextInput v-model="form.plan_name" label="Semester plan name" required :error="errors.plan_name"
        :placeholder="`${campusName || 'Bangalore'} January 2027`" @input="nameEdited = true" />

      <fieldset class="flex flex-col gap-3">
        <legend class="mb-3 text-sm font-semibold text-ink-gray-8">Semester</legend>
        <div class="grid grid-cols-1 gap-3 sm:grid-cols-3">
          <Select v-model="form.plan_year" label="Year" required :options="YEARS.map((y) => ({ label: String(y), value: y }))" :error="errors.plan_year" />
          <Select v-model="form.plan_month" label="Month" required :options="MONTHS.map((m) => ({ label: m, value: m }))" :error="errors.plan_month" />
          <Select v-model="form.career" label="Career" required :options="CAREERS" />
        </div>
        <div class="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <TextInput v-model="form.start_date" type="date" label="Semester starts" />
          <TextInput v-model="form.end_date" type="date" label="Semester ends" :min="form.start_date || undefined" :error="errors.end_date" />
        </div>
      </fieldset>

      <Select v-if="copyable.length" v-model="form.copy_from" class="w-full" label="Start from"
        :description="form.copy_from ? 'Copies programmes, terms, categories, rooms, faculty, meeting slots and courses, and the semester plan’s time slots.' : 'Time slots come from the campus’s Master Data.'"
        :options="[{ label: 'An empty semester plan', value: '' }, ...copyable.map((p) => ({ label: `Copy of ${p.plan_name}`, value: p.name }))]" />

      <ErrorMessage :message="error" />
    </form>
    <template #actions>
      <div class="flex justify-end gap-2">
        <Button label="Cancel" @click="open = false" />
        <Button type="submit" form="tt-new-term" variant="solid" label="Create semester plan" :loading="creating" />
      </div>
    </template>
  </Dialog>
</template>

<script setup>
import { computed, reactive, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { Button, Dialog, ErrorMessage, Select, TextInput, call } from 'frappe-ui'
import { errorMessage } from '@/utils/api'

// campus: the campus the term is for (fixed); without it the dialog asks. terms: existing terms that can be copied.
const props = defineProps({ campus: { type: String, default: '' }, campuses: { type: Array, default: () => [] }, terms: { type: Array, default: () => [] } })
const open = defineModel('open', { type: Boolean, default: false })
const router = useRouter()
const MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December']
const CAREERS = [{ label: 'ALL', value: 'ALL' }, { label: 'UG', value: 'UG' }, { label: 'PG', value: 'PG' }]
const thisYear = new Date().getFullYear()
const YEARS = [thisYear - 1, thisYear, thisYear + 1, thisYear + 2]
const blank = () => ({ plan_name: '', campus: props.campus || props.campuses[0] || '', plan_year: thisYear, plan_month: '', career: 'ALL', start_date: '', end_date: '', copy_from: '' })
const form = reactive(blank())
const errors = reactive({ plan_name: '', campus: '', end_date: '', plan_year: '', plan_month: '' })
const error = ref('')
const creating = ref(false)
const nameEdited = ref(false)
const campusName = computed(() => props.campus || form.campus)
const copyable = computed(() => props.terms.filter((t) => !campusName.value || t.campus === campusName.value))
watch(open, (o) => {
  if (!o) return
  Object.assign(form, blank())
  Object.assign(errors, { plan_name: '', campus: '', end_date: '', plan_year: '', plan_month: '' })
  error.value = ''
  nameEdited.value = false
})
// "January 2027", shown with the plan on cards and pages
const cycle = computed(() => (form.plan_month && form.plan_year ? `${form.plan_month} ${form.plan_year}` : ''))
// suggest "<campus> <month> <year> [UG|PG]" as the name until the user types their own
watch(() => [campusName.value, cycle.value, form.career], ([c, y, career]) => {
  if (!nameEdited.value) form.plan_name = y ? [c, y, career !== 'ALL' && career].filter(Boolean).join(' ') : ''
})
watch(() => form.copy_from, (v) => v && !copyable.value.some((t) => t.name === v) && (form.copy_from = ''))

function validate() {
  errors.plan_name = form.plan_name.trim() ? '' : 'Give the semester plan a name.'
  errors.campus = campusName.value ? '' : 'Choose the campus.'
  errors.plan_year = form.plan_year ? '' : 'Choose the year.'
  errors.plan_month = form.plan_month ? '' : 'Choose the month.'
  errors.end_date = form.start_date && form.end_date && form.end_date < form.start_date ? 'The cycle must end on or after it starts.' : ''
  return !Object.values(errors).some(Boolean)
}
async function create() {
  if (!validate()) return
  creating.value = true
  error.value = ''
  try {
    const name = await call('timetable_app.api.data_io.create_plan', { ...form, plan_name: form.plan_name.trim(), academic_year: cycle.value, campus: campusName.value, copy_from: form.copy_from || null, start_date: form.start_date || null, end_date: form.end_date || null })
    open.value = false
    router.push({ name: form.copy_from ? 'Overview' : 'Sections', params: { plan: name } })
  } catch (e) {
    error.value = errorMessage(e)
  } finally {
    creating.value = false
  }
}
</script>
