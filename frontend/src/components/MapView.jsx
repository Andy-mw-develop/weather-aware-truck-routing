import { useEffect } from 'react'
import L from 'leaflet'
import { MapContainer, ScaleControl, TileLayer, useMap } from 'react-leaflet'
import { sliderTime } from '../utils/trip'
import RouteLayers from './RouteLayers'
import TruckMarker from './TruckMarker'
import WeatherHeatmap from './WeatherHeatmap'

const CONTIGUOUS_US = [
  [24.5, -124.8],
  [49.4, -66.9],
]

export default function MapView({ result, selectedId, onSelect, heatmap, focus }) {
  const selected = result?.routes.find((r) => r.id === selectedId)

  return (
    <MapContainer bounds={CONTIGUOUS_US} zoomSnap={0.5} className="map" preferCanvas zoomControl={false}>
      {/* OpenStreetMap tiles, desaturated in CSS (.basemap) so routes and risk colors stand out. */}
      <TileLayer
        className="basemap"
        url="https://tile.openstreetmap.org/{z}/{x}/{y}.png"
        attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
      />
      <ZoomTopRight />
      <ScaleControl position="bottomright" imperial metric={false} />

      {result && heatmap.visible && (
        <WeatherHeatmap
          points={result.heatmap.points}
          cellDeg={result.heatmap.cell_deg}
          mode={heatmap.mode}
          hour={heatmap.hour}
        />
      )}
      {result && (
        <RouteLayers result={result} selectedId={selectedId} onSelect={onSelect} focusedMile={focus?.mile} />
      )}
      {selected && heatmap.visible && (
        <TruckMarker route={selected} time={sliderTime(result.heatmap.start_time, heatmap.hour)} />
      )}
      {result && <FitToRoutes routes={result.routes} />}
      {focus && <FlyTo focus={focus} />}
    </MapContainer>
  )
}

/** Zoom controls on the right, away from the sidebar. */
function ZoomTopRight() {
  const map = useMap()
  useEffect(() => {
    const control = L.control.zoom({ position: 'topright' }).addTo(map)
    return () => control.remove()
  }, [map])
  return null
}

/** Zoom the map to show every route whenever a new result arrives. */
function FitToRoutes({ routes }) {
  const map = useMap()
  useEffect(() => {
    const bounds = L.latLngBounds(routes.flatMap((r) => r.geometry))
    map.flyToBounds(bounds, { padding: [60, 60], duration: 0.8 })
  }, [routes, map])
  return null
}

/** Fly to a checkpoint picked in the table. */
function FlyTo({ focus }) {
  const map = useMap()
  useEffect(() => {
    map.flyTo([focus.lat, focus.lon], Math.max(map.getZoom(), 9), { duration: 0.6 })
  }, [focus, map])
  return null
}
