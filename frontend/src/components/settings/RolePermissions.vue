<template>
  <div class="flex min-h-0 flex-1 flex-col gap-3 p-4">
    <div class="flex flex-wrap items-center gap-3">
      <TextInput v-model="q" type="search" placeholder="Search document types…" class="w-72" aria-label="Search document types">
        <template #prefix><span class="lucide-search size-4 text-ink-gray-5" aria-hidden="true" /></template>
      </TextInput>
      <Checkbox v-model="onlyGranted" label="Only show granted" class="ml-auto" />
    </div>
    <p class="tt-notice !text-[12.5px]">
      <span class="ic lucide-info size-4 shrink-0" aria-hidden="true" />
      <span><b>Read</b> lets people open the screen that shows a document type. Turning a right on adds what it needs (Create → Write → Read);
        turning one off removes what depends on it. <b>Reset</b> puts back the rights the app ships with, for every role on that document type.</span>
    </p>
    <ErrorMessage v-if="perms.error" :message="errorMessage(perms.error)" />
    <div v-else-if="!perms.data" class="h-60 animate-pulse rounded-[10px] bg-surface-gray-2" />
    <div v-else class="tt-tbl-wrap min-h-0 flex-1 overflow-y-auto">
      <table class="tt-tbl">
        <thead class="sticky top-0 z-[1]">
          <tr>
            <th class="uppercase tracking-[.04em]">Document type</th>
            <th v-for="p in PTYPES" :key="p" class="text-center uppercase tracking-[.04em]">{{ p }}</th>
            <th><span class="sr-only">Reset</span></th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="d in shown" :key="d.doctype">
            <td>
              <div class="font-medium">{{ d.label }}</div>
              <div class="mt-0.5 flex flex-wrap gap-1">
                <span v-if="d.screen" class="tt-pill !text-[11px]">Screen: {{ d.screen }}</span>
                <span v-if="d.customised" class="tt-pill warn !text-[11px]">Customised</span>
              </div>
            </td>
            <td v-for="p in PTYPES" :key="p" class="text-center">
              <span v-if="SUBMIT_ONLY.includes(p) && !d.submittable" class="text-[var(--tt-faint)]" title="Not a submittable document type">—</span>
              <input v-else type="checkbox" class="size-[17px] cursor-pointer accent-[var(--tt-accent)] disabled:cursor-wait"
                :checked="!!d.rights[p]" :disabled="busy === d.doctype" :aria-label="`${p} on ${d.label}`" @change="toggle(d, p, $event.target.checked)" />
            </td>
            <td class="text-right">
              <button v-if="d.customised" type="button" class="tt-btn sm" :disabled="busy === d.doctype" @click="reset(d)">Reset</button>
            </td>
          </tr>
          <tr v-if="!shown.length"><td :colspan="PTYPES.length + 2" class="py-8 text-center text-[var(--tt-muted)]">Nothing matches.</td></tr>
        </tbody>
      </table>
    </div>
  </div>
</template>

<script setup>
import { computed, ref } from 'vue'
import { Checkbox, createResource, dialog, ErrorMessage, TextInput, toast } from 'frappe-ui'
import { api, errorMessage } from '@/utils/api'

const props = defineProps({ role: { type: String, required: true } })
const PTYPES = ['read', 'write', 'create', 'delete', 'submit', 'cancel', 'amend']
const SUBMIT_ONLY = ['submit', 'cancel', 'amend']

const perms = createResource({ url: 'timetable_app.api.roles.get_role_permissions', method: 'GET', params: { role: props.role }, auto: true, onError: () => {} })
const q = ref('')
const onlyGranted = ref(false)
const busy = ref('')
const shown = computed(() =>
  (perms.data || []).filter((d) => (!q.value || `${d.label} ${d.screen}`.toLowerCase().includes(q.value.toLowerCase())) && (!onlyGranted.value || Object.values(d.rights).some(Boolean))),
)

async function toggle(d, p, on) {
  busy.value = d.doctype
  try {
    d.rights = await api('timetable_app.api.roles.set_permission', { role: props.role, doctype: d.doctype, ptype: p, value: on ? 1 : 0 })
    d.customised = true
    toast.success(`${p[0].toUpperCase()}${p.slice(1)} ${on ? 'on' : 'off'} for ${d.label}`, { id: 'perm-saved' })
  } catch {
    perms.reload() // put the checkbox back as it is on the server
  } finally {
    busy.value = ''
  }
}

function reset(d) {
  dialog.confirm({
    title: `Reset ${d.label}?`,
    message: `Every role goes back to the rights the app ships with for ${d.label}, not only ${props.role}.`,
    confirmLabel: 'Reset',
    onConfirm: async () => {
      await api('timetable_app.api.roles.reset_doctype', { doctype: d.doctype })
      toast.success(`${d.label} reset`)
      perms.reload()
    },
  })
}
</script>
