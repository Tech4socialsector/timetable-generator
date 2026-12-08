<template>
  <PageHead title="Activity &amp; messages" />
  <div class="tt-view">
    <div class="tt-ph">
      <div>
        <h1>Activity &amp; messages</h1>
        <p>Every change made in this cycle, who made it, and the emails sent about the semester plan and its timetables.</p>
      </div>
    </div>
    <div class="flex flex-wrap items-center gap-3">
      <div class="tt-seg" role="group" aria-label="Show">
        <button type="button" :aria-pressed="tab === 'activity'" @click="tab = 'activity'">Activity</button>
        <button type="button" :aria-pressed="tab === 'audit'" @click="tab = 'audit'">Audit log</button>
        <button type="button" :aria-pressed="tab === 'messages'" @click="tab = 'messages'">Messages{{ res.data ? ` (${res.data.messages.length})` : '' }}</button>
      </div>
      <TextInput v-if="tab === 'activity'" v-model="q" type="search" placeholder="Search activity" class="w-60" />
    </div>

    <!-- every recorded change to the cycle's data: what changed (before -> after), when and by whom (APU workflow) -->
    <template v-if="tab === 'audit'">
      <ErrorMessage v-if="audit.error" :message="errorMessage(audit.error)" />
      <DataTable v-else table-key="audit-log" row-key="id" :columns="AUDIT_COLUMNS" :rows="audit.data || []" :loading="audit.loading"
        :search-keys="['record', 'kind', 'user_name', 'summary']" search-placeholder="Search record, person or change" />
    </template>
    <ErrorMessage v-else-if="res.error" :message="errorMessage(res.error)" />
    <template v-else-if="res.data">
      <template v-if="tab === 'activity'">
        <div v-if="kinds.length > 1" class="flex flex-wrap gap-1.5">
          <button type="button" class="tt-fchip" :aria-pressed="!kind" @click="kind = null">All<span class="n">{{ res.data.items.length }}</span></button>
          <button v-for="k in kinds" :key="k.kind" type="button" class="tt-fchip" :aria-pressed="kind === k.kind" @click="kind = k.kind">{{ k.kind }}<span class="n">{{ k.n }}</span></button>
        </div>
        <section class="tt-card">
          <p v-if="!items.length" class="text-[13.5px] text-[var(--tt-muted)]">Nothing here yet.</p>
          <div v-else class="tt-rowlist">
            <div v-for="(i, n) in items.slice(0, limit)" :key="n">
              <span class="grid size-8 shrink-0 place-items-center rounded-full bg-[var(--tt-accent-soft)] text-[var(--tt-accent-strong)]"><span :class="i.icon" class="size-4" aria-hidden="true" /></span>
              <div class="t"><b>{{ i.text }}</b><span>{{ i.user_name }} · {{ timeAgo(i.at) }} · {{ i.kind }}</span></div>
            </div>
          </div>
          <button v-if="items.length > limit" type="button" class="tt-btn sm self-center" @click="limit += 50">Show more</button>
        </section>
      </template>
      <section v-else class="tt-card">
        <p v-if="!res.data.messages.length" class="text-[13.5px] text-[var(--tt-muted)]">No emails have been sent about this semester plan or its timetables.</p>
        <div v-else class="tt-tbl-wrap">
          <table class="tt-tbl">
            <thead><tr><th>Subject</th><th>To</th><th>Sent</th><th>Status</th></tr></thead>
            <tbody>
              <tr v-for="(m, n) in res.data.messages" :key="n">
                <td class="font-medium">{{ m.subject }}</td><td class="text-[var(--tt-muted)]">{{ m.recipients }}</td>
                <td class="tabular-nums">{{ formatDateTime(m.communication_date) }}</td><td><span class="tt-pill">{{ m.delivery_status || m.sent_or_received }}</span></td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>
    </template>
    <div v-else class="h-60 animate-pulse rounded-[10px] bg-surface-gray-2" />
  </div>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { ErrorMessage, TextInput, createResource } from 'frappe-ui'
import DataTable from '@/components/DataTable.vue'
import PageHead from '@/components/PageHead.vue'
import { usePlan } from '@/composables/usePlan'
import { errorMessage } from '@/utils/api'
import { formatDateTime, timeAgo } from '@/utils/time'

const plan = usePlan()
const res = createResource({ url: 'timetable_app.api.activity.get_activity', method: 'GET', params: { plan: plan.name, limit: 300 }, auto: true, onError: () => {} })
const tab = ref('activity')
const auditRes = createResource({ url: 'timetable_app.api.activity.get_audit_log', method: 'GET', params: { plan: plan.name } })
// loaded when the tab is first opened
watch(tab, (t) => t === 'audit' && !auditRes.data && !auditRes.loading && auditRes.fetch())
const audit = computed(() => {
  const data = auditRes.data?.map((r) => ({ ...r, summary: r.changes.map((c) => `${c.field}: ${c.before || '(blank)'} → ${c.after || '(blank)'}`).join('; ') }))
  return { data, loading: auditRes.loading, error: auditRes.error }
})
const AUDIT_COLUMNS = [
  { key: 'at', label: 'When', width: 11, format: (r) => formatDateTime(r.at) },
  { key: 'user_name', label: 'Who', width: 11 },
  { key: 'kind', label: 'Type', width: 8 },
  { key: 'record', label: 'Record', width: 12, class: 'font-medium text-ink-gray-9' },
  { key: 'action', label: 'Action', width: 7 },
  { key: 'summary', label: 'What changed (before → after)', width: 34 },
]
const q = ref('')
const kind = ref(null)
const limit = ref(50)
const kinds = computed(() => {
  const c = {}
  for (const i of res.data?.items || []) c[i.kind] = (c[i.kind] || 0) + 1
  return Object.entries(c).map(([k, n]) => ({ kind: k, n })).sort((a, b) => b.n - a.n)
})
const items = computed(() => (res.data?.items || []).filter((i) => (!kind.value || i.kind === kind.value) && (!q.value || `${i.text} ${i.user_name}`.toLowerCase().includes(q.value.toLowerCase()))))
</script>
