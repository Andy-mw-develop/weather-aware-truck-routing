import L from 'leaflet'
import { Marker, Tooltip } from 'react-leaflet'
import { truckPosition } from '../utils/trip'

// Lucide "truck" icon as an inline SVG string (Leaflet markers need HTML, not React).
const TRUCK_SVG = `<svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M14 18V6a2 2 0 0 0-2-2H4a2 2 0 0 0-2 2v11a1 1 0 0 0 1 1h2"/><path d="M15 18H9"/><path d="M19 18h2a1 1 0 0 0 1-1v-3.65a1 1 0 0 0-.22-.624l-3.48-4.35A1 1 0 0 0 17.52 8H14"/><circle cx="17" cy="18" r="2"/><circle cx="7" cy="18" r="2"/></svg>`

const truckIcon = L.divIcon({
  className: '',
  html: `<div class="truck-marker">${TRUCK_SVG}</div>`,
  iconSize: [34, 34],
  iconAnchor: [17, 17],
})

const STATUS_TEXT = {
  waiting: 'Not departed yet',
  driving: 'On the road',
  arrived: 'Arrived',
}

/**
 * Where the truck will be at the time selected on the heatmap slider.
 * Links the two views: "at +20 h I'm HERE, and this is the weather around me".
 */
export default function TruckMarker({ route, time }) {
  const position = truckPosition(route, time)
  return (
    <Marker position={[position.lat, position.lon]} icon={truckIcon} zIndexOffset={2000} interactive={false}>
      <Tooltip direction="top" offset={[0, -18]} permanent className="truck-label">
        {position.status === 'driving' && position.mile === 0
          ? 'Departing'
          : STATUS_TEXT[position.status]}
        {position.status === 'driving' && position.mile > 0 && ` · mile ${position.mile}`}
      </Tooltip>
    </Marker>
  )
}
