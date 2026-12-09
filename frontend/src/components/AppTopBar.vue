<template>
  <header class="z-20 flex h-14 shrink-0 items-center gap-2 border-b-[3px] border-[var(--tt-brand-2)] bg-nav px-3 text-white sm:px-4">
    <button type="button" class="grid size-9 place-items-center rounded-[7px] hover:bg-nav-hover lg:hidden" aria-label="Open menu" @click="$emit('menu')">
      <span class="lucide-menu size-5" aria-hidden="true" />
    </button>
    <router-link :to="{ name: 'Campuses' }" class="flex min-w-0 items-center gap-2.5 rounded-[7px] py-1 pr-2" :aria-label="`${appName}: campuses`">
      <span class="relative grid size-8 shrink-0 place-items-center overflow-hidden rounded-[7px] bg-white text-[var(--tt-accent)]">
        <img v-if="session.appearance?.logo" :src="session.appearance.logo" alt="" class="size-full object-contain" />
        <span v-else class="lucide-calendar-days size-[18px]" aria-hidden="true" />
        <span class="absolute right-0.5 top-0.5 size-2 rounded-full bg-[var(--tt-brand-2)] ring-2 ring-white" aria-hidden="true" />
      </span>
      <b class="tt-heading truncate text-[17px] font-semibold">{{ appName }}</b>
    </router-link>

    <template v-if="plan">
      <template v-if="planCampus">
        <span class="hidden text-white/50 sm:inline" aria-hidden="true">/</span>
        <router-link :to="{ name: 'Campus', params: { campus: planCampus } }" class="hidden rounded-[7px] px-2 py-1.5 text-[14px] text-white/90 hover:bg-nav-hover sm:block" :title="`${planCampus} campus: all its terms`">{{ planCampus }}</router-link>
      </template>
      <span class="hidden text-white/50 sm:inline" aria-hidden="true">/</span>
      <Dropdown :options="planMenu">
        <template #trigger>
          <button type="button" class="hidden min-w-0 items-center gap-1.5 rounded-[7px] px-2 py-1.5 text-[14px] text-white/90 hover:bg-nav-hover sm:flex" aria-label="Switch semester plan">
            <span class="max-w-[260px] truncate">{{ planTitle }}</span>
            <span class="lucide-chevrons-up-down size-4 text-white/70" aria-hidden="true" />
          </button>
        </template>
      </Dropdown>
    </template>

    <div class="ml-auto">
    <Dropdown :options="userMenu">
      <template #trigger>
        <button type="button" class="flex items-center gap-2 rounded-full py-1 pl-1 pr-2 hover:bg-nav-hover" :aria-label="`Account: ${session.full_name || session.user}`">
          <Avatar :label="session.full_name || session.user" :image="session.user_image" size="md" />
          <span class="hidden text-left leading-tight md:block">
            <span class="block max-w-[180px] truncate text-[13.5px] font-medium">{{ session.full_name || session.user }}</span>
            <span class="block text-[11.5px] text-white/75">{{ roleLabel }}</span>
          </span>
          <span class="lucide-chevron-down hidden size-4 text-white/70 md:block" aria-hidden="true" />
        </button>
      </template>
    </Dropdown>
    </div>
  </header>
</template>

<script setup>
import { computed } from 'vue'
import { useRouter } from 'vue-router'
import { Avatar, createResource, Dropdown, useColorScheme } from 'frappe-ui'
import { useOptionalPlan } from '@/composables/usePlan'
import { useSettingsDialog } from '@/composables/useSettingsDialog'
import { logout, session } from '@/session'

defineEmits(['menu'])
const plan = useOptionalPlan()
const router = useRouter()
const { openSettings } = useSettingsDialog()
const { resolvedColorScheme, toggleColorScheme } = useColorScheme()

const appName = computed(() => session.appearance?.app_name || 'Timetabling')
const planTitle = computed(() => plan?.overview.data?.plan?.plan_name || plan?.name)
const planCampus = computed(() => plan?.overview.data?.plan?.campus || '')

const plans = createResource({ url: 'timetable_app.api.session.list_plans', auto: true, onError: () => {} })
const planMenu = computed(() => [
  {
    group: 'Switch semester plan',
    options: [
      ...(plans.data || []).filter((p) => !planCampus.value || p.campus === planCampus.value).map((p) => ({
        label: p.plan_name,
        icon: p.name === plan?.name ? 'lucide-check' : 'lucide-calendar',
        onClick: () => router.push({ name: 'Overview', params: { plan: p.name } }),
      })),
      ...(planCampus.value ? [{ label: `All ${planCampus.value} semester plans`, icon: 'lucide-layout-grid', onClick: () => router.push({ name: 'Campus', params: { campus: planCampus.value } }) }] : []),
      { label: 'All campuses', icon: 'lucide-map-pin', onClick: () => router.push({ name: 'Campuses' }) },
    ],
  },
])

const roleLabel = computed(() => (session.is_manager ? 'Programme Office' : session.is_approver ? 'Approver' : 'Viewer'))
const userMenu = computed(() => [
  { label: 'Settings', icon: 'lucide-settings', onClick: openSettings },
  { label: resolvedColorScheme.value === 'dark' ? 'Light mode' : 'Dark mode', icon: resolvedColorScheme.value === 'dark' ? 'lucide-sun' : 'lucide-moon', onClick: toggleColorScheme },
  { label: 'Open Desk', icon: 'lucide-app-window', onClick: () => window.open('/app/tt-plan', '_blank') },
  { label: 'Log out', icon: 'lucide-log-out', onClick: logout },
])
</script>
