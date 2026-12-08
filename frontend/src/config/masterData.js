// Master Data lists: shown as a tree under Master Data in the side menu (MasterNavTree).
// `look` gives display names for linked records: look.school(name), look.programme(name).
import { hhmm } from '@/utils/time'

const yesNo = (v) => (v ? 'Yes' : '')
const NONE = { label: '—', value: '' }

export const MASTER_GROUPS = [
  { group: 'Academic structure', icon: 'lucide-graduation-cap', lists: ['schools', 'programmes', 'cohorts'] },
  { group: 'Resources', icon: 'lucide-building-2', lists: ['rooms', 'faculty'] },
  { group: 'Time', icon: 'lucide-clock', lists: ['slots'] },
]

export function masterLists(look, opts) {
  return {
    schools: {
      label: 'Schools', single: 'school', icon: 'lucide-landmark', doctype: 'TT School', order: 'school_code asc',
      intro: 'Schools own programmes, cohorts and faculty. People are tagged with their schools in Settings → Roles & Permissions.',
      fields: ['school_code', 'school_name', 'disabled'],
      search: ['school_code', 'school_name'],
      columns: [
        { key: 'school_code', label: 'Code', width: 7, sticky: true, class: 'font-medium text-ink-gray-9' },
        { key: 'school_name', label: 'School name', width: 22 },
        { key: 'disabled', label: 'Disabled', width: 6, format: (r) => yesNo(r.disabled) },
      ],
      form: [
        { fieldname: 'school_code', label: 'School code', reqd: true, setOnly: true, placeholder: 'SOD', description: 'Cannot be changed later.' },
        { fieldname: 'school_name', label: 'School name', full: true, placeholder: 'School of Development' },
        { fieldname: 'disabled', label: 'Disabled', type: 'check' },
      ],
    },
    programmes: {
      label: 'Programmes', single: 'programme', icon: 'lucide-book-marked', doctype: 'TT Programme Master', order: 'program_id asc',
      intro: 'Programmes offered on this campus and the school each belongs to.',
      fields: ['program_id', 'program_name', 'school', 'level', 'disabled'],
      search: ['program_id', 'program_name'],
      columns: [
        { key: 'program_id', label: 'Programme ID', width: 9, sticky: true, class: 'font-medium text-ink-gray-9' },
        { key: 'program_name', label: 'Programme name', width: 20 },
        { key: 'school', label: 'School', width: 12, format: (r) => look.school(r.school) },
        { key: 'level', label: 'Level', width: 5 },
        { key: 'disabled', label: 'Disabled', width: 6, format: (r) => yesNo(r.disabled) },
      ],
      form: [
        { fieldname: 'program_id', label: 'Programme ID', reqd: true, setOnly: true, placeholder: 'MADEV' },
        { fieldname: 'program_name', label: 'Programme name', placeholder: 'MA Development' },
        { fieldname: 'school', label: 'School', type: 'select', options: [NONE, ...opts.schools] },
        { fieldname: 'level', label: 'Level', type: 'select', options: [NONE, 'UG', 'PG', 'Other'] },
        { fieldname: 'disabled', label: 'Disabled', type: 'check' },
      ],
    },
    cohorts: {
      label: 'Cohorts', single: 'cohort', icon: 'lucide-users', doctype: 'TT Cohort', order: 'cohort_id asc',
      intro: 'Student groups as written in the Course_Plan (required and optional cohorts). The school comes from the programme.',
      fields: ['cohort_id', 'programme', 'school', 'intake_year', 'students', 'disabled'],
      search: ['cohort_id'],
      columns: [
        { key: 'cohort_id', label: 'Cohort ID', width: 9, sticky: true, class: 'font-medium text-ink-gray-9' },
        { key: 'programme', label: 'Programme', width: 14, format: (r) => look.programme(r.programme) },
        { key: 'school', label: 'School', width: 10, format: (r) => look.school(r.school) },
        { key: 'intake_year', label: 'Intake', width: 5, align: 'right', format: (r) => r.intake_year || '' },
        { key: 'students', label: 'Students', width: 6, align: 'right', format: (r) => r.students || '' },
        { key: 'disabled', label: 'Disabled', width: 6, format: (r) => yesNo(r.disabled) },
      ],
      form: [
        { fieldname: 'cohort_id', label: 'Cohort ID', reqd: true, setOnly: true, placeholder: 'MADEV26' },
        { fieldname: 'programme', label: 'Programme', type: 'select', options: [NONE, ...opts.programmes] },
        { fieldname: 'intake_year', label: 'Intake year', type: 'int', placeholder: '2026' },
        { fieldname: 'students', label: 'Students', type: 'int' },
        { fieldname: 'disabled', label: 'Disabled', type: 'check' },
      ],
    },
    rooms: {
      label: 'Classrooms & labs', single: 'room', icon: 'lucide-door-open', doctype: 'TT Room Master', order: 'room_id asc',
      intro: 'Every room on the campus with its capacity. Upload checks compare Course_Plan capacities and buildings with this list.',
      fields: ['room_id', 'room_name', 'building', 'room_type', 'capacity', 'lab_type', 'layouts', 'disabled'],
      search: ['room_id', 'room_name', 'building', 'lab_type', 'layouts'],
      columns: [
        { key: 'room_id', label: 'Room ID', width: 8, sticky: true, class: 'font-medium text-ink-gray-9' },
        { key: 'room_name', label: 'Room name', width: 16 },
        { key: 'building', label: 'Building', width: 10 },
        { key: 'room_type', label: 'Type', width: 7 },
        { key: 'capacity', label: 'Capacity', width: 6, align: 'right' },
        { key: 'lab_type', label: 'Lab type', width: 8 },
        { key: 'layouts', label: 'Layouts', width: 10, type: 'chips' },
        { key: 'disabled', label: 'Disabled', width: 6, format: (r) => yesNo(r.disabled) },
      ],
      form: [
        { fieldname: 'room_id', label: 'Room ID', reqd: true, setOnly: true, placeholder: 'B3-1-08' },
        { fieldname: 'room_name', label: 'Room name', placeholder: 'Hampi 108' },
        { fieldname: 'building', label: 'Building' },
        { fieldname: 'room_type', label: 'Type', type: 'select', options: [{ label: 'Classroom', value: 'CLASSROOM' }, { label: 'Lab', value: 'LAB' }, { label: 'Either', value: 'EITHER' }] },
        { fieldname: 'capacity', label: 'Capacity', type: 'int' },
        { fieldname: 'lab_type', label: 'Lab type', depends: (f) => f.room_type !== 'CLASSROOM' },
        { fieldname: 'layouts', label: 'Layouts', type: 'tags', case: 'upper', options: opts.layouts },
        { fieldname: 'disabled', label: 'Disabled', type: 'check' },
      ],
    },
    faculty: {
      label: 'Faculty', single: 'faculty member', icon: 'lucide-user-round', doctype: 'TT Faculty Master', order: 'faculty_name asc',
      intro: 'All faculty on the campus. A cycle’s Faculty availability shows only those named in its Course_Plan.',
      fields: ['faculty_id', 'faculty_name', 'school', 'department', 'evening', 'disabled'],
      search: ['faculty_id', 'faculty_name', 'department'],
      columns: [
        { key: 'faculty_name', label: 'Name', width: 14, sticky: true, class: 'font-medium text-ink-gray-9' },
        { key: 'faculty_id', label: 'Email (ID)', width: 18 },
        { key: 'school', label: 'School', width: 10, format: (r) => look.school(r.school) },
        { key: 'department', label: 'Department', width: 10 },
        { key: 'evening', label: 'Evening', width: 5, format: (r) => yesNo(r.evening) },
        { key: 'disabled', label: 'Disabled', width: 6, format: (r) => yesNo(r.disabled) },
      ],
      form: [
        { fieldname: 'faculty_id', label: 'Email (faculty ID)', type: 'email', reqd: true, setOnly: true, placeholder: 'name@apu.edu.in' },
        { fieldname: 'faculty_name', label: 'Name' },
        { fieldname: 'school', label: 'School', type: 'select', options: [NONE, ...opts.schools] },
        { fieldname: 'department', label: 'Department' },
        { fieldname: 'evening', label: 'Teaches evening slots', type: 'check' },
        { fieldname: 'disabled', label: 'Disabled', type: 'check' },
      ],
    },
    slots: {
      label: 'Slots', single: 'slot', icon: 'lucide-clock-4', doctype: 'TT Time Slot', order: 'slot_index asc',
      intro: 'The campus day. New cycles start from these slots. Slot 0 is the first slot of the day.',
      fields: ['slot_index', 'label', 'start_time', 'end_time', 'regular'],
      search: ['label'],
      columns: [
        { key: 'slot_index', label: 'No.', width: 4, sticky: true, align: 'right' },
        { key: 'label', label: 'Label', width: 12, class: 'font-medium text-ink-gray-9' },
        { key: 'start_time', label: 'Starts', width: 6, format: (r) => hhmm(r.start_time) },
        { key: 'end_time', label: 'Ends', width: 6, format: (r) => hhmm(r.end_time) },
        { key: 'regular', label: 'Regular', width: 6, format: (r) => yesNo(r.regular) },
      ],
      form: [
        { fieldname: 'slot_index', label: 'Slot number', type: 'int', reqd: true },
        { fieldname: 'label', label: 'Label', placeholder: '09:00–10:30' },
        { fieldname: 'start_time', label: 'Starts', type: 'time' },
        { fieldname: 'end_time', label: 'Ends', type: 'time' },
        { fieldname: 'regular', label: 'Regular slot', type: 'check', description: 'Used for regular classes (not early, lunch or evening).' },
      ],
    },
  }
}
