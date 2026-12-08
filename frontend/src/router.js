import { createRouter, createWebHistory } from 'vue-router'
import { loadSession, session } from './session'

const routes = [
  {
    // app-level pages (outside a term): campuses, a campus's terms, Master Data
    path: '/',
    component: () => import('./components/HomeLayout.vue'),
    children: [
      { path: '', name: 'Campuses', component: () => import('./pages/Campuses.vue') },
      { path: 'campuses/:campus', name: 'Campus', component: () => import('./pages/Campus.vue'), props: true },
      { path: 'master-data/:list?', name: 'MasterData', component: () => import('./pages/MasterData.vue'), props: true },
      { path: 'access', name: 'Access', component: () => import('./pages/Access.vue') },
    ],
  },
  {
    path: '/plans/:plan',
    component: () => import('./components/PlanLayout.vue'),
    props: true,
    children: [
      { path: '', name: 'Overview', component: () => import('./pages/Overview.vue') },
      { path: 'setup', name: 'PlanSetup', component: () => import('./pages/PlanSetup.vue') },
      { path: 'sections', name: 'Sections', component: () => import('./pages/Sections.vue') },
      { path: 'faculty', name: 'Faculty', component: () => import('./pages/Faculty.vue') },
      { path: 'rooms', name: 'Rooms', component: () => import('./pages/Rooms.vue') },
      { path: 'categories', name: 'Categories', component: () => import('./pages/Categories.vue') },
      { path: 'meetings', name: 'Meetings', component: () => import('./pages/Meetings.vue') },
      { path: 'changes', name: 'Changes', component: () => import('./pages/Changes.vue') },
      { path: 'import', name: 'Import', component: () => import('./pages/Import.vue') },
      { path: 'rules', name: 'Rules', component: () => import('./pages/Rules.vue') },
      { path: 'generate', name: 'Generate', component: () => import('./pages/Generate.vue') },
      { path: 'versions', name: 'Versions', component: () => import('./pages/Versions.vue') },
      { path: 'versions/:version', name: 'Review', component: () => import('./pages/Review.vue'), props: true },
      { path: 'reports', name: 'Reports', component: () => import('./pages/Reports.vue') },
      { path: 'my-timetable', name: 'MyTimetable', component: () => import('./pages/MyTimetable.vue') },
      { path: 'calendar', name: 'Calendar', component: () => import('./pages/Calendar.vue') },
      { path: 'checks', name: 'Checks', component: () => import('./pages/Checks.vue') },
      { path: 'free-slots', name: 'FreeSlots', component: () => import('./pages/FreeSlots.vue') },
      { path: 'what-if', name: 'WhatIf', component: () => import('./pages/WhatIf.vue') },
      { path: 'change-requests', name: 'ChangeRequests', component: () => import('./pages/ChangeRequests.vue') },
      { path: 'activity', name: 'Activity', component: () => import('./pages/Activity.vue') },
    ],
  },
  { path: '/:pathMatch(.*)*', name: 'NotFound', component: () => import('./pages/NotFound.vue') },
]

const router = createRouter({ history: createWebHistory('/timetable'), routes })

router.beforeEach(async () => {
  try {
    await loadSession()
  } catch {
    window.location.href = `/login?redirect-to=${encodeURIComponent(window.location.pathname)}`
    return false
  }
  if (!session.has_access) {
    window.location.href = '/app'
    return false
  }
})

// After a new build (bench build), an open tab still points at the old page files, which no longer exist, so clicking a
// menu item fails silently until a refresh. When a page's code can't be loaded, reload straight onto the page clicked.
// The session flag stops a reload loop if the file is really missing.
function reloadOnStaleBuild(error, to) {
  const stale = /dynamically imported module|Importing a module script failed|Failed to fetch|error loading dynamically|ChunkLoadError/i.test(String(error?.message || error))
  if (!stale) return false
  const key = `tt-reloaded:${to?.fullPath || ''}`
  try {
    if (sessionStorage.getItem(key)) return false
    sessionStorage.setItem(key, '1')
  } catch {
    // private mode: reload once anyway
  }
  window.location.assign(router.options.history.base + (to?.fullPath || ''))
  return true
}
router.onError((error, to) => {
  if (!reloadOnStaleBuild(error, to)) console.error(error)
})
router.afterEach((to) => {
  try {
    sessionStorage.removeItem(`tt-reloaded:${to.fullPath}`)
  } catch {
    // ignore
  }
})

export default router
