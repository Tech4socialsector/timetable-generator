<template>
  <SidePanel v-model:open="open" :title="person ? person.full_name || person.name : 'Add people'" :subtitle="person ? person.email || person.name : 'Give a staff member access to the Timetable app'" width="44rem">
    <div class="flex flex-col gap-7">
      <section v-if="!person" class="flex flex-col gap-2">
        <h3 class="text-sm font-semibold text-ink-gray-9">Person</h3>
        <Combobox v-model="picked" v-model:query="query" :options="userOptions" :filterable="false" :loading="search.loading" placeholder="Search staff by name or email" class="w-full" aria-label="Person" />
        <p class="text-xs text-ink-gray-5">Not listed? Close this and use <b>New account</b> first.</p>
      </section>

      <section class="flex flex-col gap-2">
        <div>
          <h3 class="text-sm font-semibold text-ink-gray-9">Campuses</h3>
          <p class="text-xs text-ink-gray-5">Which campuses’ semester plans and Master Data they can see.{{ campusScope ? "" : " Leave empty for all campuses." }}</p>
        </div>
        <MultiSelect v-model="draft.campuses" :options="campuses.map((c) => ({ label: c, value: c }))" :placeholder="campusScope ? 'Choose campuses' : 'All campuses'" class="w-full" aria-label="Campuses" />
      </section>

      <section class="flex flex-col gap-3">
        <div class="flex flex-wrap items-end gap-2">
          <div class="mr-auto">
            <h3 class="text-sm font-semibold text-ink-gray-9">School access</h3>
            <p class="text-xs text-ink-gray-5">For each school: no access, or which office they work in and whether they can view or edit its records.</p>
          </div>
          <Select v-model="setAll" :options="[{ label: 'Set all to…', value: '' }, ...levelOptions]" class="w-44" aria-label="Set every school to" />
        </div>
        <div class="overflow-hidden rounded-lg border border-outline-gray-2">
          <table class="w-full text-sm">
            <thead>
              <tr class="border-b border-outline-gray-2 bg-surface-gray-1 text-left text-xs font-medium uppercase tracking-wide text-ink-gray-5">
                <th class="px-3 py-2 font-medium">School</th><th class="w-64 px-3 py-2 font-medium">Access</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="sc in visibleSchools" :key="sc.name" class="border-b border-outline-gray-1 last:border-0">
                <td class="px-3 py-2">
                  <div class="font-medium text-ink-gray-9">{{ sc.school_code }}</div>
                  <div class="text-xs text-ink-gray-5">{{ sc.school_name }}<template v-if="multiCampus"> · {{ sc.campus }}</template></div>
                </td>
                <td class="px-3 py-2">
                  <Select v-model="draft.perSchool[sc.name]" :options="[{ label: 'No access', value: '' }, ...levelOptions]" class="w-full" :aria-label="`Access to ${sc.school_code}`" />
                </td>
              </tr>
              <tr v-if="!visibleSchools.length"><td colspan="2" class="px-3 py-6 text-center text-ink-gray-5">No schools on the chosen campuses. Add them in Master Data.</td></tr>
            </tbody>
          </table>
        </div>
        <p class="text-xs text-ink-gray-5">
          <b>View</b>: see the school’s courses, faculty and Master Data. <b>Edit</b>: also add, change and delete them; Programme Office and Coordinator changes are verified by the other office.
          Everyone with school access can view every school.
        </p>
      </section>

      <section class="flex flex-col gap-3">
        <div>
          <h3 class="text-sm font-semibold text-ink-gray-9">Other roles</h3>
          <p class="text-xs text-ink-gray-5">Roles that work across every school.</p>
        </div>
        <div v-for="(role, i) in draft.other" :key="role" class="flex items-start gap-3 rounded-lg border border-outline-gray-2 p-3">
          <div class="flex size-8 shrink-0 items-center justify-center rounded-md bg-surface-gray-2"><span class="lucide-shield size-4 text-ink-gray-6" aria-hidden="true" /></div>
          <div class="min-w-0 flex-1">
            <div class="font-medium text-ink-gray-9">{{ role }}</div>
            <div class="text-xs text-ink-gray-5">{{ info(role).description }}</div>
            <div v-if="info(role).kind === 'school'" class="mt-1 text-xs text-[var(--tt-warn)]">No school chosen: view only. Set it per school above.</div>
          </div>
          <Tooltip :text="viewerNeeded(role) ? 'Needed to sign in while they have school access' : 'Remove this role'">
            <Button icon="lucide-x" variant="ghost" :disabled="viewerNeeded(role)" :aria-label="`Remove ${role}`" @click="draft.other.splice(i, 1)" />
          </Tooltip>
        </div>
        <Combobox v-if="addable.length" v-model="adding" :options="addable" placeholder="+ Add a role" class="w-full" aria-label="Add a role" />
      </section>

      <p v-if="person && person.editable === false" class="tt-notice"><span class="ic lucide-lock size-4" aria-hidden="true" /> This person also works on campuses you don't manage; a System Manager or Super Admin can change their access.</p>
      <ErrorMessage :message="error" />
    </div>

    <template #footer>
      <Button v-if="person && person.editable !== false" label="Remove all access" theme="red" variant="ghost" @click="removeAll" />
      <span v-if="dirty" class="text-xs text-ink-gray-5" :class="{ 'ml-auto': !person }">Unsaved changes</span>
      <div class="ml-auto flex gap-2">
        <Button label="Cancel" @click="open = false" />
        <Button variant="solid" :label="person ? 'Save changes' : 'Give access'" :loading="saving" :disabled="!user || !dirty || person?.editable === false" @click="save" />
      </div>
    </template>
  </SidePanel>
