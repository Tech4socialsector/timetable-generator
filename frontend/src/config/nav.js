// Side menu, in the same groups and order as the prototype.
// `planned` screens are not built yet; they open the Planned page.
export const NAV = [
  {
    group: 'Workspace',
    items: [
      { label: 'Overview', icon: 'lucide-house', route: 'Overview' },
      { label: 'My timetable', icon: 'lucide-user', route: 'Planned', screen: 'my-timetable' },
    ],
  },
  {
    group: 'Setup & data',
    items: [
      { label: 'Master Data', icon: 'lucide-database', route: 'MasterData', app: true },
      { label: 'Term setup', icon: 'lucide-calendar', route: 'PlanSetup' },
      { label: 'Term calendar', icon: 'lucide-clock', route: 'Planned', screen: 'calendar' },
      { label: 'Course list', icon: 'lucide-book-open', route: 'Sections', badge: 'sections' },
      { label: 'Meetings', icon: 'lucide-users', route: 'Meetings' },
      { label: 'Faculty availability', icon: 'lucide-user-round', route: 'Faculty', badge: 'faculty' },
      { label: 'Classrooms & labs', icon: 'lucide-door-open', route: 'Rooms' },
      { label: 'Course categories', icon: 'lucide-tag', route: 'Categories' },
      { label: 'Bulk upload', icon: 'lucide-upload', route: 'Import' },
      { label: 'Changes to verify', icon: 'lucide-badge-check', route: 'Changes', badge: 'changes' },
    ],
  },
  {
    group: 'Scheduling',
    items: [
      { label: 'Rules & preferences', icon: 'lucide-sliders-horizontal', route: 'Rules' },
      { label: 'Check & generate', icon: 'lucide-play', route: 'Generate', badge: 'generate' },
      { label: 'Review & adjust', icon: 'lucide-grid-3x3', route: 'Review', badge: null },
      { label: 'Timetable checks', icon: 'lucide-check', route: 'Planned', screen: 'checks', badge: 'checks' },
      { label: 'What-if', icon: 'lucide-flask-conical', route: 'Planned', screen: 'what-if' },
      { label: 'Change requests', icon: 'lucide-move', route: 'Planned', screen: 'changes' },
      { label: 'Versions & approval', icon: 'lucide-layers', route: 'Versions', badge: 'versions' },
      { label: 'Reports & exports', icon: 'lucide-file-text', route: 'Reports' },
    ],
  },
  {
    group: 'Admin',
    items: [
      { label: 'Activity & messages', icon: 'lucide-bell', route: 'Planned', screen: 'activity' },
      { label: 'Settings', icon: 'lucide-settings', action: 'settings' },
    ],
  },
]

// What each planned screen will do (from the prototype), shown on the Planned page.
export const PLANNED = {
  'my-timetable': { title: 'My timetable', description: 'The weekly view students and faculty see, with holidays, meetings and a calendar (.ics) export.' },
  calendar: { title: 'Term calendar', description: 'Holidays, one-off room bookings, teaching days by weekday and contact hours per course.' },
  checks: { title: 'Timetable checks', description: 'Hard and soft issues on a version, a day × slot heatmap and why sessions were left unplaced.' },
  'what-if': { title: 'What-if', description: 'Try a change and see its effect before making it. Nothing is saved unless you apply it.' },
  changes: { title: 'Change requests', description: 'Requests to move a class after the timetable is published, re-checked before they are applied.' },
  activity: { title: 'Activity & messages', description: 'Every change made this term, who made it, and the messages that went out.' },
}

// Side menu outside a plan (plans list, Master Data)
export const HOME_NAV = [
  { group: 'Workspace', items: [{ label: 'All plans', icon: 'lucide-layout-grid', route: 'Plans', app: true }] },
  { group: 'Setup & data', items: [{ label: 'Master Data', icon: 'lucide-database', route: 'MasterData', app: true }] },
  { group: 'Admin', items: [{ label: 'Settings', icon: 'lucide-settings', action: 'settings' }] },
]

export const PAGE_TITLES = Object.fromEntries(
  NAV.flatMap((g) => g.items).filter((i) => !i.screen && !i.app && !i.action).map((i) => [i.route, i.label]),
)
