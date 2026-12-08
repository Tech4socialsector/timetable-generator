<template>
  <nav class="flex h-full flex-col gap-0.5 overflow-y-auto overflow-x-hidden border-r border-[var(--tt-line)] bg-[var(--tt-surface)] px-2.5 pb-3 pt-3 text-[var(--tt-fg)] transition-[width] duration-150"
    :class="collapsed ? 'w-[68px]' : 'w-64'" aria-label="Modules">
    <template v-for="(g, gi) in groups" :key="g.group">
      <div v-if="!collapsed" class="px-2.5 pb-1.5 pt-3 text-[11px] font-semibold uppercase tracking-[.09em] text-[var(--tt-muted)]" :class="{ '!pt-1': gi === 0 }">{{ g.group }}</div>
      <hr v-else-if="gi" class="mx-2 my-2 border-[var(--tt-line-soft)]" />
      <template v-for="item in g.items" :key="item.label">
      <component :is="item.action ? 'button' : 'router-link'" v-bind="item.action ? { type: 'button' } : { to: to(item) }"
        :aria-current="isCurrent(item) ? 'page' : undefined" :title="collapsed ? item.label : undefined" :aria-label="collapsed ? item.label : undefined"
        class="relative flex min-h-10 w-full items-center gap-3 rounded-[8px] px-2.5 py-2 text-left text-[14px] text-[var(--tt-fg)] no-underline hover:bg-[var(--tt-surface-2)] aria-[current=page]:bg-[var(--tt-accent-soft)] aria-[current=page]:font-semibold aria-[current=page]:text-[var(--tt-accent)] aria-[current=page]:shadow-[inset_4px_0_0_var(--tt-brand-2)]"
        :class="{ 'justify-center !px-0': collapsed }" @click="onItem(item)">
        <span :class="item.icon" class="size-[18px] shrink-0 opacity-80" aria-hidden="true" />
        <span v-if="!collapsed" class="min-w-0 flex-1 truncate">{{ item.label }}</span>
        <template v-if="badge(item)">
          <span v-if="collapsed" class="absolute right-2 top-2 size-2 rounded-full" :class="badge(item).tone === 'bad' ? 'bg-[var(--tt-bad)]' : badge(item).tone === 'warn' ? 'bg-[var(--tt-brand-2)]' : 'bg-[var(--tt-accent)]'" aria-hidden="true" />
          <span v-else :title="badge(item).title" class="ml-auto rounded-full px-[7px] py-px text-[11.5px] font-medium tabular-nums"
            :class="{ 'bg-[var(--tt-surface-2)] text-[var(--tt-muted)]': !badge(item).tone, 'bg-[var(--tt-brand-2)] text-[var(--tt-on-brand-2)]': badge(item).tone === 'warn', 'bg-[var(--tt-bad-soft)] text-[var(--tt-bad)]': badge(item).tone === 'bad' }">
            {{ badge(item).text }}
          </span>
        </template>
      </component>
      <MasterNavTree v-if="item.route === 'MasterData' && route.name === 'MasterData' && !collapsed" />
      </template>
    </template>

    <button type="button" class="mt-auto flex min-h-10 w-full items-center gap-3 rounded-[8px] border-t border-[var(--tt-line-soft)] px-2.5 pt-3 text-[13.5px] text-[var(--tt-muted)] hover:text-[var(--tt-fg)]"
      :class="{ 'justify-center !px-0': collapsed }" :aria-label="collapsed ? 'Expand menu' : 'Collapse menu'" @click="collapsed = !collapsed">
      <span :class="collapsed ? 'lucide-chevrons-right' : 'lucide-chevrons-left'" class="size-[18px]" aria-hidden="true" />
      <span v-if="!collapsed">Collapse menu</span>
    </button>
  </nav>
</template>

<script setup>
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import MasterNavTree from '@/components/MasterNavTree.vue'
import { HOME_NAV, NAV } from '@/config/nav'
import { useOptionalPlan } from '@/composables/usePlan'
import { useSettingsDialog } from '@/composables/useSettingsDialog'
import { useNavCollapsed } from '@/composables/useNavCollapsed'
import { session } from '@/session'

const props = defineProps({ drawer: Boolean }) // the mobile drawer is never collapsed
const emit = defineEmits(['navigate'])
const stored = useNavCollapsed()
const collapsed = computed({ get: () => !props.drawer && stored.value, set: (v) => (stored.value = v) })
const plan = useOptionalPlan() // null on the plans list and Master Data
const route = useRoute()

// adminOnly items (Users & access) only for people who can manage access; the server checks again
const groups = computed(() => (plan ? NAV : HOME_NAV).map((g) => ({ ...g, items: g.items.filter((i) => !i.adminOnly || session.can_manage_access) })))
const ov = computed(() => plan?.overview.data)

function to(item) {
  // app-level pages keep the plan's campus so Master Data opens on the right one
  if (item.app) return { name: item.route, query: item.route === 'MasterData' && ov.value?.plan?.campus ? { campus: ov.value.plan.campus } : {} }
  const params = { plan: plan.name }
  return { name: item.route, params }
}

const { openSettings } = useSettingsDialog()
function onItem(item) {
  if (item.action === 'settings') openSettings()
  emit('navigate')
}

function isCurrent(item) {
  if (item.action) return false
  // a version's review grid belongs to Versions & review
  return route.name === item.route || (item.route === 'Versions' && route.name === 'Review') || (item.route === 'Campuses' && route.name === 'Campus')
}

function badge(item) {
  const o = ov.value
  if (!o) return null
  const b = o.badges || {}
  switch (item.badge) {
    case 'sections':
      return o.counts?.['TT Section'] ? { text: o.counts['TT Section'] } : null
    case 'faculty':
      return b.faculty_no_availability ? { text: b.faculty_no_availability, tone: 'warn', title: `${b.faculty_no_availability} without availability` } : null
    case 'generate':
      if (o.running) return { text: 'Running' }
      if (o.readiness?.errors) return { text: o.readiness.errors, tone: 'bad', title: `${o.readiness.errors} readiness errors` }
      if (o.readiness?.warnings) return { text: o.readiness.warnings, tone: 'warn', title: `${o.readiness.warnings} readiness warnings` }
      return null
    case 'checks':
      return b.hard_issues ? { text: b.hard_issues, tone: 'bad', title: `${b.hard_issues} hard issues` } : null
    case 'changes':
      return b.changes_pending ? { text: b.changes_pending, tone: 'warn', title: `${b.changes_pending} changes waiting for verification` } : null
    case 'requests':
      return b.requests_open ? { text: b.requests_open, tone: 'warn', title: `${b.requests_open} open change requests` } : null
    case 'versions':
      return b.submitted ? { text: b.submitted, title: `${b.submitted} waiting for approval` } : null
    default:
      return null
  }
}

</script>
