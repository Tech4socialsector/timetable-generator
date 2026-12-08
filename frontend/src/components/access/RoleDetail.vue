<template>
  <div class="flex flex-col gap-5">
    <div class="flex flex-wrap items-start gap-4">
      <div class="flex size-11 shrink-0 items-center justify-center rounded-xl bg-surface-gray-2">
        <span :class="role.kind === 'school' ? 'lucide-school' : 'lucide-shield'" class="size-5 text-ink-gray-6" aria-hidden="true" />
      </div>
      <div class="min-w-0 flex-1">
        <h2 class="flex items-center gap-2 text-xl font-semibold text-ink-gray-9">
          {{ role.role }}
          <Badge v-if="role.locked" label="Built-in" theme="gray" variant="subtle" size="sm" />
        </h2>
        <p class="mt-0.5 text-sm text-ink-gray-5">{{ role.description || 'Custom role for this site. Tick what it can do below.' }}</p>
      </div>
      <div class="flex gap-2">
        <Button v-if="!role.locked && canManageRoles" label="Delete role" theme="red" variant="ghost" :disabled="holders.length > 0" :title="holders.length ? 'Take everyone off this role first' : 'Delete this role'" @click="emit('delete')" />
        <Button variant="solid" icon-left="lucide-user-plus" label="Add people" @click="emit('add')" />
      </div>
    </div>

    <TabButtons v-if="canManageRoles" v-model="pane" :options="[{ label: 'Permissions', value: 'rights' }, { label: `People (${holders.length})`, value: 'people' }]" class="self-start" />

    <div v-if="pane === 'rights' && canManageRoles" class="flex min-h-[520px] flex-col overflow-hidden rounded-xl border border-outline-gray-2 bg-surface-base md:h-[calc(100vh-330px)]">
      <RolePermissions :key="role.role" :role="role.role" />
    </div>

    <div v-else class="overflow-hidden rounded-xl border border-outline-gray-2 bg-surface-base">
      <ul v-if="holders.length" class="divide-y divide-outline-gray-1">
        <li v-for="p in holders" :key="p.name">
          <button type="button" class="flex w-full items-center gap-3 px-4 py-3 text-left hover:bg-surface-gray-1" @click="emit('person', p)">
            <Avatar :label="p.full_name || p.name" :image="p.user_image" size="lg" />
            <div class="min-w-0 flex-1">
              <div class="truncate font-medium text-ink-gray-9">{{ p.full_name || p.email || p.name }}</div>
              <div class="truncate text-xs text-ink-gray-5">{{ p.email || p.name }}</div>
            </div>
            <div v-if="role.kind === 'school'" class="hidden text-sm text-ink-gray-7 sm:block">
              {{ schoolsOf(p).length ? schoolsOf(p).map(label).join(', ') : '' }}
              <Badge v-if="!schoolsOf(p).length" label="Needs a school" theme="amber" variant="subtle" size="sm" />
            </div>
            <span class="hidden w-40 truncate text-right text-sm text-ink-gray-5 md:block">{{ p.campuses.length ? p.campuses.join(', ') : 'All campuses' }}</span>
            <span class="lucide-chevron-right size-4 text-ink-gray-4" aria-hidden="true" />
          </button>
        </li>
      </ul>
      <EmptyState v-else class="m-4" icon="lucide-user-plus" title="No one has this role yet" description="Add people to give them this role.">
        <Button variant="solid" label="Add people" @click="emit('add')" />
      </EmptyState>
    </div>
  </div>
</template>

<script setup>
import { computed, ref } from 'vue'
import { Avatar, Badge, Button, TabButtons } from 'frappe-ui'
import EmptyState from '@/components/EmptyState.vue'
import RolePermissions from '@/components/settings/RolePermissions.vue'
import { schoolLabeller } from '@/components/access/access'

const props = defineProps({
  role: { type: Object, required: true }, // get_roles row
  people: { type: Array, default: () => [] },
  schools: { type: Array, default: () => [] },
  canManageRoles: { type: Boolean, default: false }, // permission grids: System Manager only
})
const emit = defineEmits(['add', 'person', 'delete'])

const pane = ref('rights')
const holders = computed(() => props.people.filter((p) => p.roles.some((r) => r.role === props.role.role)))
const schoolsOf = (p) => p.roles.find((r) => r.role === props.role.role)?.schools || []
const label = computed(() => schoolLabeller(props.schools))
</script>
