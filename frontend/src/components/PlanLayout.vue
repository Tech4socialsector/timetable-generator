<template>
  <AppShell>
    <div v-if="planCtx.overview.error" class="p-8">
      <Alert theme="red" title="Could not open this semester plan" :description="errorMessage(planCtx.overview.error)">
        <template #actions><Button label="All campuses" :route="{ name: 'Campuses' }" /></template>
      </Alert>
    </div>
    <div v-else class="min-h-full bg-[var(--tt-bg)]">
      <p v-if="planCtx.overview.data?.plan?.frozen" class="tt-issue soft !rounded-none border-b border-[var(--tt-line)] px-6" role="status">
        <span class="lucide-snowflake mt-0.5 size-4 shrink-0" aria-hidden="true" />
        <span>This cycle is <b>frozen</b>: its data can't be changed. The programme office can unfreeze it on <router-link :to="{ name: 'Changes', params: { plan } }" class="underline">Changes to verify</router-link>.</span>
      </p>
      <p v-if="session.school_access" class="tt-notice !rounded-none border-b border-[var(--tt-line)] px-6" role="status">
        <span class="ic lucide-school size-4 shrink-0" aria-hidden="true" />
        <span v-if="session.school_access.edit.length">You can view every school and change records of <b>{{ session.school_access.edit.join(', ') }}</b> only.</span>
        <span v-else>You can view every school. You can't change records: no school is tagged to a read-write role of yours.</span>
      </p>
      <router-view :key="$route.params.version || 'page'" />
    </div>
  </AppShell>
</template>

<script setup>
import { toRef, watch } from 'vue'
import { Alert, Button } from 'frappe-ui'
import AppShell from '@/components/AppShell.vue'
import { providePlan } from '@/composables/usePlan'
import { session } from '@/session'
import { errorMessage } from '@/utils/api'

const props = defineProps({ plan: { type: String, required: true } })

const planCtx = providePlan(toRef(props, 'plan'))
watch(() => props.plan, () => planCtx.reload(), { immediate: true })
</script>
