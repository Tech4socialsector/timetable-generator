<template>
  <PageHead :title="`${campus} campus`" :trail="[{ label: 'Campuses', route: { name: 'Campuses' } }]" />
  <div class="tt-view">
    <div class="tt-ph">
      <div>
        <h1>{{ campus }} campus</h1>
        <p>The campus's terms (one per timetable cycle) and the Master Data they all share.</p>
      </div>
      <div class="tt-actions items-center">
        <router-link class="tt-btn" :to="{ name: 'MasterData', query: { campus } }"><span class="lucide-database size-[18px]" aria-hidden="true" /> Master Data</router-link>
        <button v-if="session.is_manager" type="button" class="tt-btn primary" @click="showNew = true"><span class="lucide-plus size-[18px]" aria-hidden="true" /> New term</button>
      </div>
    </div>

    <div v-if="masters.error" class="tt-card"><ErrorMessage :message="errorMessage(masters.error)" /></div>
    <template v-else>
      <section class="flex flex-col gap-3">
        <div class="flex items-center gap-2 border-b border-[var(--tt-line)] pb-2">
          <span class="lucide-calendar-days size-[18px] text-[var(--tt-accent)]" aria-hidden="true" />
          <h2 class="tt-heading text-[18px] font-semibold">Terms</h2>
          <span class="tt-pill tabular-nums">{{ terms.length }}</span>
        </div>
        <div v-if="!plans.data" class="tt-cols"><div v-for="n in 2" :key="n" class="h-56 animate-pulse rounded-[10px] bg-surface-gray-2" /></div>
        <div v-else-if="!terms.length" class="tt-card items-center py-8 text-center text-[var(--tt-muted)]">
          No terms on this campus yet.
          <span v-if="!masterTotal">Fill its <router-link class="text-[var(--tt-accent)] underline" :to="{ name: 'MasterData', query: { campus } }">Master Data</router-link> first, then create the first term.</span>
          <button v-if="session.is_manager" type="button" class="tt-btn primary mt-2" @click="showNew = true">Create the first term</button>
        </div>
        <div v-else class="tt-cols"><TermCard v-for="t in terms" :key="t.name" :term="t" /></div>
      </section>

      <section class="flex flex-col gap-3">
        <div class="flex items-center gap-2 border-b border-[var(--tt-line)] pb-2">
          <span class="lucide-database size-[18px] text-[var(--tt-accent)]" aria-hidden="true" />
          <h2 class="tt-heading text-[18px] font-semibold">Master Data</h2>
          <span class="text-[13px] text-[var(--tt-muted)]">Shared by every term on this campus</span>
        </div>
        <div v-if="!masters.data" class="h-24 animate-pulse rounded-[10px] bg-surface-gray-2" />
        <div v-else class="tt-tiles">
          <router-link v-for="k in LIST_KEYS" :key="k" class="tt-tile" :to="{ name: 'MasterData', params: { list: k }, query: { campus } }">
            <span>{{ LISTS[k].label }}</span><b>{{ masters.data.counts?.[k] ?? 0 }}</b>
          </router-link>
        </div>
      </section>
    </template>
  </div>
  <NewTermDialog v-model:open="showNew" :campus="campus" :terms="plans.data || []" />
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { ErrorMessage, createResource } from 'frappe-ui'
import PageHead from '@/components/PageHead.vue'
import NewTermDialog from '@/components/terms/NewTermDialog.vue'
import TermCard from '@/components/terms/TermCard.vue'
import { MASTER_GROUPS, masterLists } from '@/config/masterData'
import { session } from '@/session'
import { errorMessage } from '@/utils/api'

const props = defineProps({ campus: { type: String, required: true } })
const LISTS = masterLists({ school: () => '', programme: () => '' }, { schools: [], programmes: [], layouts: [] })
const LIST_KEYS = MASTER_GROUPS.flatMap((g) => g.lists)
const plans = createResource({ url: 'timetable_app.api.session.list_plans', auto: true, onError: () => {} })
const masters = createResource({ url: 'timetable_app.api.master_data.get_summary', method: 'GET', onError: () => {} })
watch(() => props.campus, (c) => masters.submit({ campus: c }).catch(() => {}), { immediate: true })
const terms = computed(() => (plans.data || []).filter((p) => p.campus === props.campus).sort((a, b) => String(b.start_date || '').localeCompare(String(a.start_date || ''))))
const masterTotal = computed(() => Object.values(masters.data?.counts || {}).reduce((a, b) => a + b, 0))
const showNew = ref(false)
</script>
