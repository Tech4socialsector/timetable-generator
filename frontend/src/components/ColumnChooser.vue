<template>
  <!-- which columns are shown, and which stay pinned on the left while scrolling sideways -->
  <Popover>
    <template #trigger>
      <Button icon-left="lucide-columns-3" :label="`Columns ${shown}/${total}`" />
    </template>
    <template #default="{ close }">
      <!-- never taller than the room on screen, so Done stays reachable; the list scrolls instead -->
      <div class="flex w-80 flex-col rounded-lg border border-outline-gray-2 bg-surface-base p-2 text-sm"
        style="box-shadow: 0 12px 32px rgba(15, 23, 42, 0.14); max-height: min(40rem, var(--reka-popover-content-available-height, 40rem))">
        <div class="flex shrink-0 gap-1 border-b border-outline-gray-1 pb-2">
          <Button size="sm" label="All (Excel view)" @click="emit('all')" />
          <Button v-if="hasEssential" size="sm" :label="essentialDefault ? 'Default columns' : 'Essential'" @click="emit('essential')" />
        </div>
        <!-- the viewer's pinned columns, at a glance -->
        <div class="mt-2 shrink-0 rounded-md bg-surface-gray-1 px-2 py-1.5">
          <div class="flex items-center gap-2">
            <span class="lucide-pin size-3.5 shrink-0 text-ink-gray-6" aria-hidden="true" />
            <span class="min-w-0 flex-1 text-[12px] text-ink-gray-7">
              <template v-if="pinnedLabels.length">Pinned on the left: <span class="font-medium text-ink-gray-9">{{ pinnedLabels.join(', ') }}</span></template>
              <template v-else>No columns pinned</template>
            </span>
            <Button v-if="pinsChanged" size="sm" variant="ghost" label="Reset" :tooltip="'Pin the default columns again'" @click="emit('reset-pins')" />
          </div>
          <p v-if="unfit" class="mt-1 text-[12px] text-ink-amber-7">
            {{ unfit === 1 ? '1 pinned column does' : `${unfit} pinned columns do` }} not fit on this screen, so {{ unfit === 1 ? 'it scrolls' : 'they scroll' }} with the rest. Unpin one or use a wider window.
          </p>
        </div>
        <p class="shrink-0 px-2 pt-2 text-[12px] text-ink-gray-5">Tick to show a column. Click <span class="lucide-pin inline-block size-3 align-[-1px]" aria-hidden="true" /> to keep it on the left while you scroll sideways.</p>
        <div class="tt-scroll min-h-24 flex-1 overflow-y-auto py-1">
          <template v-for="g in groups" :key="g.label">
            <div v-if="g.label" class="px-2 pb-1 pt-2 text-[11px] font-semibold uppercase tracking-[.06em] text-ink-gray-5">{{ g.label }}</div>
            <div v-for="c in g.columns" :key="c.key" class="flex items-center gap-2 rounded px-2 py-1 hover:bg-surface-gray-2">
              <label class="flex min-w-0 flex-1 cursor-pointer items-center gap-2" :class="locked(c) ? 'opacity-60' : ''">
                <input type="checkbox" class="rounded border-outline-gray-3" :checked="visible.has(c.key)" :disabled="locked(c)" @change="emit('toggle', c)" />
                <span class="flex-1 truncate text-ink-gray-8">{{ c.label }}</span>
              </label>
              <button type="button" class="grid size-6 place-items-center rounded hover:bg-surface-gray-3"
                :class="pinned.has(c.key) ? 'bg-surface-gray-3 text-ink-gray-9' : 'text-ink-gray-4 hover:text-ink-gray-7'"
                :aria-pressed="pinned.has(c.key)" :aria-label="`${pinned.has(c.key) ? 'Unpin' : 'Pin'} ${c.label}`" :title="pinned.has(c.key) ? 'Unpin' : 'Pin on the left'" @click="emit('pin', c)">
                <span class="lucide-pin size-3.5" aria-hidden="true" />
              </button>
            </div>
          </template>
        </div>
        <div class="flex shrink-0 justify-end border-t border-outline-gray-1 pt-2"><Button size="sm" variant="solid" label="Done" @click="close" /></div>
      </div>
    </template>
  </Popover>
</template>

<script setup>
import { Button, Popover } from 'frappe-ui'

defineProps({
  groups: { type: Array, default: () => [] }, // [{ label, columns: [{ key, label }] }]
  visible: { type: Set, default: () => new Set() }, // keys of the columns shown
  pinned: { type: Set, default: () => new Set() }, // keys of the pinned columns
  locked: { type: Function, default: () => false }, // column -> always shown (cannot be hidden)
  shown: { type: Number, default: 0 },
  total: { type: Number, default: 0 },
  hasEssential: Boolean,
  essentialDefault: Boolean,
  pinnedLabels: { type: Array, default: () => [] }, // labels of the pinned columns, in table order
  unfit: { type: Number, default: 0 }, // pinned columns that do not fit and scroll with the rest
  pinsChanged: Boolean, // the viewer changed the page's default pins
})
const emit = defineEmits(['toggle', 'pin', 'reset-pins', 'all', 'essential'])
</script>