</template>

<script setup>
import { computed, reactive, ref, watch } from 'vue'
import { Button, Combobox, createResource, debounce, dialog, ErrorMessage, MultiSelect, Select, toast, Tooltip } from 'frappe-ui'
import SidePanel from '@/components/SidePanel.vue'
import { KIND_LABEL } from '@/components/access/access'
import { api, errorMessage } from '@/utils/api'

const open = defineModel('open', { type: Boolean, default: false })
const props = defineProps({
  person: { type: Object, default: null }, // get_people row; null = add someone
  presetRole: { type: String, default: '' }, // from a role's page: a role to start with
  roles: { type: Array, default: () => [] }, // get_roles rows: { role, kind, description, group, can_edit }
  campuses: { type: Array, default: () => [] },
  schools: { type: Array, default: () => [] }, // [{ name, school_code, school_name, campus }]
  people: { type: Array, default: () => [] }, // to start from what a picked person already has
  viewRole: { type: String, default: '' }, // the role people with school access keep so they can sign in
  campusScope: { type: Array, default: null }, // an Admin's campuses: people they add start there and stay within them
})
const emit = defineEmits(['saved'])

// perSchool: { school: school role or '' }; other: roles that are not per school
const draft = reactive({ campuses: [], perSchool: {}, other: [] })
const picked = ref(null)
const query = ref('')
const adding = ref(null)
const setAll = ref('')
const error = ref('')
const saving = ref(false)
let initial = ''

const search = createResource({ url: 'timetable_app.api.roles.search_users', method: 'GET', params: { query: '' }, onError: () => {} })
watch(query, debounce((v) => search.submit({ query: v || '' }), 200))
const userOptions = computed(() => (search.data || []).map((u) => ({ label: u.full_name || u.email || u.name, value: u.name, description: u.email || u.name })))
const user = computed(() => props.person?.name || picked.value)

const byRole = computed(() => Object.fromEntries(props.roles.map((r) => [r.role, r])))
const info = (role) => byRole.value[role] || { kind: 'other', description: '' }
const levelOptions = computed(() => props.roles.filter((r) => r.kind === 'school')
  .map((r) => ({ label: `${r.group} · ${r.can_edit ? 'Edit' : 'View'}`, value: r.role })))
