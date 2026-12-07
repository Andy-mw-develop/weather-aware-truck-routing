import { HEATMAP_HOURS } from '../constants'

const HOUR_MS = 3600 * 1000

/** Absolute time shown by the heatmap slider at `hour`. */
export function sliderTime(startTime, hour) {
  return new Date(new Date(startTime).getTime() + hour * HOUR_MS)
}

/** Slider position for the departure time (so the map opens "at departure"). */
export function departureHour(startTime, departureTime) {
  const hours = Math.round((new Date(departureTime) - new Date(startTime)) / HOUR_MS)
  return Math.min(Math.max(hours, 0), HEATMAP_HOURS)
}

/**
 * Where is the truck at `time`, according to the checkpoint ETAs?
 * Interpolates between the two checkpoints around `time`, then snaps to the
 * nearest point of the drawn route so the marker always sits on the road.
 * Returns { status: 'waiting' | 'driving' | 'arrived', lat, lon, mile }.
 */
export function truckPosition(route, time) {
  const cps = route.checkpoints
  const t = time.getTime()
  const first = cps[0]
  const last = cps[cps.length - 1]

  if (t < new Date(first.eta).getTime()) return { status: 'waiting', ...pick(first) }
  if (t >= new Date(last.eta).getTime()) return { status: 'arrived', ...pick(last) }

  const i = cps.findIndex((cp) => new Date(cp.eta).getTime() > t) - 1
  const a = cps[i]
  const b = cps[i + 1]
  const ta = new Date(a.eta).getTime()
  const f = (t - ta) / (new Date(b.eta).getTime() - ta)
  const lat = a.lat + f * (b.lat - a.lat)
  const lon = a.lon + f * (b.lon - a.lon)
  const [snapLat, snapLon] = nearestPoint(route.geometry, lat, lon)
  return { status: 'driving', lat: snapLat, lon: snapLon, mile: Math.round(a.mile + f * (b.mile - a.mile)) }
}

function pick(cp) {
  return { lat: cp.lat, lon: cp.lon, mile: cp.mile }
}

function nearestPoint(geometry, lat, lon) {
  let best = geometry[0]
  let bestDist = Infinity
  for (const p of geometry) {
    const d = (p[0] - lat) ** 2 + (p[1] - lon) ** 2 // ranking only, no need for real distance
    if (d < bestDist) {
      bestDist = d
      best = p
    }
  }
  return best
}
