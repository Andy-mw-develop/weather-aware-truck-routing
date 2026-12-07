import { useCallback, useState } from 'react'
import { Loader, Truck } from 'lucide-react'
import { planTrip } from './api'
import CheckpointTable from './components/CheckpointTable'
import HeatmapControls from './components/HeatmapControls'
import MapView from './components/MapView'
import RouteList from './components/RouteList'
import { EmptyState, LoadingState, RiskRules } from './components/SidebarStates'
import TripForm from './components/TripForm'
import { shortPlaceName, timeZoneLabel } from './utils/format'
import { departureHour } from './utils/trip'

const INITIAL_HEATMAP = { visible: true, mode: 'risk', hour: 0, playing: false }

export default function App() {
  const [result, setResult] = useState(null)
  const [selectedId, setSelectedId] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [heatmap, setHeatmap] = useState(INITIAL_HEATMAP)
  const [focus, setFocus] = useState(null) // checkpoint picked in the table

  async function handleSubmit(params) {
    setLoading(true)
    setError('')
    try {
      const data = await planTrip(params)
      setResult(data)
      setSelectedId(data.recommendation.route_id) // show the recommended route first
      setFocus(null)
      // Open the forecast at the departure hour, where the trip starts.
      setHeatmap((h) => ({ ...h, playing: false, hour: departureHour(data.heatmap.start_time, data.departure_time) }))
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  // useCallback keeps the SAME function between renders. Without it, every
  // slider move would hand memo() components a "new" prop and re-render
  // hundreds of map markers for nothing.
  const selectRoute = useCallback((id) => {
    setSelectedId(id)
    setFocus(null)
  }, [])

  const selectedRoute = result?.routes.find((r) => r.id === selectedId)

  return (
    <div className="app">
      <aside className="sidebar">
        <header className="brand">
          <span className="logo">
            <Truck size={20} />
          </span>
          <div>
            <h1>Weather-Aware Truck Routing</h1>
            <p>Pick the safest route for the weather you will actually drive into.</p>
          </div>
        </header>

        <TripForm onSubmit={handleSubmit} loading={loading} />
        {error && (
          <div className="error" role="alert">
            {error}
          </div>
        )}

        {loading && <LoadingState />}
        {!loading && !result && <EmptyState />}
        {!loading && result && (
          <>
            <p className="trip-title">
              {shortPlaceName(result.origin.name)} → {shortPlaceName(result.destination.name)}
              <span>
                {result.load_weight_lb.toLocaleString('en-US')} lb · times in {timeZoneLabel()}
              </span>
            </p>
            <RouteList result={result} selectedId={selectedId} onSelect={selectRoute} />
            {selectedRoute && (
              <CheckpointTable
                route={selectedRoute}
                interval={result.interval_miles}
                focusedMile={focus?.mile}
                onFocus={setFocus}
              />
            )}
            <RiskRules />
          </>
        )}

        <footer className="credits">
          Routing: OpenRouteService / OSRM · Weather: Open-Meteo · Map: © OpenStreetMap
        </footer>
      </aside>

      <main className="map-area">
        <MapView result={result} selectedId={selectedId} onSelect={selectRoute} heatmap={heatmap} focus={focus} />
        {loading && (
          <div className="map-overlay">
            <Loader size={16} className="spin" /> Checking forecasts along 3 routes…
          </div>
        )}
        {!result && !loading && <div className="map-hint">Enter a trip to compare routes</div>}
        {result && (
          <HeatmapControls
            startTime={result.heatmap.start_time}
            points={result.heatmap.points}
            settings={heatmap}
            onChange={setHeatmap}
          />
        )}
      </main>
    </div>
  )
}
