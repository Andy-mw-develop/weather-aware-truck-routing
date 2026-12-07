import { memo, useMemo } from 'react'
import L from 'leaflet'
import { Circle, Pane } from 'react-leaflet'
import { HEATMAP_MODES, NEUTRAL_COLOR } from '../constants'
import { heatColor } from '../utils/format'

// A circle a bit larger than its grid cell (1° of latitude = 111 km), so neighbours overlap.
const METERS_PER_DEGREE = 111_000
const CELL_OVERLAP = 1.25

/**
 * Weather heatmap along the trip corridor.
 *
 * How it works:
 * - The API sends, for each forecast cell, one value per hour (0..48).
 * - Each cell is drawn as a colored circle on a Canvas (fast for hundreds of
 *   shapes). A CSS blur on that layer blends neighbours into a smooth heatmap.
 * - Moving the slider only changes colors: no new request, no new layers.
 *   Each cell is a memoized component, so React only touches cells whose
 *   color actually changed for the new hour.
 */
function WeatherHeatmap({ points, cellDeg, mode, hour }) {
  // One canvas renderer for the whole heatmap, drawn in its own blurred pane.
  const renderer = useMemo(() => L.canvas({ pane: 'heatmap', padding: 0.5 }), [])
  const key = HEATMAP_MODES[mode].key
  // The backend uses a coarser grid on long trips (fewer API calls), so the size varies.
  const radius = cellDeg * METERS_PER_DEGREE * CELL_OVERLAP

  return (
    <Pane name="heatmap" className="heatmap-pane">
      {/* "None" (no rain/snow) is drawn faint gray, so the corridor is always visible. */}
      {points.map((point, i) => {
        const color = heatColor(mode, point[key][hour])
        return (
          <HeatCell
            key={i}
            lat={point.lat}
            lon={point.lon}
            radius={radius}
            color={color ?? NEUTRAL_COLOR}
            opacity={color ? 0.6 : 0.25}
            renderer={renderer}
          />
        )
      })}
    </Pane>
  )
}

const HeatCell = memo(function HeatCell({ lat, lon, radius, color, opacity, renderer }) {
  return (
    <Circle
      center={[lat, lon]}
      radius={radius}
      renderer={renderer}
      interactive={false}
      pathOptions={{ stroke: false, fillColor: color, fillOpacity: opacity }}
    />
  )
})

export default memo(WeatherHeatmap)
