<template>
  <p v-if="count" class="tt-issue soft mb-4">
    <span class="lucide-badge-check mt-0.5 size-4 shrink-0" aria-hidden="true" />
    <span class="flex-1">{{ count }} {{ count === 1 ? 'record here has a change' : 'records here have changes' }} waiting for verification (tagged Pending).</span>
    <router-link class="tt-btn sm" :to="{ name: 'Changes', params: { plan: plan.name } }">Changes to verify</router-link>
  </p>
</template>

<script setup>
import { usePlan } from '@/composables/usePlan'

defineProps({ count: { type: Number, default: 0 } })
const plan = usePlan()
</script>
