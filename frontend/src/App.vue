<template>
  <FrappeUIProvider>
    <router-view />
    <SettingsDialog />
  </FrappeUIProvider>
</template>
<script setup>
import { FrappeUIProvider } from 'frappe-ui'
import SettingsDialog from '@/components/SettingsDialog.vue'
</script>
