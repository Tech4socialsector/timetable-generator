<template>
  <div class="flex flex-col gap-3">
    <div class="flex flex-wrap items-center gap-2">
      <TextInput v-model="search" type="search" placeholder="Search by name or email" class="w-full sm:w-72" aria-label="Search people">
        <template #prefix><span class="lucide-search size-4 text-ink-gray-5" aria-hidden="true" /></template>
      </TextInput>
      <Select v-model="roleFilter" :options="roleOptions" class="w-full sm:w-52" aria-label="Filter by role" />
      <Select v-model="campusFilter" :options="campusOptions" class="w-full sm:w-44" aria-label="Filter by campus" />
      <TabButtons v-model="statusFilter" :options="STATUS_OPTIONS" />
      <span class="ml-auto text-sm text-ink-gray-5 tabular-nums">{{ shown.length }} of {{ people.length }}</span>
    </div>

    <div class="overflow-hidden rounded-xl border border-outline-gray-2 bg-surface-base">
      <div class="overflow-x-auto">
        <table class="w-full min-w-[860px] text-sm">
          <thead>
            <tr class="border-b border-outline-gray-2 bg-surface-gray-1 text-left text-xs font-medium uppercase tracking-wide text-ink-gray-5">
              <th class="px-4 py-2.5 font-medium">Person</th>
              <th class="px-4 py-2.5 font-medium">Roles</th>
              <th class="px-4 py-2.5 font-medium">Campuses</th>
              <th class="px-4 py-2.5 font-medium">School access</th>
              <th class="px-4 py-2.5 font-medium">Status</th>
              <th class="w-10 px-2"><span class="sr-only">Open</span></th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="p in shown" :key="p.name" tabindex="0" class="group cursor-pointer border-b border-outline-gray-1 last:border-0 hover:bg-surface-gray-1 focus-visible:bg-surface-gray-1 focus-visible:outline-none"
              :aria-label="`Edit access for ${p.full_name || p.name}`" @click="emit('open', p)" @keydown.enter="emit('open', p)">
              <td class="px-4 py-3">
                <div class="flex items-center gap-3">
                  <Avatar :label="p.full_name || p.name" :image="p.user_image" size="lg" />
                  <div class="min-w-0">
                    <div class="truncate font-medium text-ink-gray-9">{{ p.full_name || p.email || p.name }}</div>
                    <div class="truncate text-xs text-ink-gray-5">{{ p.email || p.name }}</div>
                  </div>
                </div>
              </td>
              <td class="px-4 py-3">
                <div class="flex max-w-[280px] flex-wrap gap-1">
                  <Badge v-for="r in p.roles" :key="r.role" :label="r.role" :theme="r.school_role ? 'blue' : 'gray'" variant="subtle" size="sm" />
                </div>
              </td>
              <td class="px-4 py-3 text-ink-gray-7">
                <span v-if="p.campuses.length">{{ p.campuses.join(', ') }}</span>
                <span v-else class="text-ink-gray-5">All campuses</span>
              </td>
              <td class="px-4 py-3 text-ink-gray-7">
                <template v-if="schoolLine(p)">
                  <div v-for="line in schoolLine(p)" :key="line.role" class="whitespace-nowrap">
                    {{ line.text }} <span class="text-xs text-ink-gray-5">· {{ line.level }}</span>
                  </div>
                </template>
                <span v-else class="text-ink-gray-4">—</span>
              </td>
              <td class="px-4 py-3">
                <Badge :label="personStatus(p).label" :theme="personStatus(p).theme" variant="subtle" size="sm" />
              </td>
              <td class="px-2 text-right">
                <span class="lucide-chevron-right size-4 text-ink-gray-4 group-hover:text-ink-gray-7" aria-hidden="true" />
              </td>
            </tr>
          </tbody>
        </table>
      </div>
      <EmptyState v-if="!shown.length" class="m-4" icon="lucide-users"
        :title="people.length ? 'No one matches these filters' : 'No one has access yet'"
        :description="people.length ? 'Try another role, campus or search.' : 'Add people to give them a role, campuses and schools.'" />
    </div>
  </div>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { Avatar, Badge, Select, TabButtons, TextInput } from 'frappe-ui'
import EmptyState from '@/components/EmptyState.vue'
import { personStatus, schoolLabeller } from '@/components/access/access'

const props = defineProps({
  people: { type: Array, default: () => [] }, // get_people rows
  roles: { type: Array, default: () => [] }, // [{ role, kind }]
  campuses: { type: Array, default: () => [] },
  schools: { type: Array, default: () => [] },
  status: { type: String, default: 'all' }, // start filter: all | attention
})
const emit = defineEmits(['open'])

const STATUS_OPTIONS = [{ label: 'All', value: 'all' }, { label: 'Needs attention', value: 'attention' }]
const search = ref('')
const roleFilter = ref('')
const campusFilter = ref('')
const statusFilter = ref(props.status)
watch(() => props.status, (v) => (statusFilter.value = v))

const roleOptions = computed(() => [{ label: 'All roles', value: '' }, ...props.roles.map((r) => ({ label: r.role, value: r.role }))])
const campusOptions = computed(() => [{ label: 'All campuses', value: '' }, ...props.campuses.map((c) => ({ label: c, value: c }))])
const label = computed(() => schoolLabeller(props.schools))
const roleInfo = computed(() => Object.fromEntries(props.roles.map((r) => [r.role, r])))
const level = (role) => (roleInfo.value[role]?.group ? `${roleInfo.value[role].group} · ${roleInfo.value[role].can_edit ? 'Edit' : 'View'}` : role)

function schoolLine(p) {
  const lines = p.roles.filter((r) => r.school_role).map((r) => ({ role: r.role, text: r.schools.length ? r.schools.map(label.value).join(', ') : 'No school', level: level(r.role) }))
  return lines.length ? lines : null
}

const shown = computed(() => {
  const q = search.value.trim().toLowerCase()
  return props.people.filter((p) =>
    (!q || `${p.full_name} ${p.email} ${p.name}`.toLowerCase().includes(q))
    && (!roleFilter.value || p.roles.some((r) => r.role === roleFilter.value))
    // a person not limited to a campus sees every campus
    && (!campusFilter.value || !p.campuses.length || p.campuses.includes(campusFilter.value))
    && (statusFilter.value !== 'attention' || personStatus(p).key === 'attention'))
})
</script>
