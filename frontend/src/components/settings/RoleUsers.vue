<template>
  <div class="flex min-h-0 flex-1 flex-col gap-3 p-4">
    <div class="flex flex-wrap items-center gap-2">
      <Combobox :model-value="null" v-model:query="query" :options="options" :filterable="false" :loading="search.loading"
        placeholder="Add a person by name or email…" class="w-80" aria-label="Add a person to this role" @update:model-value="add" />
      <span v-if="school" class="text-[12.5px] text-[var(--tt-muted)]">People added to a school role also get Timetable Viewer so they can sign in.</span>
    </div>
    <ErrorMessage v-if="users.error" :message="errorMessage(users.error)" />
    <div v-else-if="!users.data" class="h-40 animate-pulse rounded-[10px] bg-surface-gray-2" />
    <div v-else class="tt-tbl-wrap min-h-0 flex-1 overflow-y-auto">
      <table class="tt-tbl">
        <thead class="sticky top-0"><tr><th>Name</th><th>Email</th><th>Campuses</th><th><span class="sr-only">Actions</span></th></tr></thead>
        <tbody>
          <tr v-for="u in users.data" :key="u.name">
            <td class="font-medium">{{ u.full_name || u.name }} <span v-if="!u.enabled" class="tt-pill">Disabled</span></td>
            <td class="text-[var(--tt-muted)]">{{ u.name }}</td>
            <td>
              <span class="flex flex-wrap gap-1">
                <span v-for="c in u.campuses" :key="c" class="tt-pill acc">{{ c }}</span>
                <span v-if="!u.campuses.length" class="tt-pill" title="Not limited to a campus">All campuses</span>
              </span>
            </td>
            <td class="whitespace-nowrap text-right">
              <button type="button" class="tt-btn sm mr-1.5" :aria-label="`Campuses for ${u.full_name || u.name}`" @click="editCampuses(u)">
                <span class="lucide-map-pin size-3.5" aria-hidden="true" /> Campuses
              </button>
              <button type="button" class="tt-btn sm" @click="remove(u)">Remove</button>
            </td>
          </tr>
          <tr v-if="!users.data.length"><td colspan="4" class="py-8 text-center text-[var(--tt-muted)]">Nobody has this role yet.</td></tr>
        </tbody>
      </table>
    </div>
  </div>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { Combobox, createResource, debounce, dialog, ErrorMessage, toast } from 'frappe-ui'
import { api, errorMessage } from '@/utils/api'

const props = defineProps({ role: { type: String, required: true }, school: { type: String, default: '' }, campuses: { type: Array, default: () => [] } })
const emit = defineEmits(['changed'])

const users = createResource({ url: 'timetable_app.api.roles.get_role_users', method: 'GET', params: { role: props.role }, auto: true, onError: () => {} })
const search = createResource({ url: 'timetable_app.api.roles.search_users', method: 'GET', auto: true, params: { query: '' }, onError: () => {} })
const query = ref('')
watch(query, debounce((v) => search.submit({ query: v || '' }), 200))
const options = computed(() => {
  const taken = new Set((users.data || []).map((u) => u.name))
  return (search.data || []).filter((u) => !taken.has(u.name)).map((u) => ({ label: u.full_name || u.name, value: u.name, description: u.name }))
})

async function add(user) {
  if (!user) return
  try {
    await api('timetable_app.api.roles.add_member', { role: props.role, user })
    query.value = ''
    toast.success(`Added to ${props.role}`)
    users.reload()
    emit('changed')
  } catch {
    // api() showed the error
  }
}
function editCampuses(u) {
  if (!props.campuses.length) {
    toast.error('Add a campus in Master Data first')
    return
  }
  dialog.prompt({
    title: `Campuses for ${u.full_name || u.name}`,
    message: 'Tick the campuses whose plans and Master Data this person can see. Leave all unticked for every campus.',
    fields: props.campuses.map((c, i) => ({ name: `c${i}`, label: c, type: 'checkbox', defaultValue: u.campuses.includes(c) })),
    confirmLabel: 'Save',
    onConfirm: async ({ values }) => {
      const picked = props.campuses.filter((c, i) => values[`c${i}`])
      u.campuses = await api('timetable_app.api.roles.set_user_campuses', { user: u.name, campuses: picked }, { silent: true })
      toast.success(picked.length ? `Limited to ${picked.join(', ')}` : 'Can see every campus')
    },
  })
}
function remove(u) {
  dialog.danger({
    title: `Remove ${u.full_name || u.name}?`,
    message: `They will no longer have ${props.role}. Their other roles are not changed.`,
    confirmLabel: 'Remove',
    onConfirm: async () => {
      await api('timetable_app.api.roles.remove_member', { role: props.role, user: u.name })
      toast.success('Removed')
      users.reload()
      emit('changed')
    },
  })
}
</script>
