<template>
  <PageHead title="Users & access" />
  <div class="tt-view">
    <div class="tt-ph">
      <div>
        <h1>Users &amp; access</h1>
        <p>Manage who can use the Timetable app, what they can do, and which campuses and schools they work on.</p>
      </div>
      <div v-if="ready" class="flex gap-2">
        <Button icon-left="lucide-user-round-plus" label="New account" @click="newOpen = true" />
        <Button variant="solid" icon-left="lucide-plus" label="Add people" @click="openPerson(null)" />
      </div>
    </div>

    <div v-if="denied" class="tt-notice"><span class="ic lucide-lock size-4" aria-hidden="true" /> Only a System Manager can manage users and access.</div>
    <ErrorMessage v-else-if="roles.error || people.error" :message="errorMessage(roles.error || people.error)" />
    <div v-else-if="!ready" class="flex flex-col gap-4">
      <div class="grid gap-3 sm:grid-cols-2 lg:grid-cols-4"><div v-for="i in 4" :key="i" class="h-[104px] animate-pulse rounded-xl bg-surface-gray-2" /></div>
      <div class="h-96 animate-pulse rounded-xl bg-surface-gray-2" />
    </div>

    <template v-else>
      <div class="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard label="People with access" :value="people.data.length" icon="lucide-users" :to="{ query: { tab: 'people' } }" />
        <StatCard label="Programme office" :value="count((p) => p.roles.some((r) => !r.school_role && kindOf(r.role) === 'app' && r.role !== roles.data.view_role))" hint="Managers and approvers" icon="lucide-shield" />
        <StatCard label="School roles" :value="count((p) => p.roles.some((r) => r.school_role))" hint="PO and PC staff" icon="lucide-school" />
        <StatCard label="Needs a school" :value="attention" :tone="attention ? 'amber' : 'gray'" :hint="attention ? 'Can view only until a school is set' : 'Everyone is set up'"
          icon="lucide-triangle-alert" :to="{ query: { tab: 'people', status: 'attention' } }" />
      </div>

      <div class="flex items-center gap-1 border-b border-outline-gray-2" role="tablist" aria-label="Users and access">
        <button v-for="t in tabs" :key="t.key" type="button" role="tab" :aria-selected="tab === t.key"
          class="-mb-px flex items-center gap-2 border-b-2 border-transparent px-3 py-2.5 text-sm font-medium text-ink-gray-5 hover:text-ink-gray-8 aria-selected:border-[var(--tt-brand-2)] aria-selected:text-ink-gray-9"
          @click="go({ tab: t.key })">
          {{ t.label }} <span class="rounded-full bg-surface-gray-2 px-1.5 text-xs tabular-nums text-ink-gray-6">{{ t.count }}</span>
        </button>
      </div>

      <PeopleTable v-if="tab === 'people'" :people="people.data" :roles="roles.data.roles" :campuses="roles.data.campuses" :schools="roles.data.schools"
        :status="route.query.status === 'attention' ? 'attention' : 'all'" @open="openPerson" />
      <template v-else-if="currentRole">
        <button type="button" class="flex items-center gap-1 self-start text-sm text-ink-gray-5 hover:text-ink-gray-8" @click="go({ tab: 'roles' })">
          <span class="lucide-arrow-left size-4" aria-hidden="true" /> All roles
        </button>
        <RoleDetail :role="currentRole" :people="people.data" :schools="roles.data.schools" @add="openPerson(null, currentRole.role)" @person="openPerson" @delete="deleteRole" :can-manage-roles="roles.data.can_manage_roles" />
      </template>
      <RolesGrid v-else :roles="roles.data.roles" :people="people.data" :can-create="roles.data.can_manage_roles" @open="(r) => go({ tab: 'roles', role: r })" @new="newRole" />
    </template>

    <PersonPanel v-if="ready" v-model:open="panelOpen" :person="panelPerson" :preset-role="panelRole" :roles="roles.data.roles.filter((r) => roles.data.grantable.includes(r.role))" :campuses="roles.data.campuses"
      :schools="roles.data.schools" :people="people.data" :view-role="roles.data.view_role" :campus-scope="roles.data.campus_scope" @saved="reload" />
    <NewAccountDialog v-model:open="newOpen" :campuses="roles.data?.campus_scope || []" @created="(p) => { reload(); openPerson(p) }" />
  </div>
</template>

<script setup>
import { computed, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Button, createResource, dialog, ErrorMessage, toast } from 'frappe-ui'
import PageHead from '@/components/PageHead.vue'
import StatCard from '@/components/StatCard.vue'
import NewAccountDialog from '@/components/access/NewAccountDialog.vue'
import PeopleTable from '@/components/access/PeopleTable.vue'
import PersonPanel from '@/components/access/PersonPanel.vue'
import RoleDetail from '@/components/access/RoleDetail.vue'
import RolesGrid from '@/components/access/RolesGrid.vue'
import { personStatus } from '@/components/access/access'
import { api, errorMessage } from '@/utils/api'

const route = useRoute()
const router = useRouter()
const roles = createResource({ url: 'timetable_app.api.roles.get_roles', method: 'GET', auto: true, onError: () => {} })
const people = createResource({ url: 'timetable_app.api.roles.get_people', method: 'GET', auto: true, onError: () => {} })
const ready = computed(() => !!roles.data && !!people.data)
const denied = computed(() => /PermissionError|System Manager/.test(String(roles.error?.exc_type || roles.error?.message || '')))
function reload() {
  roles.reload()
  people.reload()
}

const tab = computed(() => (route.query.tab === 'roles' ? 'roles' : 'people'))
const tabs = computed(() => [
  { key: 'people', label: 'People', count: people.data?.length ?? 0 },
  { key: 'roles', label: 'Roles', count: roles.data?.roles.length ?? 0 },
])
const go = (query) => router.replace({ query })
const currentRole = computed(() => (tab.value === 'roles' && route.query.role ? roles.data?.roles.find((r) => r.role === route.query.role) : null))

const kindOf = (role) => roles.data?.roles.find((r) => r.role === role)?.kind
const count = (test) => (people.data || []).filter(test).length
const attention = computed(() => count((p) => personStatus(p).key === 'attention'))

const panelOpen = ref(false)
const panelPerson = ref(null)
const panelRole = ref('')
const newOpen = ref(false)
function openPerson(p, presetRole = '') {
  panelPerson.value = p
  panelRole.value = presetRole
  panelOpen.value = true
}

function newRole() {
  dialog.prompt({
    title: 'New custom role',
    message: 'A role is a set of permissions. After creating it, tick what it can do, then add people.',
    fields: [{ name: 'role', label: 'Role name', placeholder: 'e.g. Timetable Coordinator', required: true }],
    confirmLabel: 'Create role',
    onConfirm: async ({ values }) => {
      const role = await api('timetable_app.api.roles.create_role', { role_name: values.role }, { silent: true })
      toast.success(`${role} created`)
      await roles.reload()
      go({ tab: 'roles', role })
    },
  })
}
function deleteRole() {
  const role = currentRole.value.role
  dialog.danger({
    title: `Delete ${role}?`,
    message: 'The role and its permissions are deleted. This cannot be undone.',
    confirmLabel: 'Delete role',
    onConfirm: async () => {
      await api('timetable_app.api.roles.delete_role', { role }, { silent: true })
      toast.success(`${role} deleted`)
      go({ tab: 'roles' })
      reload()
    },
  })
}
</script>
