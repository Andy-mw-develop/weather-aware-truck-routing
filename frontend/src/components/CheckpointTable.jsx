import { memo, useState } from 'react'
import { ChevronDown } from 'lucide-react'
import { RISK_COLORS } from '../constants'
import { formatDateTime } from '../utils/format'

/**
 * Every checkpoint of the selected route: where, when, weather and risk.
 * Clicking a row zooms the map to that checkpoint.
 */
export default memo(function CheckpointTable({ route, interval, focusedMile, onFocus }) {
  const [open, setOpen] = useState(true)

  return (
    <section className="checkpoints">
      <button type="button" className="collapse-header" onClick={() => setOpen(!open)} aria-expanded={open}>
        <h2 className="section-title">
          Route {route.id + 1} checkpoints <span className="count">{route.checkpoints.length} · every {interval} mi</span>
        </h2>
        <ChevronDown size={16} className={open ? 'chevron open' : 'chevron'} />
      </button>

      {open && (
        <>
          <div className="table-scroll">
            <table>
              <thead>
                <tr>
                  <th>Mile</th>
                  <th>ETA</th>
                  <th>Risk</th>
                  <th className="num">Wind</th>
                  <th className="num">Rain</th>
                  <th className="num">Snow</th>
                </tr>
              </thead>
              <tbody>
                {route.checkpoints.map((cp) => (
                  <tr
                    key={cp.mile}
                    className={cp.mile === focusedMile ? 'focused' : ''}
                    onClick={() => onFocus(cp)}
                    tabIndex={0}
                    onKeyDown={(e) => e.key === 'Enter' && onFocus(cp)}
                  >
                    <td>{Math.round(cp.mile)}</td>
                    <td>{formatDateTime(cp.eta)}</td>
                    <td>
                      <span className="dot" style={{ background: RISK_COLORS[cp.risk_score] ?? '#9ca3af' }} />
                      {cp.risk_level ?? 'n/a'}
                      {cp.risk_causes.length > 0 && <span className="cause"> · {cp.risk_causes.join(', ')}</span>}
                    </td>
                    <td className="num">{cp.weather?.wind_mph ?? '–'}</td>
                    <td className="num">{cp.weather?.rain_in ?? '–'}</td>
                    <td className="num">{cp.weather?.snow_in ?? '–'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="hint">Wind in mph · rain and snow in in/h · forecast for the hour the truck arrives.</p>
        </>
      )}
    </section>
  )
})
