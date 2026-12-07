import { CloudRain, Route, ShieldCheck } from 'lucide-react'
import { RISK_COLORS, RISK_LEVELS } from '../constants'

/** Shown before the first search: what the app does, in 3 steps. */
export function EmptyState() {
  const steps = [
    { icon: Route, title: '3 route options', text: 'Truck routes from origin to destination.' },
    {
      icon: CloudRain,
      title: 'Weather at your ETA',
      text: 'Wind, rain and snow are checked at each checkpoint for the hour the truck will be there.',
    },
    {
      icon: ShieldCheck,
      title: 'Safest recommendation',
      text: 'Fewest Severe miles, then High miles, then average risk, then travel time.',
    },
  ]
  return (
    <section className="empty-state">
      <h2 className="section-title">How it works</h2>
      <ol>
        {steps.map(({ icon: Icon, title, text }) => (
          <li key={title}>
            <span className="step-icon">
              <Icon size={18} />
            </span>
            <div>
              <strong>{title}</strong>
              <p>{text}</p>
            </div>
          </li>
        ))}
      </ol>
      <RiskRules />
    </section>
  )
}

/** Placeholder cards while the API works (~5-10 s). */
export function LoadingState() {
  return (
    <section className="loading-state" aria-live="polite">
      <p className="muted">Finding routes and checking hourly forecasts at every checkpoint…</p>
      {[0, 1, 2].map((i) => (
        <div key={i} className="skeleton-card">
          <span className="skeleton w40" />
          <span className="skeleton w70" />
          <span className="skeleton bar" />
        </div>
      ))}
    </section>
  )
}

/** The assessment's risk table, collapsible, so reviewers can check the rules. */
export function RiskRules() {
  const rows = [
    ['Wind (mph)', '<25', '25–34', '35–44', '45–54', '≥55'],
    ['Rain (in/h)', '<0.10', '0.10–0.25', '0.25–0.50', '0.50–1.00', '>1.00'],
    ['Snow (in/h)', '<0.5', '0.5–1.0', '1.0–2.0', '2.0–3.0', '>3.0'],
  ]
  return (
    <details className="risk-rules">
      <summary>Risk rules</summary>
      <table>
        <thead>
          <tr>
            <th />
            {RISK_LEVELS.map((level, i) => (
              <th key={level}>
                <span className="dot" style={{ background: RISK_COLORS[i] }} />
                {level}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map(([name, ...values]) => (
            <tr key={name}>
              <th>{name}</th>
              {values.map((v) => (
                <td key={v}>{v}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
      <ul>
        <li>Wind 45–54 mph with load &gt; 30,000 lb → No Travel</li>
        <li>Wind 35–44 mph with load &gt; 40,000 lb → Severe</li>
        <li>Each checkpoint takes the worst level of all conditions.</li>
      </ul>
    </details>
  )
}
