// Dates in YOUR time zone, as 'YYYY-MM-DD'. The backend stores days in this form.
// (new Date().toISOString() would give the UTC date, which is wrong late at night in India.)
export function isoDay(d = new Date()) {
  const pad = (n) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`
}

export function addDays(day, n) {
  const d = new Date(`${day}T12:00:00`)
  d.setDate(d.getDate() + n)
  return isoDay(d)
}

// Monday of the week that contains `day`.
export function weekStart(day = isoDay()) {
  const d = new Date(`${day}T12:00:00`)
  return addDays(day, -((d.getDay() + 6) % 7))
}

export function nowHHMM() {
  return new Date().toTimeString().slice(0, 5)
}

export function prettyDay(day, opts = { weekday: 'short', day: 'numeric', month: 'short' }) {
  return new Date(`${day}T12:00:00`).toLocaleDateString('en-GB', opts)
}

export const seconds = (ms) => `${(ms / 1000).toFixed(1)} s`
