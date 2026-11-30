<template>
  <Dialog v-model:open="open" :title="campus ? `New term · ${campus}` : 'New term'" size="lg">
    <form class="space-y-4" @submit.prevent="create">
      <TextInput v-model="form.plan_name" label="Term name" :placeholder="`${campus || 'Bangalore'} January 2027`" required />
      <div class="grid grid-cols-2 gap-3">
        <Select v-if="!campus" v-model="form.campus" class="w-full" label="Campus" :options="campuses.map((c) => ({ label: c, value: c }))" />
        <TextInput v-model="form.academic_year" label="Cycle" placeholder="January 2027" />
        <TextInput v-model="form.start_date" type="date" label="Cycle starts" />
        <TextInput v-model="form.end_date" type="date" label="Cycle ends" />
      </div>
      <Select v-if="copyable.length" v-model="form.copy_from" class="w-full" label="Start from"
        :description="form.copy_from ? 'Copies programmes, sub-terms, categories, rooms, faculty, meetings and sections, and the term’s time slots.' : 'Time slots come from the campus’s Master Data.'"
        :options="[{ label: 'An empty term', value: '' }, ...copyable.map((p) => ({ label: `Copy of ${p.plan_name}`, value: p.name }))]" />
      <ErrorMessage :message="error" />
      <div class="flex justify-end gap-2 pt-2">
        <Button label="Cancel" @click="open = false" />
        <Button type="submit" variant="solid" label="Create term" :loading="creating" />
      </div>
    </form>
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
const form = reactive({ plan_name: '', campus: '', academic_year: '', start_date: '', end_date: '', copy_from: '' })
const error = ref('')
const creating = ref(false)
const copyable = computed(() => props.terms.filter((t) => !props.campus || t.campus === props.campus))
watch(open, (o) => {
  if (!o) return
  Object.assign(form, { plan_name: '', campus: props.campus || props.campuses[0] || '', academic_year: '', start_date: '', end_date: '', copy_from: '' })
  error.value = ''
})
async function create() {
  if (!form.plan_name.trim()) return (error.value = 'Give the term a name.')
  creating.value = true
  error.value = ''
  try {
    const name = await call('timetable_app.api.data_io.create_plan', { ...form, campus: props.campus || form.campus, copy_from: form.copy_from || null, start_date: form.start_date || null, end_date: form.end_date || null })
    open.value = false
    router.push({ name: form.copy_from ? 'Overview' : 'Import', params: { plan: name } })
  } catch (e) {
    error.value = errorMessage(e)
  } finally {
    creating.value = false
  }
}
</script>
