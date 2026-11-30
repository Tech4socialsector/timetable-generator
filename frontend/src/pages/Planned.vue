<template>
  <PageHead :title="info.title" />
  <div class="tt-page">
    <EmptyState icon="lucide-hammer" :title="`${info.title} is not built yet`" :description="info.description">
      <Button label="Back to overview" :route="{ name: 'Overview', params: { plan: plan.name } }" />
    </EmptyState>
  </div>
</template>

<script setup>
import { computed } from 'vue'
import { Button } from 'frappe-ui'
import EmptyState from '@/components/EmptyState.vue'
import PageHead from '@/components/PageHead.vue'
import { PLANNED } from '@/config/nav'
import { usePlan } from '@/composables/usePlan'

const props = defineProps({ screen: { type: String, required: true } })
const plan = usePlan()
const info = computed(() => PLANNED[props.screen] || { title: 'Not found', description: 'This screen does not exist.' })
</script>
