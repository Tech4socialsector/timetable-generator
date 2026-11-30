<template>
  <div class="flex flex-col gap-3 text-[14px] text-[var(--tt-fg)]">
    <p v-if="denied" class="tt-notice"><span class="ic lucide-lock size-4" aria-hidden="true" /> Only a System Manager can manage roles and permissions.</p>
    <ErrorMessage v-else-if="roles.error" :message="errorMessage(roles.error)" />
    <section v-else class="flex flex-col overflow-hidden rounded-[12px] border border-[var(--tt-line)] bg-[var(--tt-surface)]">
      <header class="flex flex-wrap items-center gap-2 border-b border-[var(--tt-line)] px-4 py-3">
        <p class="mr-auto text-[13.5px] text-[var(--tt-muted)]">Choose what each Timetable role can see and do, and who holds each role.</p>
        <button type="button" class="tt-btn sm" @click="newUser"><span class="lucide-user-plus size-4" aria-hidden="true" /> New Staff User</button>
        <button type="button" class="tt-btn primary sm" @click="newRole"><span class="lucide-plus size-4" aria-hidden="true" /> New Role</button>
      </header>
      <div class="grid min-h-[480px] md:h-[min(62vh,620px)] md:grid-cols-[260px_minmax(0,1fr)]">
        <nav class="flex flex-col gap-0.5 overflow-y-auto border-b border-[var(--tt-line)] p-2 md:border-b-0 md:border-r" aria-label="Roles">
          <div v-if="roles.data?.missing_school_roles.length" class="mb-2 rounded-[8px] bg-[var(--tt-warn-soft)] p-2.5 text-[12.5px] text-[var(--tt-warn)]">
            {{ roles.data.missing_school_roles.length }} school roles are not created yet.
            <button type="button" class="mt-1.5 block font-semibold underline" @click="createSchoolRoles">Create them</button>
          </div>
          <div v-if="!roles.data" class="h-40 animate-pulse rounded-[8px] bg-surface-gray-2" />
          <template v-for="g in groups" :key="g.label">
            <div v-if="g.items.length" class="px-2.5 pb-1 pt-2.5 text-[11px] font-semibold uppercase tracking-[.08em] text-[var(--tt-muted)]">{{ g.label }}</div>
            <button v-for="r in g.items" :key="r.role" type="button" :aria-current="r.role === selected ? 'true' : undefined"
              class="flex min-h-9 items-center gap-2 rounded-[7px] px-2.5 py-1.5 text-left hover:bg-[var(--tt-surface-2)] aria-[current=true]:bg-[var(--tt-accent-soft)] aria-[current=true]:font-medium"
              @click="select(r.role)">
              <span class="min-w-0 flex-1 truncate">{{ r.role }}</span>
              <span v-if="r.locked" class="lucide-lock size-3.5 text-[var(--tt-muted)]" title="Comes with the app" aria-label="Comes with the app" />
              <span class="tt-pill !px-1.5 tabular-nums" :title="`${r.users} people`">{{ r.users }}</span>
            </button>
          </template>
        </nav>

        <div v-if="current" class="flex min-h-0 min-w-0 flex-col">
          <div class="flex flex-wrap items-center gap-3 border-b border-[var(--tt-line)] px-4 py-3">
            <div class="mr-auto min-w-0">
              <b class="tt-heading block truncate">{{ current.role }}</b>
              <span class="text-[12.5px] text-[var(--tt-muted)]">{{ current.description || KIND_HELP[current.kind] }}</span>
            </div>
            <div class="flex rounded-[8px] border border-[var(--tt-line)] bg-[var(--tt-surface-2)] p-0.5" role="tablist">
              <button v-for="t in ['Permissions', 'Users']" :key="t" type="button" role="tab" :aria-selected="pane === t"
                class="rounded-[6px] px-3 py-1 text-[13.5px] text-[var(--tt-muted)] aria-selected:bg-[var(--tt-surface)] aria-selected:text-[var(--tt-fg)] aria-selected:shadow-sm" @click="pane = t">
                {{ t }}<template v-if="t === 'Users'"> ({{ current.users }})</template>
              </button>
            </div>
            <button type="button" class="tt-btn sm !border-transparent !text-[var(--tt-bad)]" :disabled="current.locked || current.users > 0"
              :title="current.locked ? 'Comes with the app' : current.users ? 'Remove everyone from this role first' : 'Remove this role'" @click="removeRole">Remove</button>
          </div>
          <RolePermissions v-if="pane === 'Permissions'" :key="`p:${current.role}`" :role="current.role" />
          <RoleUsers v-else :key="`u:${current.role}`" :role="current.role" :school="current.school || ''" :campuses="roles.data?.campuses || []" @changed="roles.reload()" />
        </div>
      </div>
    </section>
    <p class="flex items-center gap-1.5 text-[13px] text-[var(--tt-muted)]"><span class="lucide-circle-check size-4" aria-hidden="true" /> Changes on this tab are saved as you make them.</p>
  </div>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { createResource, dialog, ErrorMessage, toast } from 'frappe-ui'
