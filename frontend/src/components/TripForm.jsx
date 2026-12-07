import { useState } from 'react'
import { ArrowUpDown, CalendarClock, Flag, Loader, MapPin, Route, Search, Weight } from 'lucide-react'
import { nextFullHourLocal } from '../utils/format'

const INITIAL_FORM = {
  origin: '',
  destination: '',
  departure: nextFullHourLocal(),
  loadWeight: 42000,
  interval: 25,
}

/** Trip inputs. Calls onSubmit with the API request body. */
export default function TripForm({ onSubmit, loading }) {
  const [form, setForm] = useState(INITIAL_FORM)

  const update = (field) => (event) => setForm({ ...form, [field]: event.target.value })
  const swap = () => setForm({ ...form, origin: form.destination, destination: form.origin })

  function handleSubmit(event) {
    event.preventDefault()
    onSubmit({
      origin: form.origin,
      destination: form.destination,
      // datetime-local is local time without zone; toISOString converts to UTC.
      departure_time: new Date(form.departure).toISOString(),
      load_weight_lb: Number(form.loadWeight),
      interval_miles: Number(form.interval),
    })
  }

  return (
    <form className="card trip-form" onSubmit={handleSubmit}>
      <div className="places">
        <Field icon={MapPin} label="Origin">
          <input value={form.origin} onChange={update('origin')} placeholder="e.g. Dallas, TX" required />
        </Field>
        <Field icon={Flag} label="Destination">
          <input value={form.destination} onChange={update('destination')} placeholder="e.g. Denver, CO" required />
        </Field>
        <button type="button" className="swap" onClick={swap} title="Swap origin and destination" aria-label="Swap origin and destination">
          <ArrowUpDown size={16} />
        </button>
      </div>

      <Field icon={CalendarClock} label="Departure">
        <input type="datetime-local" value={form.departure} onChange={update('departure')} required />
      </Field>

      <div className="form-row">
        <Field icon={Weight} label="Load (lb)">
          <input
            type="number"
            min="0"
            max="80000"
            step="500"
            value={form.loadWeight}
            onChange={update('loadWeight')}
            required
          />
        </Field>
        <Field icon={Route} label="Weather every">
          <select value={form.interval} onChange={update('interval')}>
            <option value={10}>10 miles</option>
            <option value={25}>25 miles</option>
            <option value={50}>50 miles</option>
          </select>
        </Field>
      </div>

      <button type="submit" className="primary" disabled={loading}>
        {loading ? <Loader size={18} className="spin" /> : <Search size={18} />}
        {loading ? 'Analyzing routes…' : 'Find safest route'}
      </button>
    </form>
  )
}

function Field({ icon: Icon, label, children }) {
  return (
    <label className="field">
      <span className="field-label">{label}</span>
      <span className="field-input">
        <Icon size={16} className="field-icon" aria-hidden />
        {children}
      </span>
    </label>
  )
}
