<template>
  <div class="flex flex-col gap-8">
    <section v-for="g in groups" :key="g.kind" class="flex flex-col gap-3">
      <div class="flex items-baseline gap-2">
        <h2 class="text-base font-semibold text-ink-gray-9">{{ g.label }}</h2>
        <span class="text-sm text-ink-gray-5">{{ g.help }}</span>
      </div>
      <div class="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
        <button v-for="r in g.items" :key="r.role" type="button"
          class="group flex flex-col gap-3 rounded-xl border border-outline-gray-2 bg-surface-base p-4 text-left transition hover:-translate-y-px hover:border-outline-gray-3 hover:shadow-md focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-4"
          @click="emit('open', r.role)">
          <div class="flex items-start gap-3">
            <div class="flex size-9 shrink-0 items-center justify-center rounded-lg bg-surface-gray-2">
              <span :class="g.icon" class="size-[18px] text-ink-gray-6" aria-hidden="true" />
            </div>
            <div class="min-w-0 flex-1">
              <div class="flex items-center gap-1.5 font-semibold text-ink-gray-9">
                <span class="truncate">{{ r.role }}</span>
                <Tooltip v-if="r.locked" text="Comes with the app"><span class="lucide-lock size-3.5 text-ink-gray-4" aria-label="Comes with the app" /></Tooltip>
              </div>
              <p class="mt-0.5 line-clamp-2 text-sm text-ink-gray-5">{{ r.description || 'Custom role for this site.' }}</p>
            </div>
          </div>
          <div class="mt-auto flex items-center gap-2 border-t border-outline-gray-1 pt-3">
            <div class="flex -space-x-1.5">
              <Avatar v-for="p in holders(r.role).slice(0, 4)" :key="p.name" :label="p.full_name || p.name" :image="p.user_image" size="sm" class="ring-2 ring-surface-base" />
            </div>
            <span class="text-sm text-ink-gray-6">{{ peopleCount(r.role) }}</span>
            <span class="ml-auto flex items-center gap-1 text-sm font-medium text-ink-gray-7 opacity-0 transition group-hover:opacity-100">
              Open <span class="lucide-arrow-right size-3.5" aria-hidden="true" />
            </span>
          </div>
        </button>
        <button v-if="g.kind === 'other' && canCreate" type="button"
          class="flex min-h-[132px] flex-col items-center justify-center gap-1.5 rounded-xl border border-dashed border-outline-gray-3 p-4 text-sm text-ink-gray-6 hover:bg-surface-gray-1"
          @click="emit('new')">
          <span class="lucide-plus size-5" aria-hidden="true" /> New custom role
        </button>
      </div>
    </section>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { Avatar, Tooltip } from 'frappe-ui'

const props = defineProps({
  roles: { type: Array, default: () => [] }, // get_roles rows
  people: { type: Array, default: () => [] }, // get_people rows, for the avatars
  canCreate: { type: Boolean, default: false }, // custom roles: System Manager only
})
const emit = defineEmits(['open', 'new'])

const GROUPS = [
  { kind: 'app', label: 'Programme office & viewers', help: 'Work across every school', icon: 'lucide-shield' },
  { kind: 'school', label: 'School roles', help: 'Programme Office (PO) or Coordinator (PC), view (RO) or edit (RW)', icon: 'lucide-school' },
  { kind: 'other', label: 'Custom roles', help: 'Created for this site', icon: 'lucide-sliders-horizontal' },
]
const groups = computed(() => GROUPS.map((g) => ({ ...g, items: props.roles.filter((r) => r.kind === g.kind) })))
const holders = (role) => props.people.filter((p) => p.roles.some((r) => r.role === role))
function peopleCount(role) {
  const n = holders(role).length
  return n ? `${n} ${n === 1 ? 'person' : 'people'}` : 'No one yet'
}
</script>
