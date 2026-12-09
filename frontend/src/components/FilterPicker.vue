<template>
  <!-- which columns get a filter dropdown in the table's toolbar -->
  <Popover>
    <template #trigger>
      <Button variant="ghost" icon-left="lucide-list-plus" :label="chosen.size ? `Filters (${chosen.size})` : 'Add filter'" />
    </template>
    <template #default="{ close }">
      <div class="w-64 rounded-lg border border-outline-gray-2 bg-surface-base p-2 text-sm" style="box-shadow: 0 12px 32px rgba(15, 23, 42, 0.14)">
        <div class="px-2 pb-1 pt-1 text-[11px] font-semibold uppercase tracking-[.06em] text-ink-gray-5">Show a filter for</div>
        <div class="tt-scroll max-h-72 overflow-y-auto py-1">
          <label v-for="c in columns" :key="c.key" class="flex cursor-pointer items-center gap-2 rounded px-2 py-1.5 hover:bg-surface-gray-2">
            <input type="checkbox" class="rounded border-outline-gray-3" :checked="chosen.has(c.key)" @change="emit('toggle', c)" />
            <span class="flex-1 truncate text-ink-gray-8">{{ c.label }}</span>
          </label>
        </div>
        <div class="flex justify-end border-t border-outline-gray-1 pt-2"><Button size="sm" variant="solid" label="Done" @click="close" /></div>
      </div>
    </template>
  </Popover>
</template>

<script setup>
import { Button, Popover } from 'frappe-ui'

defineProps({
  columns: { type: Array, default: () => [] }, // [{ key, label }] that can get a filter
  chosen: { type: Set, default: () => new Set() }, // keys of the columns that have one
})
const emit = defineEmits(['toggle'])
</script>
