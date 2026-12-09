<template>
  <PageHead title="Semester calendar">
    <Select v-if="options.length" v-model="version" class="w-64" :options="options" aria-label="Timetable version" />
  </PageHead>
  <div class="tt-view">
    <div class="tt-ph">
      <div>
        <h1>Semester calendar</h1>
        <p>Holidays, one-off room bookings, how many teaching days each weekday gets, and the contact hours each course adds up to.</p>
      </div>
      <div v-if="canEdit" class="tt-actions">
        <button type="button" class="tt-btn" @click="editHoliday(null)"><span class="lucide-calendar-x size-[18px]" aria-hidden="true" /> Add holiday</button>
        <button type="button" class="tt-btn primary" @click="editBooking(null)"><span class="lucide-door-open size-[18px]" aria-hidden="true" /> Book a room</button>
      </div>
    </div>

    <ErrorMessage v-if="cal.error" :message="errorMessage(cal.error)" />
    <template v-else-if="c">
      <p v-for="n in c.notes" :key="n" class="tt-issue soft"><span class="lucide-info mt-0.5 size-4 shrink-0" aria-hidden="true" />{{ n }}</p>
      <div class="tt-tiles">
        <div class="tt-tile"><span>Cycle</span><b class="!text-[18px]">{{ c.start_date ? `${fmt(c.start_date)} – ${fmt(c.end_date)}` : 'Dates not set' }}</b></div>
        <div class="tt-tile"><span>Teaching days</span><b>{{ totalDays }}</b><small>after holidays</small></div>
        <div class="tt-tile"><span>Holidays</span><b>{{ c.holidays.length }}</b><small>{{ lostDays }} on teaching days</small></div>
        <div class="tt-tile" :class="{ '!border-[var(--tt-bad)]': clashing }"><span>Room bookings</span><b>{{ c.bookings.length }}</b><small :class="{ warn: clashing }">{{ clashing ? `${clashing} clash with classes` : 'No clashes with classes' }}</small></div>
      </div>

      <div class="tt-cols">
        <section class="tt-card">
          <div class="tt-card-h"><div><h2>Teaching days by weekday</h2><p>Dates in the cycle on each teaching day, less holidays.</p></div></div>
          <p v-if="!c.teaching_days.length" class="text-[13.5px] text-[var(--tt-muted)]">Set the cycle dates in Semester plan setup.</p>
          <div v-for="d in c.teaching_days" :key="d.day" class="tt-ubar">
            <span class="font-medium">{{ d.day }}</span>
            <div class="tt-bar"><i :style="{ width: `${(100 * d.count) / maxDays}%` }" /></div>
            <span class="text-right tabular-nums">{{ d.count }}<template v-if="d.holidays"> <small class="text-[var(--tt-warn)]">−{{ d.holidays }}</small></template></span>
          </div>
        </section>

        <section class="tt-card">
          <div class="tt-card-h"><div><h2>Holidays</h2><p>No classes on these dates; calendar exports leave them out.</p></div></div>
          <p v-if="!c.holidays.length" class="text-[13.5px] text-[var(--tt-muted)]">No holidays yet.</p>
          <div v-else class="tt-rowlist">
            <div v-for="h in holidays.data || []" :key="h.name">
              <span class="lucide-calendar-x mt-0.5 size-4 shrink-0 text-[var(--tt-warn)]" aria-hidden="true" />
              <div class="t"><b>{{ h.description }}</b><span>{{ fmt(h.holiday_date, true) }}</span></div>
              <button v-if="canEdit" type="button" class="tt-btn sm" @click="editHoliday(h)">Edit</button>
            </div>
          </div>
        </section>
      </div>

      <section class="tt-card">
        <div class="tt-card-h"><div><h2>Room bookings</h2><p>One-off uses of a room, e.g. exams or events. A clash means a class is timetabled in that room then; move the class or pick another room.
            The solver plans a repeating week, so it can't avoid single dates. A room that is unavailable every week is blocked in
            <router-link class="text-[var(--tt-accent)] underline" :to="{ name: 'Rooms', params: { plan: plan.name } }">Classrooms &amp; labs</router-link>.</p></div></div>
        <p v-if="!c.bookings.length" class="text-[13.5px] text-[var(--tt-muted)]">No bookings yet.</p>
        <div v-else class="tt-tbl-wrap">
          <table class="tt-tbl">
            <thead><tr><th>Date</th><th>Slot</th><th>Room</th><th>Title</th><th>Classes then</th><th><span class="sr-only">Edit</span></th></tr></thead>
            <tbody>
              <tr v-for="b in c.bookings" :key="b.name">
                <td class="tabular-nums">{{ fmt(b.booking_date, true) }}</td><td>{{ slotLabel(b.slot_index) }}</td><td>{{ b.room_id }}</td><td class="font-medium">{{ b.title }}</td>
                <td><span v-for="x in b.clashes || []" :key="x" class="tt-pill bad mb-1 mr-1">{{ x }}</span><span v-if="!(b.clashes || []).length" class="text-[var(--tt-muted)]">—</span></td>
                <td class="text-right"><button v-if="canEdit" type="button" class="tt-btn sm" @click="editBooking(b)">Edit</button></td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <section class="tt-card">
        <div class="tt-card-h">
          <div><h2>Contact hours per course</h2><p>Hours a week in the timetable, times the teaching days in the course's term, or the whole semester (holidays left out).</p></div>
          <TextInput v-model="q" type="search" placeholder="Search course" class="w-56" />
        </div>
        <p v-if="!c.courses.length" class="text-[13.5px] text-[var(--tt-muted)]">No timetable to count yet.</p>
        <div v-else class="tt-tbl-wrap max-h-[28rem] overflow-y-auto">
          <table class="tt-tbl">
            <thead class="sticky top-0"><tr><th>Course</th><th>Term</th><th class="num">Sessions / week</th><th class="num">Hours / week</th><th class="num">Classes</th><th class="num">Contact hours</th></tr></thead>
            <tbody>
              <tr v-for="r in courses" :key="r.section_key">
                <td><b>{{ r.course_code }}</b> <span class="text-[var(--tt-muted)]">{{ r.course_name }}</span></td><td>{{ r.term_id }}</td>
                <td class="num">{{ r.sessions }}</td><td class="num">{{ r.weekly_hours }}</td><td class="num">{{ r.meetings }}</td><td class="num font-semibold">{{ r.total_hours }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>
    </template>
    <div v-else class="h-60 animate-pulse rounded-[10px] bg-surface-gray-2" />
  </div>

  <RecordDialog v-model:open="holidayOpen" doctype="TT Holiday" label="holiday" :plan="plan.name" :record="holiday" :wide="false" size="md"
    :fields="[{ fieldname: 'holiday_date', label: 'Date', type: 'date', reqd: true }, { fieldname: 'description', label: 'Description', placeholder: 'e.g. Republic Day' }]"
    @saved="reload" @deleted="reload" />
  <RecordDialog v-model:open="bookingOpen" doctype="TT Room Booking" label="room booking" :plan="plan.name" :record="booking" :wide="false" size="md"
    :fields="bookingFields" @saved="reload" @deleted="reload" />
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { ErrorMessage, Select, TextInput, createListResource, createResource } from 'frappe-ui'
import PageHead from '@/components/PageHead.vue'
import RecordDialog from '@/components/RecordDialog.vue'
import { useEditing } from '@/composables/useEditing'
import { usePlan } from '@/composables/usePlan'
import { useVersionChoice } from '@/composables/useVersionChoice'
import { errorMessage } from '@/utils/api'

const plan = usePlan()
const { canEdit } = useEditing('TT Holiday')
const { version, options } = useVersionChoice()
const cal = createResource({ url: 'timetable_app.api.calendar.get_calendar', method: 'GET', onError: () => {} })
const holidays = createListResource({ doctype: 'TT Holiday', fields: ['name', 'holiday_date', 'description'], filters: { plan: plan.name }, orderBy: 'holiday_date asc', pageLength: 500, auto: true, onError: () => {} })
const rooms = createListResource({ doctype: 'TT Room', fields: ['room_id', 'room_name'], filters: { plan: plan.name }, orderBy: 'room_id asc', pageLength: 2000, auto: true, onError: () => {} })
// GET sends a missing value as the text 'undefined', so the version goes only when one is chosen
const load = () => cal.submit(version.value ? { plan: plan.name, version: version.value } : { plan: plan.name }).catch(() => {})
watch(version, load, { immediate: true })
const c = computed(() => cal.data)
function reload() {
  load()
  holidays.reload()
}

const fmt = (d, long = false) => (d ? new Date(`${d}T00:00`).toLocaleDateString(undefined, long ? { weekday: 'short', day: 'numeric', month: 'short', year: 'numeric' } : { day: 'numeric', month: 'short', year: 'numeric' }) : '')
const slotLabel = (i) => plan.overview.data?.slots?.[i]?.label || `Slot ${i}`
const totalDays = computed(() => (c.value?.teaching_days || []).reduce((n, d) => n + d.count, 0))
const lostDays = computed(() => (c.value?.teaching_days || []).reduce((n, d) => n + d.holidays, 0))
const maxDays = computed(() => Math.max(1, ...(c.value?.teaching_days || []).map((d) => d.count)))
const clashing = computed(() => (c.value?.bookings || []).filter((b) => b.clashes?.length).length)
const q = ref('')
const courses = computed(() => (c.value?.courses || []).filter((r) => !q.value || `${r.course_code} ${r.course_name}`.toLowerCase().includes(q.value.toLowerCase())))

const holidayOpen = ref(false)
const holiday = ref(null)
const bookingOpen = ref(false)
const booking = ref(null)
const editHoliday = (h) => ((holiday.value = h), (holidayOpen.value = true))
const editBooking = (b) => ((booking.value = b), (bookingOpen.value = true))
const bookingFields = computed(() => [
  { fieldname: 'title', label: 'Title', reqd: true, placeholder: 'e.g. Mid-term exam' },
  { fieldname: 'booking_date', label: 'Date', type: 'date', reqd: true },
  { fieldname: 'slot_index', label: 'Slot', type: 'select', reqd: true, options: (plan.overview.data?.slots || []).map((s, i) => ({ label: s.label, value: i })) },
  { fieldname: 'room_id', label: 'Room', type: 'select', reqd: true, options: (rooms.data || []).map((r) => ({ label: r.room_name ? `${r.room_id} · ${r.room_name}` : r.room_id, value: r.room_id })) },
])
</script>
