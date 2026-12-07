import { memo } from 'react'
import { CircleCheck, Clock, TriangleAlert } from 'lucide-react'
import { RISK_COLORS, RISK_LEVELS, ROUTE_COLORS } from '../constants'
import { formatDateTime, formatDuration, formatMiles } from '../utils/format'

/** Recommendation banner + one card per route (in ranking order). */
export default memo(function RouteList({ result, selectedId, onSelect }) {
  const { recommendation, routes } = result
  const ranked = recommendation.ranking.map((id) => routes[id])

  return (
    <section className="route-list">
      <Recommendation recommendation={recommendation} />
      <h2 className="section-title">Routes</h2>
      {ranked.map((route, index) => (
        <RouteCard
          key={route.id}
          route={route}
          rank={index + 1}
          recommended={route.id === recommendation.route_id}
          selected={route.id === selectedId}
          onClick={() => onSelect(route.id)}
        />
      ))}
    </section>
  )
})

function Recommendation({ recommendation }) {
  const safe = recommendation.safe_to_travel
  const Icon = safe ? CircleCheck : TriangleAlert
  return (
    <div className={`recommendation ${safe ? '' : 'danger'}`}>
      <Icon size={22} className="recommendation-icon" />
      <div>
        <strong>Take Route {recommendation.route_id + 1}</strong>
        <p>{recommendation.reason}</p>
        {!safe && (
          <p className="warning">
            Every route crosses No Travel conditions. Consider delaying the departure.
          </p>
        )}
      </div>
    </div>
  )
}

function RouteCard({ route, rank, recommended, selected, onClick }) {
  const { summary } = route
  return (
    <button
      type="button"
      className={`route-card ${selected ? 'selected' : ''}`}
      onClick={onClick}
      aria-pressed={selected}
      style={{ '--route-color': ROUTE_COLORS[route.id] }}
    >
      <div className="route-card-header">
        <span className="swatch" />
        <strong>Route {route.id + 1}</strong>
        {recommended && <span className="badge">Recommended</span>}
        <span className="rank">#{rank}</span>
      </div>

      <div className="route-main">
        <span className="big">{formatDuration(route.duration_hours)}</span>
        <span className="muted">{formatMiles(route.distance_miles)}</span>
        <span className="arrival">
          <Clock size={13} /> Arrive {formatDateTime(route.arrival_time)}
        </span>
      </div>

      <RiskBar milesByLevel={summary.miles_by_level} />

      <div className="chips">
        <Chip label="Severe" value={formatMiles(summary.severe_miles)} alert={summary.severe_miles > 0} />
        <Chip label="High" value={formatMiles(summary.high_miles)} alert={summary.high_miles > 0} />
        <Chip label="Avg risk" value={summary.average_risk.toFixed(2)} />
        <Chip label="Worst" value={summary.max_level ?? 'n/a'} />
      </div>
    </button>
  )
}

function Chip({ label, value, alert = false }) {
  return (
    <span className={`chip ${alert ? 'alert' : ''}`}>
      <span className="chip-label">{label}</span> {value}
    </span>
  )
}

/** Horizontal stacked bar: share of the route's miles at each risk level. */
function RiskBar({ milesByLevel }) {
  const total = Object.values(milesByLevel).reduce((a, b) => a + b, 0) || 1
  const parts = RISK_LEVELS.map((level, i) => ({ level, miles: milesByLevel[level], color: RISK_COLORS[i] }))
  return (
    <div className="risk-bar" role="img" aria-label={parts.map((p) => `${p.level} ${p.miles} miles`).join(', ')}>
      {parts.map((p) =>
        p.miles > 0 ? (
          <span
            key={p.level}
            style={{ width: `${(p.miles / total) * 100}%`, background: p.color }}
            title={`${p.level}: ${formatMiles(p.miles)}`}
          />
        ) : null,
      )}
    </div>
  )
}
