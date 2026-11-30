<template>
  <div class="mb-1 ml-[21px] flex flex-col border-l border-[var(--tt-line)] pl-2" aria-label="Master Data lists">
    <template v-for="g in MASTER_GROUPS" :key="g.group">
      <button type="button" class="flex min-h-8 items-center gap-1.5 rounded-[6px] px-2 text-left text-[11px] font-semibold uppercase tracking-[.08em] text-[var(--tt-muted)] hover:text-[var(--tt-fg)]"
        :aria-expanded="!closed.has(g.group)" @click="toggle(g.group)">
        <span :class="closed.has(g.group) ? 'lucide-chevron-right' : 'lucide-chevron-down'" class="size-3.5" aria-hidden="true" />
        {{ g.group }}
      </button>
      <template v-if="!closed.has(g.group)">
        <router-link v-for="k in g.lists" :key="k" :to="{ name: 'MasterData', params: { list: k }, query: campus ? { campus } : {} }"
          :aria-current="k === active ? 'page' : undefined"
          class="flex min-h-9 items-center gap-2.5 rounded-[7px] px-2.5 py-1.5 text-[13.5px] text-[var(--tt-fg)] no-underline hover:bg-[var(--tt-surface-2)] aria-[current=page]:bg-[var(--tt-accent-soft)] aria-[current=page]:font-semibold aria-[current=page]:text-[var(--tt-accent)]">
          <span :class="LISTS[k].icon" class="size-4 shrink-0 opacity-80" aria-hidden="true" />
          <span class="min-w-0 flex-1 truncate">{{ LISTS[k].label }}</span>
          <span class="rounded-full bg-[var(--tt-surface-2)] px-[7px] py-px text-[11.5px] tabular-nums text-[var(--tt-muted)]">{{ summary.data?.counts?.[k] ?? '–' }}</span>
        </router-link>
      </template>
    </template>
  </div>
</template>

<script setup>
import { computed, reactive } from 'vue'
import { useRoute } from 'vue-router'
import { MASTER_GROUPS, masterLists } from '@/config/masterData'
import { useMasterSummary } from '@/composables/useMasterSummary'

// The Master Data lists as a tree under the side menu's Master Data item (APU workflow: one menu item, tree of lists).
const route = useRoute()
const { summary } = useMasterSummary()
const LISTS = masterLists({ school: () => '', programme: () => '' }, { schools: [], programmes: [], layouts: [] })
const active = computed(() => (LISTS[route.params.list] ? route.params.list : 'schools'))
const campus = computed(() => route.query.campus || summary.data?.campuses?.[0] || '')
const closed = reactive(new Set())
const toggle = (g) => (closed.has(g) ? closed.delete(g) : closed.add(g))
</script>
