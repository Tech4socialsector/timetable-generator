<template>
  <div class="flex h-full flex-col">
    <AppTopBar @menu="navOpen = true" />
    <div class="min-h-0 flex-1">
      <DesktopShell>
        <template #sidebar>
          <!-- side menu on desktop; slide-in drawer below 1024px -->
          <div class="hidden h-full shrink-0 lg:block"><AppNav /></div>
        </template>
        <div v-if="navOpen" class="fixed inset-0 z-40 lg:hidden">
          <div class="absolute inset-0 bg-black/45" aria-hidden="true" @click="navOpen = false" />
          <div class="relative h-full w-[280px] shadow-xl"><AppNav drawer @navigate="navOpen = false" /></div>
        </div>
        <slot />
      </DesktopShell>
    </div>
  </div>
</template>

<script setup>
// The app frame: brand top bar, light side menu, page area. Used by the plan and app-level layouts.
import { ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { DesktopShell } from 'frappe-ui'
import AppNav from '@/components/AppNav.vue'
import AppTopBar from '@/components/AppTopBar.vue'

const route = useRoute()
const navOpen = ref(false)
watch(() => route.fullPath, () => (navOpen.value = false))
</script>
