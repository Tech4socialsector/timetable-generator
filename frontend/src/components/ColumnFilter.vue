<template>
  <Popover>
    <template #trigger>
      <button type="button" class="grid size-5 shrink-0 place-items-center rounded hover:bg-surface-gray-3"
        :class="active ? 'text-ink-gray-9' : 'text-ink-gray-4'" :aria-label="`Filter ${label}`" :title="`Filter ${label}`">
        <span :class="active ? 'lucide-filter' : 'lucide-list-filter'" class="size-3.5" aria-hidden="true" />
        <span v-if="active" class="sr-only">(filtered)</span>
      </button>
    </template>
    <template #default="{ close }">
      <div class="flex w-64 flex-col gap-2 rounded-lg border border-outline-gray-2 bg-surface-base p-2 text-sm font-normal normal-case tracking-normal text-ink-gray-8" style="box-shadow: 0 12px 32px rgba(15, 23, 42, 0.14)" @click.stop>
        <Button size="sm" variant="ghost" icon-left="lucide-pin" class="w-full !justify-start" :label="pinned ? 'Unpin column' : 'Pin on the left'" @click="pin(close)" />
        <TextInput v-model="text" type="search" :placeholder="`${label} contains…`" :aria-label="`${label} contains`" />
        <template v-if="values">
          <TextInput v-if="values.length > 8" v-model="find" type="search" placeholder="Find a value" aria-label="Find a value" />
          <div class="tt-scroll max-h-56 overflow-y-auto">
            <label v-for="v in shown" :key="v" class="flex cursor-pointer items-center gap-2 rounded px-1.5 py-1 hover:bg-surface-gray-2">
              <input type="checkbox" class="rounded border-outline-gray-3" :checked="picked.includes(v)" @change="togglePick(v)" />
              <span class="truncate">{{ v === '' ? '(blank)' : v }}</span>
            </label>
            <p v-if="!shown.length" class="px-1.5 py-2 text-ink-gray-5">No values match.</p>
          </div>
        </template>
        <div class="flex justify-between gap-2 border-t border-outline-gray-1 pt-2">
          <Button size="sm" variant="ghost" label="Clear" @click="apply(close, true)" />
          <Button size="sm" variant="solid" label="Apply" @click="apply(close)" />
        </div>
      </div>
    </template>
  </Popover>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { Button, Popover, TextInput } from 'frappe-ui'

const props = defineProps({
  label: { type: String, required: true },
  values: { type: Array, default: null }, // the column's distinct values; null when there are too many to list
  modelValue: { type: Object, default: null }, // { text, values: [] } or null
  pinned: Boolean, // the column is pinned on the left
})
const emit = defineEmits(['update:modelValue', 'pin'])
function pin(close) {
  emit('pin')
  close()
}

const text = ref('')
const picked = ref([])
const find = ref('')
watch(() => props.modelValue, (v) => {
  text.value = v?.text || ''
  picked.value = [...(v?.values || [])]
}, { immediate: true })
const active = computed(() => !!(props.modelValue?.text || props.modelValue?.values?.length))
const shown = computed(() => (props.values || []).filter((v) => !find.value || v.toLowerCase().includes(find.value.toLowerCase())))
const togglePick = (v) => (picked.value = picked.value.includes(v) ? picked.value.filter((x) => x !== v) : [...picked.value, v])
function apply(close, clear = false) {
  if (clear) {
    text.value = ''
    picked.value = []
  }
  emit('update:modelValue', text.value || picked.value.length ? { text: text.value.trim(), values: picked.value } : null)
  close()
}
</script>
