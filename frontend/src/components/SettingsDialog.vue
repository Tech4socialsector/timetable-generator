<template>
  <Dialog v-model:open="open" size="7xl" title="Settings">
    <div class="text-[14px] text-[var(--tt-fg)]">
      <div class="mb-5 flex gap-1 border-b border-[var(--tt-line)]" role="tablist">
        <button v-for="t in TABS" :key="t.key" type="button" role="tab" :aria-selected="tab === t.key"
          class="-mb-px flex min-h-11 items-center gap-1.5 border-b-2 border-transparent px-3.5 font-medium text-[var(--tt-muted)] hover:text-[var(--tt-fg)] aria-selected:border-[var(--tt-brand-2)] aria-selected:text-[var(--tt-accent)]"
          @click="tab = t.key">
          <span :class="t.icon" class="size-4" aria-hidden="true" /> {{ t.label }}
        </button>
        <router-link v-if="session.can_manage_access" :to="{ name: 'Access' }" class="-mb-px ml-auto flex min-h-11 items-center gap-1.5 px-3.5 font-medium text-[var(--tt-accent)] hover:underline" @click="open = false">
          <span class="lucide-key-round size-4" aria-hidden="true" /> Users &amp; access <span class="lucide-arrow-right size-3.5" aria-hidden="true" />
        </router-link>
      </div>

      <div v-if="settings.error"><ErrorMessage :message="errorMessage(settings.error)" /></div>
      <div v-else-if="!settings.data" class="h-80 animate-pulse rounded-[10px] bg-surface-gray-2" />
      <div v-else class="grid items-start gap-6 lg:grid-cols-[minmax(0,1fr)_300px]">
        <div class="flex min-w-0 flex-col gap-6">
          <p v-if="!canEdit" class="tt-notice"><span class="ic lucide-lock size-4" aria-hidden="true" /> Only the programme office or a system manager can change these settings.</p>

          <div class="grid gap-4 sm:grid-cols-[auto_minmax(0,1fr)]">
            <div>
              <div class="mb-1.5 text-[13px] font-medium">Logo</div>
              <div class="grid size-14 place-items-center overflow-hidden rounded-[10px] border border-[var(--tt-line)] bg-[var(--tt-surface-2)]">
                <img v-if="form.logo" :src="form.logo" alt="Logo" class="size-full object-contain" />
                <span v-else class="lucide-image size-6 text-[var(--tt-muted)]" aria-hidden="true" />
              </div>
            </div>
            <div class="flex flex-col gap-2">
              <TextInput v-model="form.app_name" label="App name" :disabled="!canEdit" maxlength="60" />
              <div v-if="canEdit" class="flex flex-wrap gap-2">
                <FileUploader file-types="image/*" :private="false" doctype="TT Settings" docname="TT Settings" fieldname="logo" @success="(f) => (form.logo = f.file_url)">
                  <template #default="{ openFileSelector, uploading, progress }">
                    <button type="button" class="tt-btn sm" :disabled="uploading" @click="openFileSelector">
                      <span class="lucide-upload size-4" aria-hidden="true" /> {{ uploading ? `Uploading ${progress}%` : form.logo ? 'Change logo' : 'Upload logo' }}
                    </button>
                  </template>
                </FileUploader>
                <button v-if="form.logo" type="button" class="tt-btn sm" @click="form.logo = ''">Remove logo</button>
              </div>
            </div>
          </div>

          <div v-for="c in COLOURS" :key="c.key" class="flex flex-col gap-2.5">
            <div class="text-[13px] font-medium">{{ c.label }} <span class="font-normal text-[var(--tt-muted)]">· {{ c.help }}</span></div>
            <div class="flex flex-wrap items-center gap-2.5">
              <button v-for="hex in PRESETS[c.key]" :key="hex" type="button" :disabled="!canEdit" :aria-pressed="same(form[c.key], hex)"
                :aria-label="`${c.label} ${hex}${hex === PRESETS[c.key][0] ? ' (Azim Premji University)' : ''}`" :title="hex"
                class="size-9 rounded-full border-2 border-white shadow-[0_0_0_1px_var(--tt-line)] aria-pressed:shadow-[0_0_0_2px_var(--tt-fg)] disabled:cursor-not-allowed"
                :style="{ background: hex }" @click="form[c.key] = hex" />
              <label class="ml-1 flex h-10 items-center gap-2 rounded-[8px] border border-[var(--tt-line)] bg-[var(--tt-surface)] px-2.5">
                <input type="color" :value="isHex(form[c.key]) ? form[c.key] : '#000000'" :disabled="!canEdit" class="h-6 w-9 cursor-pointer border-0 bg-transparent p-0"
                  :aria-label="`${c.label} picker`" @input="form[c.key] = $event.target.value.toUpperCase()" />
                <input v-model="form[c.key]" type="text" maxlength="7" :disabled="!canEdit" class="tt-mono w-[5.5rem] border-0 bg-transparent p-0 text-[13px] focus:ring-0"
                  :aria-label="`${c.label} hex value`" />
              </label>
            </div>
            <p v-if="!isHex(form[c.key])" class="text-[13px] text-[var(--tt-bad)]">Use a colour like {{ PRESETS[c.key][0] }}.</p>
            <div v-else-if="c.ramp" class="flex h-6 overflow-hidden rounded-full" aria-hidden="true">
              <span v-for="s in shadeRamp(form[c.key])" :key="s" class="flex-1" :style="{ background: s }" />
            </div>
          </div>

          <div class="grid gap-4 sm:grid-cols-2">
            <Select v-model="form.font_family" label="Body font" :options="fontOptions" :disabled="!canEdit" />
            <Select v-model="form.heading_font" label="Heading font" :options="fontOptions" :disabled="!canEdit" />
          </div>
          <p class="text-[13px] text-[var(--tt-muted)]">Changes show immediately so you can preview them. Save to apply for everyone; close without saving to undo.</p>
        </div>

        <aside class="overflow-hidden rounded-[12px] border border-[var(--tt-line)] bg-[var(--tt-bg)] shadow-sm" aria-label="Preview">
          <div class="flex items-center gap-2 bg-nav px-3.5 py-3 text-white">
            <span class="grid size-6 place-items-center overflow-hidden rounded-[6px] bg-white text-[var(--tt-accent)]">
              <img v-if="form.logo" :src="form.logo" alt="" class="size-full object-contain" />
              <span v-else class="text-[12px] font-bold">{{ (form.app_name || 'T')[0].toUpperCase() }}</span>
            </span>
            <b class="tt-heading truncate text-[14.5px]">{{ form.app_name || 'Timetabling' }}</b>
          </div>
          <div class="flex flex-col gap-3 p-3">
            <div class="flex flex-col gap-2 rounded-[10px] border border-[var(--tt-line)] bg-[var(--tt-surface)] p-3">
              <h3 class="text-[16px] font-bold text-[var(--tt-accent)]">Section heading</h3>
              <p class="text-[12.5px] leading-snug text-[var(--tt-muted)]">Body text in the chosen font. Course lists, faculty and rooms read like this.</p>
              <div class="flex flex-wrap items-center gap-1.5">
                <span class="tt-btn primary sm">Primary</span><span class="tt-btn sm">Outline</span><span class="tt-pill acc tabular-nums">63 / 100</span>
              </div>
            </div>
            <div class="flex items-center gap-2 rounded-[8px] bg-[var(--tt-warn-soft)] px-3 py-2 text-[13px] font-medium text-[var(--tt-warn)] shadow-[inset_3px_0_0_var(--tt-brand-2)]">
              <span class="lucide-circle-check size-4" aria-hidden="true" /> Highlighted item
            </div>
            <div class="h-1.5 overflow-hidden rounded-full bg-[var(--tt-line-soft)]"><i class="block h-full w-3/5 rounded-full bg-[var(--tt-brand)]" /></div>
          </div>
        </aside>
      </div>
    </div>
    <template #actions>
      <div v-if="tab === 'appearance'" class="flex w-full flex-wrap items-center gap-2">
        <Button v-if="canEdit" variant="solid" label="Save" :loading="saving" :disabled="!dirty || !valid" @click="save" />
        <Button v-if="canEdit" variant="ghost" label="Reset to APU defaults" :disabled="isDefault" @click="Object.assign(form, settings.data.defaults)" />
        <span v-if="dirty" class="ml-auto text-[13px] text-[var(--tt-muted)]">Not saved yet</span>
      </div>
    </template>
  </Dialog>
