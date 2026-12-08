<template>
  <Dialog v-model:open="open" title="New staff account" size="lg">
    <form class="flex flex-col gap-4" @submit.prevent="create">
      <p class="text-sm text-ink-gray-5">Creates a sign-in for someone who isn’t in the system yet. You’ll choose their roles, campuses and schools next.</p>
      <div class="grid gap-4 sm:grid-cols-2">
        <FormControl v-model="form.first_name" label="First name" required />
        <FormControl v-model="form.last_name" label="Last name" />
      </div>
      <FormControl v-model="form.email" type="email" label="Work email" placeholder="name@apu.edu.in" required />
      <FormControl v-model="form.welcome" type="checkbox" label="Email them a link to set their password" />
      <ErrorMessage :message="error" />
      <div class="flex justify-end gap-2">
        <Button label="Cancel" @click="open = false" />
        <Button type="submit" variant="solid" label="Create and continue" :loading="saving" :disabled="!form.email || !form.first_name" />
      </div>
    </form>
  </Dialog>
</template>

<script setup>
import { reactive, ref, watch } from 'vue'
import { Button, Dialog, ErrorMessage, FormControl } from 'frappe-ui'
import { api, errorMessage } from '@/utils/api'

const open = defineModel('open', { type: Boolean, default: false })
// an Admin's new accounts start on their campuses (they can narrow it in the access panel next)
const props = defineProps({ campuses: { type: Array, default: () => [] } })
const emit = defineEmits(['created'])
const form = reactive({ first_name: '', last_name: '', email: '', welcome: true })
const error = ref('')
const saving = ref(false)

watch(open, (o) => {
  if (!o) return
  Object.assign(form, { first_name: '', last_name: '', email: '', welcome: true })
  error.value = ''
})

async function create() {
  saving.value = true
  error.value = ''
  try {
    const user = await api('timetable_app.api.roles.create_staff_user', {
      email: form.email, first_name: form.first_name, last_name: form.last_name, send_welcome_email: form.welcome ? 1 : 0, campuses: props.campuses,
    }, { silent: true })
    open.value = false
    emit('created', { name: user, email: form.email, full_name: [form.first_name, form.last_name].filter(Boolean).join(' '), enabled: 1, campuses: [...props.campuses], roles: [], editable: true })
  } catch (e) {
    error.value = errorMessage(e)
  } finally {
    saving.value = false
  }
}
</script>