import RolePermissions from '@/components/settings/RolePermissions.vue'
import RoleUsers from '@/components/settings/RoleUsers.vue'
import { api, errorMessage } from '@/utils/api'

const KIND_HELP = { app: 'Comes with the Timetable app.', other: 'Created for this site.' }
const roles = createResource({ url: 'timetable_app.api.roles.get_roles', method: 'GET', auto: true, onError: () => {} })
const denied = computed(() => /PermissionError|System Manager/.test(String(roles.error?.exc_type || roles.error?.message || '')))
const selected = ref('')
const pane = ref('Permissions')
const groups = computed(() => {
  const list = roles.data?.roles || []
  return [
    { label: 'App roles', items: list.filter((r) => r.kind === 'app') },
    { label: 'School roles', items: list.filter((r) => r.kind === 'school') },
    { label: 'Other roles', items: list.filter((r) => r.kind === 'other') },
  ]
})
const current = computed(() => (roles.data?.roles || []).find((r) => r.role === selected.value))
watch(() => roles.data, (d) => {
  if (d && !d.roles.some((r) => r.role === selected.value)) selected.value = d.roles[0]?.role || ''
})
function select(role) {
  selected.value = role
}

async function createSchoolRoles() {
  try {
    const n = await api('timetable_app.api.roles.create_school_roles', {})
    toast.success(`Created ${n} school role${n === 1 ? '' : 's'}`)
    roles.reload()
  } catch {
    // api() showed the error
  }
}
function newRole() {
  dialog.prompt({
    title: 'New role',
    fields: [{ name: 'role', label: 'Role name', placeholder: 'e.g. Timetable Coordinator', required: true }],
    confirmLabel: 'Create role',
    onConfirm: async ({ values }) => {
      const role = await api('timetable_app.api.roles.create_role', { role_name: values.role }, { silent: true })
      toast.success(`${role} created; give it rights on the Permissions tab`)
      await roles.reload()
      selected.value = role
      pane.value = 'Permissions'
    },
  })
}
function newUser() {
  dialog.prompt({
    title: 'New staff user',
    fields: [
      { name: 'email', label: 'Email', placeholder: 'name@apu.edu.in', required: true },
      { name: 'first_name', label: 'First name', required: true },
      { name: 'last_name', label: 'Last name' },
      { name: 'role', label: 'Role', type: 'select', options: (roles.data?.roles || []).map((r) => ({ label: r.role, value: r.role })), defaultValue: selected.value },
      { name: 'campus', label: 'Campus', type: 'select', options: [{ label: 'All campuses', value: '' }, ...(roles.data?.campuses || []).map((c) => ({ label: c, value: c }))], defaultValue: '',
        description: 'Limits the person to this campus’s plans and Master Data. More campuses can be added on the Users tab.' },
      { name: 'welcome', label: 'Send a welcome email to set a password', type: 'checkbox', defaultValue: true },
    ],
    confirmLabel: 'Create user',
    onConfirm: async ({ values }) => {
      await api('timetable_app.api.roles.create_staff_user', {
        email: values.email, first_name: values.first_name, last_name: values.last_name || '', role: values.role || null, send_welcome_email: values.welcome ? 1 : 0, campuses: values.campus ? [values.campus] : [],
      }, { silent: true })
      toast.success(`${values.email} created`)
      roles.reload()
    },
  })
}
function removeRole() {
  const role = current.value.role
  dialog.danger({
    title: `Remove ${role}?`,
    message: 'The role and its rights on Timetable document types are deleted. This cannot be undone.',
    confirmLabel: 'Remove role',
    onConfirm: async () => {
      await api('timetable_app.api.roles.delete_role', { role }, { silent: true })
      toast.success(`${role} removed`)
      roles.reload()
    },
  })
}
</script>
