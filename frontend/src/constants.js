export const API_URL = import.meta.env.VITE_API_URL ?? 'http://localhost:8000'

// Index = risk score from the API (0 = Low ... 4 = No Travel).
export const RISK_LEVELS = ['Low', 'Moderate', 'High', 'Severe', 'No Travel']
export const RISK_COLORS = ['#16a34a', '#eab308', '#f97316', '#dc2626', '#7e22ce']

// Route line colors: chosen so they never look like a risk color.
export const ROUTE_COLORS = ['#2563eb', '#0f172a', '#0891b2']

export const HEATMAP_HOURS = 48

/**
 * What the heatmap can show. `key` is the array name in the API's heatmap
 * points. Risk uses the 5 discrete risk colors. The others use a continuous
 * `palette` from 0 to `max`:
 * - Wind uses the risk palette: its max (55 mph) is the spec's No Travel limit.
 * - Rain/snow use radar-style blues/purples. Most rain is light (0.01-0.1 in/h),
 *   so they use a square-root scale to make light amounts visible, and cells
 *   with none are drawn neutral gray instead of a color.
 */
export const HEATMAP_MODES = {
  risk: { label: 'Risk', key: 'risk' },
  wind: { label: 'Wind', key: 'wind', unit: 'mph', max: 55, maxLabel: '55 mph (No Travel)', palette: RISK_COLORS },
  rain: {
    label: 'Rain',
    key: 'rain',
    unit: 'in/h',
    max: 0.5,
    maxLabel: '0.5+ in/h',
    palette: ['#93c5fd', '#3b82f6', '#1d4ed8', '#1e1b4b'],
    sqrt: true,
    noneIsNeutral: true,
  },
  snow: {
    label: 'Snow',
    key: 'snow',
    unit: 'in/h',
    max: 3,
    maxLabel: '3+ in/h',
    palette: ['#ddd6fe', '#a78bfa', '#7c3aed', '#4c1d95'],
    sqrt: true,
    noneIsNeutral: true,
  },
}

export const NEUTRAL_COLOR = '#94a3b8'