</template>

<script setup>
import { computed, reactive, ref, watch } from 'vue'
import { Button, createResource, Dialog, ErrorMessage, FileUploader, Select, TextInput, toast, call } from 'frappe-ui'
import { useSettingsDialog } from '@/composables/useSettingsDialog'
import { session } from '@/session'
import { errorMessage } from '@/utils/api'
import { applyAppearance, DEFAULT_APPEARANCE, isHex, loadFont, PRESETS, shadeRamp } from '@/utils/theme'

const COLOURS = [
  { key: 'primary_color', label: 'Brand colour', help: 'top bar, buttons, links, finished steps', ramp: true },
  { key: 'secondary_color', label: 'Accent colour', help: 'current step, warnings, highlights', ramp: false },
]
const KEYS = Object.keys(DEFAULT_APPEARANCE)
const TABS = [
  { key: 'appearance', label: 'Appearance', icon: 'lucide-droplet' },
]
const tab = ref('appearance')
const { open } = useSettingsDialog()
const settings = createResource({ url: 'timetable_app.api.settings.get_settings', method: 'GET', onError: () => {} })
const form = reactive({ ...DEFAULT_APPEARANCE })
const saved = ref({ ...DEFAULT_APPEARANCE })
const saving = ref(false)

const canEdit = computed(() => !!settings.data?.can_edit)
const fontOptions = computed(() => (settings.data?.fonts || []).map((f) => ({ label: f, value: f })))
const same = (a, b) => String(a || '').toUpperCase() === String(b || '').toUpperCase()
const valid = computed(() => isHex(form.primary_color) && isHex(form.secondary_color))
const dirty = computed(() => KEYS.some((k) => !same(form[k], saved.value[k])))
const isDefault = computed(() => KEYS.every((k) => same(form[k], settings.data?.defaults?.[k])))

watch(open, async (o) => {
  if (o) {
    tab.value = 'appearance'
    await settings.reload().catch(() => {})
    if (!settings.data) return
    Object.assign(form, settings.data.appearance)
    saved.value = { ...settings.data.appearance }
    settings.data.fonts.forEach(loadFont)
  } else {
    applyAppearance(saved.value) // closed without saving: undo the live preview
  }
})
// live preview on the whole app while the dialog is open
watch(form, () => {
  if (open.value && valid.value) applyAppearance(form)
})

async function save() {
  saving.value = true
  try {
    const a = await call('timetable_app.api.settings.save_appearance', { ...form, primary_color: form.primary_color.toUpperCase(), secondary_color: form.secondary_color.toUpperCase() })
    saved.value = { ...a }
    Object.assign(form, a)
    session.appearance = a
    applyAppearance(a)
    toast.success('Saved for everyone')
  } catch (e) {
    toast.error(errorMessage(e))
  } finally {
    saving.value = false
  }
}
</script>