const multiCampus = computed(() => new Set(props.schools.map((s) => s.campus)).size > 1)
const visibleSchools = computed(() => props.schools.filter((s) => !draft.campuses.length || draft.campuses.includes(s.campus)))
const hasSchoolAccess = computed(() => Object.values(draft.perSchool).some(Boolean))
const viewerNeeded = (role) => role === props.viewRole && hasSchoolAccess.value
const addable = computed(() => {
  const held = new Set(draft.other)
  return Object.entries(KIND_LABEL).filter(([kind]) => kind !== 'school')
    .map(([kind, group]) => ({ group, options: props.roles.filter((r) => r.kind === kind && !held.has(r.role)).map((r) => ({ label: r.role, value: r.role, description: r.description })) }))
    .filter((g) => g.options.length)
})

function payload() {
  const bySchoolRole = {}
  for (const [school, role] of Object.entries(draft.perSchool)) if (role) (bySchoolRole[role] ||= []).push(school)
  return [
    ...draft.other.map((role) => ({ role, schools: [] })),
    ...Object.entries(bySchoolRole).map(([role, schools]) => ({ role, schools: schools.sort() })),
  ]
}
const snapshot = () => JSON.stringify({ c: [...draft.campuses].sort(), r: payload().map((r) => `${r.role}:${r.schools.join(',')}`).sort() })
const dirty = computed(() => snapshot() !== initial)

function load(row) {
  draft.campuses = [...(row?.campuses?.length || !props.campusScope ? row?.campuses || [] : props.campusScope)]
  draft.perSchool = Object.fromEntries(props.schools.map((s) => [s.name, '']))
  draft.other = []
  for (const r of row?.roles || []) {
    if (r.school_role && r.schools.length) r.schools.forEach((s) => (draft.perSchool[s] = r.role))
    else draft.other.push(r.role) // includes a school role held with no school yet
  }
  initial = snapshot()
  const preset = props.presetRole && info(props.presetRole)
  if (preset && preset.kind !== 'school' && !draft.other.includes(props.presetRole)) draft.other.push(props.presetRole)
  if (preset?.kind === 'school') setAll.value = '' // chosen per school below
}
// school access needs the sign-in role; it comes back automatically when the first school is given
watch(hasSchoolAccess, (has) => {
  if (has && props.viewRole && !draft.other.includes(props.viewRole)) draft.other.push(props.viewRole)
})
watch(adding, (role) => {
  if (!role) return
  draft.other.push(role)
  setTimeout(() => (adding.value = null))
})
watch(setAll, (role) => {
  if (!role) return
  visibleSchools.value.forEach((s) => (draft.perSchool[s.name] = role))
  setTimeout(() => (setAll.value = ''))
})
// schools on campuses they can no longer see lose their access
watch(() => [...draft.campuses], () => {
  const ok = new Set(visibleSchools.value.map((s) => s.name))
  for (const s of Object.keys(draft.perSchool)) if (!ok.has(s)) draft.perSchool[s] = ''
})
watch(open, (o) => {
  if (!o) return
  error.value = ''
  picked.value = null
  load(props.person)
  if (!props.person) search.submit({ query: '' })
})
watch(picked, (u) => load(props.people.find((p) => p.name === u)))

async function save() {
  saving.value = true
  error.value = ''
  try {
    await api('timetable_app.api.roles.save_person_access', { user: user.value, roles: payload(), campuses: draft.campuses }, { silent: true })
    toast.success(props.person ? 'Access updated' : 'Access given')
    open.value = false
    emit('saved')
  } catch (e) {
    error.value = errorMessage(e)
  } finally {
    saving.value = false
  }
}
function removeAll() {
  dialog.danger({
    title: `Remove all access for ${props.person.full_name || props.person.name}?`,
    message: 'They lose every Timetable role, campus and school. Their account itself stays.',
    confirmLabel: 'Remove access',
    onConfirm: async () => {
      await api('timetable_app.api.roles.save_person_access', { user: props.person.name, roles: [], campuses: [] })
      toast.success('Access removed')
      open.value = false
      emit('saved')
    },
  })
}
</script>
