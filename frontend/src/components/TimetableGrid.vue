<template>
  <div class="overflow-x-auto">
    <table class="tt-grid">
      <thead>
        <tr>
          <th class="sticky left-0 z-[2] w-28"><span class="sr-only">Slot</span></th>
          <th v-for="d in days" :key="d" :class="{ 'text-[var(--tt-faint)]': !regularDays.includes(d) }">{{ DAY_LONG[d] || d }}</th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="s in SLOTS" :key="s">
          <th>
            <span class="block text-[var(--tt-fg)]">{{ slots[s]?.label || `Slot ${s}` }}</span>
            <small v-if="slots[s]?.start_time" class="tt-mono">{{ slots[s].start_time }}–{{ slots[s].end_time }}</small>
            <span v-if="slots[s] && !slots[s].regular" class="tt-pill warn mt-1 !text-[11px]">non-regular</span>
          </th>
          <td v-for="(d, di) in days" :key="d" :class="[{ off: isOff(di, s), over: dropTarget === `${di}-${s}` }, hints ? `hint-${hints[`${di}-${s}`] || 'none'}` : '']"
            :title="hints ? HINT_TEXT[hints[`${di}-${s}`] || 'none'] : undefined"
            @dragover.prevent="editable && (dropTarget = `${di}-${s}`)" @dragleave="dropTarget = null" @drop.prevent="onDrop(di, s)">
            <!-- dense mode: categories summary -->
            <div v-if="dense" class="flex flex-wrap gap-1">
              <button v-for="g in grouped(cells[di][s])" :key="g.category" type="button" class="tt-chip dense" :style="chipVars(g.category)"
                :title="`${g.category}: ${g.items.length} sessions`" @click="emit('pick-category', g.category)">
                <span class="truncate">{{ g.category }}</span> <b class="tabular-nums">{{ g.items.length }}</b>
              </button>
            </div>
            <div v-else class="flex flex-col gap-1.5">
              <button v-for="e in cells[di][s]" :key="e.name + (e.continued ? '-c' : '')" type="button" class="tt-chip"
                :class="{ hardx: issues[e.name]?.length, cont: e.continued, sel: selected === e.name }"
                :style="chipVars(e.category)" :draggable="editable && !e.continued" @dragstart="dragging = e; emit('drag-start', e)" @dragend="dragging = null; dropTarget = null; emit('drag-end')"
                :title="issues[e.name]?.length ? issues[e.name].map((i) => i.message).join('\n') : `${e.course_name}\n${e.room_name || 'No room'}`"
                @click="emit('open', e)">
                <span class="cc">
                  <span class="truncate">{{ sessionLabel(e) }}</span>
                  <span v-if="issues[e.name]?.length" class="lucide-triangle-alert ml-auto size-3.5 shrink-0" aria-label="Clash" />
                  <span v-else-if="e.is_manual" class="lucide-hand ml-auto size-3 shrink-0" aria-label="Moved by hand" />
                </span>
                <span class="cm">{{ e.course_name }}</span>
                <span class="cm">{{ e.room_name || 'No room' }}<template v-if="showFaculty"> · {{ facultyShort(e) }}</template></span>
              </button>
              <span v-if="highlightFree && !cells[di][s].length" class="m-auto pt-6 text-[12px] font-medium text-[var(--tt-accent)]">free</span>
            </div>
          </td>
        </tr>
      </tbody>
    </table>
  </div>
</template>

<script setup>
import { computed, ref } from 'vue'
import { buildCells, sessionLabel } from '@/utils/grid'
import { chipVars } from '@/utils/colors'
import { DAYS, DAY_LONG, SLOTS_PER_DAY } from '@/utils/timetable'

const props = defineProps({
  entries: { type: Array, default: () => [] },
  slots: { type: Array, default: () => [] },
  issues: { type: Object, default: () => ({}) },
  faculty: { type: Object, default: () => ({}) },
  dense: Boolean,
  editable: Boolean,
  highlightFree: Boolean,
  showFaculty: { type: Boolean, default: true },
  selected: { type: String, default: null },
  week: { type: Object, default: null }, // { days, slots_per_day, regular_days }
  // while a session is dragged: "d-s" -> ok | room | clash (where it can go), from review.move_options
  hints: { type: Object, default: null },
})
const emit = defineEmits(['open', 'drop', 'pick-category', 'drag-start', 'drag-end'])
const HINT_TEXT = { ok: 'Can go here without clashes', room: 'No clash for people, but its room is taken then; pick another room', clash: 'Would clash for its cohorts or faculty', none: 'Not possible here' }
const days = computed(() => props.week?.days || DAYS)
const spd = computed(() => props.week?.slots_per_day || SLOTS_PER_DAY)
const SLOTS = computed(() => [...Array(spd.value).keys()])
const cells = computed(() => buildCells(props.entries, days.value.length, spd.value))
const dragging = ref(null)
const dropTarget = ref(null)

const facultyShort = (e) => e.faculty_ids.map((f) => props.faculty[f] || f.split('@')[0]).join(', ')
const regularDays = computed(() => props.week?.regular_days || DAYS.slice(0, 5))
const isOff = (d, s) => (props.slots[s] && !props.slots[s].regular) || !regularDays.value.includes(days.value[d])
function grouped(list) {
  const m = {}
  for (const e of list) (m[e.category] ||= []).push(e)
  return Object.entries(m).map(([category, items]) => ({ category, items })).sort((a, b) => b.items.length - a.items.length)
}
function onDrop(d, s) {
  dropTarget.value = null
  if (props.editable && dragging.value && !(dragging.value.day_index === d && dragging.value.slot_index === s)) emit('drop', { entry: dragging.value, day_index: d, slot_index: s })
  dragging.value = null
}
</script>
