<template>
  <section class="tt-card !gap-0 !p-0">
    <header v-if="title || $slots.actions" class="flex flex-wrap items-center gap-3 border-b border-[var(--tt-line-soft)] px-5 py-3.5">
      <div class="min-w-0">
        <h2 class="text-[16px] font-semibold text-[var(--tt-fg)]">{{ title }}</h2>
        <p v-if="description" class="mt-0.5 text-[13.5px] text-[var(--tt-muted)]">{{ description }}</p>
      </div>
      <div class="ml-auto flex items-center gap-2"><slot name="actions" /></div>
    </header>
    <div :class="flush ? '' : 'p-5'"><slot /></div>
  </section>
</template>
<script setup>
defineProps({ title: String, description: String, flush: Boolean })
</script>
