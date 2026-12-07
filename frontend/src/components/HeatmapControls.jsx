import { useEffect, useMemo } from 'react'
import { Gauge, Pause, Play, Snowflake, CloudRain, Wind } from 'lucide-react'
import { HEATMAP_HOURS, HEATMAP_MODES, NEUTRAL_COLOR, RISK_COLORS, RISK_LEVELS } from '../constants'
import { formatDateTime, isNoticeable } from '../utils/format'
import { sliderTime } from '../utils/trip'

const PLAY_STEP_MS = 450
const MODE_ICONS = { risk: Gauge, wind: Wind, rain: CloudRain, snow: Snowflake }
const TICKS = [0, 12, 24, 36, 48]

/** Floating panel over the map: on/off, variable, 0-48 h slider, play, legend. */
export default function HeatmapControls({ startTime, points, settings, onChange }) {
  const { visible, mode, hour, playing } = settings
  const set = (changes) => onChange((s) => ({ ...s, ...changes }))

  // For the selected variable: which forecast hours have any of it on the corridor?
  const activeHours = useMemo(() => {
    const key = HEATMAP_MODES[mode].key
    const hours = []
    for (let h = 0; h <= HEATMAP_HOURS; h++) {
      if (points.some((p) => isNoticeable(mode, p[key][h]))) hours.push(h)
    }
    return hours
  }, [points, mode])

  // Play: advance one hour every PLAY_STEP_MS, loop back to 0.
  useEffect(() => {
    if (!playing) return
    const timer = setInterval(() => {
      onChange((s) => ({ ...s, hour: (s.hour + 1) % (HEATMAP_HOURS + 1) }))
    }, PLAY_STEP_MS)
    return () => clearInterval(timer)
  }, [playing, onChange])

  return (
    <div className={`heatmap-controls ${visible ? '' : 'collapsed'}`}>
      <div className="heatmap-row">
        <label className="switch">
          <input type="checkbox" checked={visible} onChange={(e) => set({ visible: e.target.checked, playing: false })} />
          <span className="switch-track" aria-hidden />
          Weather forecast
        </label>

        {visible && (
          <div className="segmented" role="radiogroup" aria-label="Heatmap variable">
            {Object.entries(HEATMAP_MODES).map(([value, { label }]) => {
              const Icon = MODE_ICONS[value]
              return (
                <button
                  key={value}
                  type="button"
                  role="radio"
                  aria-checked={mode === value}
                  className={mode === value ? 'active' : ''}
                  onClick={() => set({ mode: value })}
                >
                  <Icon size={14} /> {label}
                </button>
              )
            })}
          </div>
        )}
      </div>

      {visible && (
        <>
          <div className="heatmap-row">
            <button
              type="button"
              className="play"
              onClick={() => set({ playing: !playing })}
              aria-label={playing ? 'Pause' : 'Play forecast'}
            >
              {playing ? <Pause size={16} /> : <Play size={16} />}
            </button>
            <div className="slider">
              <input
                type="range"
                min="0"
                max={HEATMAP_HOURS}
                value={hour}
                onChange={(e) => set({ hour: Number(e.target.value), playing: false })}
                aria-label="Forecast hour"
                style={{ '--progress': `${(hour / HEATMAP_HOURS) * 100}%` }}
              />
              <div className="ticks" aria-hidden>
                {TICKS.map((t) => (
                  <span key={t}>{t === 0 ? 'Now' : `+${t}h`}</span>
                ))}
              </div>
            </div>
            <div className="hour-label">
              <strong>+{hour} h</strong>
              <small>{formatDateTime(sliderTime(startTime, hour))}</small>
            </div>
          </div>
          {mode !== 'risk' && !activeHours.includes(hour) && (
            <NothingNotice
              label={HEATMAP_MODES[mode].label.toLowerCase()}
              activeHours={activeHours}
              hour={hour}
              onJump={(h) => set({ hour: h, playing: false })}
            />
          )}
          <Legend mode={mode} />
        </>
      )}
    </div>
  )
}

/** Explains an all-green map: "no rain now", and where the next rain is. */
function NothingNotice({ label, activeHours, hour, onJump }) {
  if (activeHours.length === 0) {
    return <p className="notice">No {label} forecast along the route in the next 48 h.</p>
  }
  const next = activeHours.find((h) => h > hour) ?? activeHours[0]
  return (
    <p className="notice">
      No {label} along the route at this hour.
      <button type="button" onClick={() => onJump(next)}>
        Jump to +{next} h
      </button>
    </p>
  )
}

function Legend({ mode }) {
  if (mode === 'risk') {
    return (
      <div className="legend">
        {RISK_LEVELS.map((level, i) => (
          <span key={level}>
            <i style={{ background: RISK_COLORS[i] }} />
            {level}
          </span>
        ))}
      </div>
    )
  }
  const { palette, maxLabel, noneIsNeutral } = HEATMAP_MODES[mode]
  return (
    <div className="legend gradient">
      {noneIsNeutral ? (
        <span>
          <i className="none-swatch" style={{ background: NEUTRAL_COLOR }} />
          None
        </span>
      ) : (
        <span>0</span>
      )}
      <i style={{ background: `linear-gradient(to right, ${palette.join(',')})` }} />
      <span>{maxLabel}</span>
    </div>
  )
}
