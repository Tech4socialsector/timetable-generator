<template>
  <section class="tt-card">
    <div class="tt-card-h">
      <div><h2>Semester plan progress</h2><p>{{ done }} of {{ steps.length }} steps complete. Select a step to open it.</p></div>
    </div>
    <ol class="tt-flow">
      <li v-for="(s, i) in steps" :key="s.key">
        <router-link :to="{ name: s.route, params: { plan } }" :class="{ done: s.done, current: s.current }" :aria-current="s.current ? 'step' : undefined">
          <span class="tt-flow-n"><span v-if="s.done" class="lucide-check size-3.5" aria-hidden="true" /><template v-else>{{ i + 1 }}</template></span>
          <span>{{ s.label }}</span>
        </router-link>
      </li>
    </ol>
  </section>
</template>

<script setup>
import { computed } from 'vue'

const props = defineProps({
  plan: { type: String, required: true },
  // [{ key, label, route, done, current }]
  steps: { type: Array, required: true },
})
const done = computed(() => props.steps.filter((s) => s.done).length)
</script>
