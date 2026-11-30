<template>
  <section class="tt-card">
    <div class="tt-card-h">
      <div><h2>Needs attention</h2><p>From the readiness check. Fix these before generating.</p></div>
      <router-link class="tt-btn sm" :to="{ name: 'Generate', params: { plan } }">All checks</router-link>
    </div>
    <div v-if="!readiness" class="tt-rowlist">
      <div>
        <span class="tt-pill">Not run</span>
        <div class="t"><b>Readiness check not run yet</b><span>It finds data problems that would make a timetable impossible.</span></div>
        <router-link class="tt-btn sm" :to="{ name: 'Generate', params: { plan } }">Run check</router-link>
      </div>
    </div>
    <div v-else-if="readiness.top?.length" class="tt-rowlist">
      <div v-for="t in readiness.top" :key="`${t.level}-${t.code}`">
        <span class="tt-pill" :class="t.level === 'error' ? 'bad' : 'warn'">{{ t.level === 'error' ? 'Blocking' : 'Warning' }}</span>
        <div class="t"><b>{{ issueLabel(t.code) }}<template v-if="t.count > 1"> ({{ t.count }})</template></b><span>{{ t.sample }}</span></div>
        <router-link class="tt-btn sm" :to="t.route === 'MasterData' ? { name: 'MasterData' } : { name: t.route || 'Generate', params: { plan } }">Fix</router-link>
      </div>
    </div>
    <div v-else class="tt-issue ok">
      <span class="lucide-check mt-0.5 size-4 shrink-0" aria-hidden="true" />
      <span>All readiness checks pass. You can generate a timetable.</span>
    </div>
  </section>
</template>

<script setup>
import { issueLabel } from '@/utils/timetable'

defineProps({
  plan: { type: String, required: true },
  // { ok, errors, warnings, top: [{ level, code, count, sample, route }] } or null when not run
  readiness: { type: Object, default: null },
})
</script>
