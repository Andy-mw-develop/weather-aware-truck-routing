import { HEATMAP_MODES, RISK_COLORS } from '../constants'

// Created once and reused: building a formatter is slow (toLocaleString makes
// a new one on every call), and we format hundreds of ETAs.
const DATE_TIME_FORMAT = new Intl.DateTimeFormat('en-US', {
  weekday: 'short',
  hour: 'numeric',
  minute: '2-digit',
})

/** "Tue 9:40 AM" in the browser's local time zone. */
export function formatDateTime(value) {
  return DATE_TIME_FORMAT.format(new Date(value))
}

/** 14.34 -> "14 h 20 min" */
export function formatDuration(hours) {
  const h = Math.floor(hours)
  const min = Math.round((hours - h) * 60)
  if (min === 60) return `${h + 1} h`
  return h === 0 ? `${min} min` : `${h} h ${min} min`
}

/** 795.2 -> "795 mi", 1234.5 -> "1,235 mi" */
export function formatMiles(miles) {
  return `${Math.round(miles).toLocaleString('en-US')} mi`
}

/** "Dallas, Dallas County, Texas, United States" -> "Dallas, Texas" */
export function shortPlaceName(name) {
  const parts = name.split(',').map((p) => p.trim())
  if (parts.length <= 2) return name
  const region = parts.find((p, i) => i > 0 && !/county/i.test(p)) ?? parts[1]
  return `${parts[0]}, ${region}`
}

/** Short user's time zone label, e.g. "CST" or "GMT-5". */
export function timeZoneLabel() {
  return (
    new Intl.DateTimeFormat('en-US', { timeZoneName: 'short' })
      .formatToParts(new Date())
      .find((p) => p.type === 'timeZoneName')?.value ?? 'local time'
  )
}

/** Value for <input type="datetime-local">: next full hour, local time. */
export function nextFullHourLocal() {
  const d = new Date()
  d.setHours(d.getHours() + 1, 0, 0, 0)
  const pad = (n) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:00`
}

/** Is there any of this weather worth mentioning? (more than 2% of the scale) */
export function isNoticeable(mode, value) {
  return mode === 'risk' ? value > 0 : value / HEATMAP_MODES[mode].max > 0.02
}

/**
 * Color for a heatmap value. Risk mode uses the 5 risk colors; continuous
 * modes interpolate along the mode's palette from 0 to its max.
 * Returns null for "none" in modes that draw it neutral (no rain, no snow).
 */
export function heatColor(mode, value) {
  if (mode === 'risk') return RISK_COLORS[value]
  const { max, palette, sqrt, noneIsNeutral } = HEATMAP_MODES[mode]
  if (noneIsNeutral && !isNoticeable(mode, value)) return null
  let t = Math.min(Math.max(value / max, 0), 1)
  if (sqrt) t = Math.sqrt(t) // spreads out small values: light rain gets a visible color
  const scaled = t * (palette.length - 1)
  const i = Math.min(Math.floor(scaled), palette.length - 2)
  return mixHex(palette[i], palette[i + 1], scaled - i)
}

function mixHex(a, b, t) {
  const pa = hexToRgb(a)
  const pb = hexToRgb(b)
  const mixed = pa.map((v, i) => Math.round(v + (pb[i] - v) * t))
  return `rgb(${mixed.join(',')})`
}

function hexToRgb(hex) {
  const n = parseInt(hex.slice(1), 16)
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255]
}
