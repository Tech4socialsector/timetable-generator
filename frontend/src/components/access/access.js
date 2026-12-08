// Helpers shared by the People access screens.

// MultiSelect options for schools, limited to the person's campuses (none chosen: every campus)
export function schoolOptionsFor(schools, campuses = []) {
  const limit = new Set(campuses)
  const multiCampus = new Set(schools.map((s) => s.campus)).size > 1
  return schools
    .filter((s) => !limit.size || limit.has(s.campus))
    .map((s) => ({
      label: multiCampus ? `${s.school_code} · ${s.campus}` : s.school_code,
      value: s.name,
      description: s.school_name && s.school_name !== s.school_code ? s.school_name : undefined,
    }))
}

// short label for a tagged school (its code, plus campus when there are several campuses)
export function schoolLabeller(schools) {
  const by = Object.fromEntries(schools.map((s) => [s.name, s]))
  const multiCampus = new Set(schools.map((s) => s.campus)).size > 1
  return (name) => {
    const s = by[name]
    if (!s) return name
    return multiCampus ? `${s.school_code} · ${s.campus}` : s.school_code
  }
}

// one person's state, worked out once for the table, filters and summary tiles
export function personStatus(p) {
  if (!p.enabled) return { key: 'disabled', label: 'Disabled', theme: 'gray' }
  if (p.roles.some((r) => r.school_role && !r.schools.length)) return { key: 'attention', label: 'Needs a school', theme: 'amber' }
  return { key: 'active', label: 'Active', theme: 'green' }
}

export const KIND_LABEL = { app: 'Programme office & viewers', school: 'School roles', other: 'Custom roles' }
