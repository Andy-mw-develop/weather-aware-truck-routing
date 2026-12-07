import { memo, useState } from 'react'
import L from 'leaflet'
import { CircleMarker, Marker, Polyline, Popup, Tooltip } from 'react-leaflet'
import { RISK_COLORS, ROUTE_COLORS } from '../constants'
import { formatDateTime, formatDuration, formatMiles, shortPlaceName } from '../utils/format'

const NO_FORECAST_COLOR = '#9ca3af'

/**
 * All 3 routes with ALL their checkpoints (risk color + popup with ETA).
 * The selected route is drawn last (on top), thicker, with full-size
 * checkpoints; the other routes and their checkpoints are smaller and faded,
 * so everything is visible without clutter.
 * memo(): the heatmap slider re-renders the map often; routes don't change then.
 */
function RouteLayers({ result, selectedId, onSelect, focusedMile }) {
  const [hoveredId, setHoveredId] = useState(null)
  const { routes, origin, destination } = result
  const selected = routes.find((r) => r.id === selectedId)
  const others = routes.filter((r) => r.id !== selectedId)

  return (
    <>
      {others.map((route) => {
        const hovered = route.id === hoveredId
        return (
          <Polyline
            key={`${route.id}-${hovered}`}
            positions={route.geometry}
            pathOptions={{
              color: ROUTE_COLORS[route.id],
              weight: hovered ? 6 : 4,
              opacity: hovered ? 0.85 : 0.45,
              dashArray: hovered ? null : '8 6',
            }}
            eventHandlers={{
              click: () => onSelect(route.id),
              mouseover: () => setHoveredId(route.id),
              mouseout: () => setHoveredId(null),
            }}
          >
            <RouteTooltip route={route} hint="Click to select" />
          </Polyline>
        )
      })}

      {others.map((route) =>
        route.checkpoints.map((cp) => (
          <Checkpoint key={`${route.id}-${cp.mile}`} route={route} cp={cp} variant="faded" />
        )),
      )}

      {selected && (
        <>
          {/* White casing under the selected route makes it pop over the map. */}
          <Polyline
            key={`casing-${selected.id}`}
            positions={selected.geometry}
            pathOptions={{ color: '#fff', weight: 11, opacity: 0.9 }}
            interactive={false}
          />
          <Polyline
            key={`selected-${selected.id}`}
            positions={selected.geometry}
            pathOptions={{ color: ROUTE_COLORS[selected.id], weight: 6, opacity: 1 }}
          >
            <RouteTooltip route={selected} />
          </Polyline>

          {selected.checkpoints.map((cp) => (
            <Checkpoint
              key={`${selected.id}-${cp.mile}-${cp.mile === focusedMile}`}
              route={selected}
              cp={cp}
              variant={cp.mile === focusedMile ? 'focused' : 'selected'}
            />
          ))}
        </>
      )}

      <Endpoint place={origin} letter="A" />
      <Endpoint place={destination} letter="B" />
    </>
  )
}

// Marker look per variant: selected route, the checkpoint picked in the table, other routes.
const CHECKPOINT_STYLES = {
  selected: { radius: 6, color: '#fff', weight: 2, fillOpacity: 1 },
  focused: { radius: 10, color: '#0f172a', weight: 3, fillOpacity: 1 },
  faded: { radius: 4, color: '#fff', weight: 1, fillOpacity: 0.6 },
}

function Checkpoint({ route, cp, variant }) {
  const { radius, ...style } = CHECKPOINT_STYLES[variant]
  return (
    <CircleMarker
      center={[cp.lat, cp.lon]}
      radius={radius}
      pathOptions={{ ...style, fillColor: RISK_COLORS[cp.risk_score] ?? NO_FORECAST_COLOR }}
    >
      <Popup>
        <CheckpointPopup route={route} cp={cp} />
      </Popup>
    </CircleMarker>
  )
}

/** Route summary on the map: time, distance and the risk numbers used to rank it. */
function RouteTooltip({ route, hint }) {
  const { summary } = route
  return (
    <Tooltip sticky>
      <div className="route-tooltip">
        <strong>
          <i style={{ background: ROUTE_COLORS[route.id] }} /> Route {route.id + 1}
        </strong>
        <div>
          {formatDuration(route.duration_hours)} · {formatMiles(route.distance_miles)} · arrive{' '}
          {formatDateTime(route.arrival_time)}
        </div>
        <div>
          Severe {formatMiles(summary.severe_miles)} · High {formatMiles(summary.high_miles)} · Avg risk{' '}
          {summary.average_risk.toFixed(2)} · Worst {summary.max_level ?? 'n/a'}
        </div>
        {hint && <div className="tooltip-hint">{hint}</div>}
      </div>
    </Tooltip>
  )
}

function CheckpointPopup({ route, cp }) {
  return (
    <div className="popup">
      <div className="popup-route">
        <i style={{ background: ROUTE_COLORS[route.id] }} /> Route {route.id + 1}
      </div>
      <div className="popup-title">
        Mile {Math.round(cp.mile)} <span>ETA {formatDateTime(cp.eta)}</span>
      </div>
      <div className="popup-risk" style={{ '--risk-color': RISK_COLORS[cp.risk_score] ?? NO_FORECAST_COLOR }}>
        {cp.risk_level ?? 'No forecast'}
        {cp.risk_causes.length > 0 && <span> · {cp.risk_causes.join(', ')}</span>}
      </div>
      {cp.weather && (
        <dl>
          <dt>Wind</dt>
          <dd>{cp.weather.wind_mph} mph</dd>
          <dt>Rain</dt>
          <dd>{cp.weather.rain_in} in/h</dd>
          <dt>Snow</dt>
          <dd>{cp.weather.snow_in} in/h</dd>
        </dl>
      )}
    </div>
  )
}

const pinIcon = (letter) =>
  L.divIcon({
    className: '',
    html: `<div class="pin">${letter}</div>`,
    iconSize: [30, 30],
    iconAnchor: [15, 15],
  })
const PIN_ICONS = { A: pinIcon('A'), B: pinIcon('B') }

function Endpoint({ place, letter }) {
  return (
    <Marker position={[place.lat, place.lon]} icon={PIN_ICONS[letter]} zIndexOffset={1000}>
      <Tooltip direction="right" offset={[16, 0]} permanent className="pin-label">
        {shortPlaceName(place.name)}
      </Tooltip>
    </Marker>
  )
}

export default memo(RouteLayers)
