import { API_URL } from './constants'

/**
 * POST /api/routes/ and return the parsed JSON.
 * Throws an Error with a readable message on failure.
 */
export async function planTrip(params) {
  let response
  try {
    response = await fetch(`${API_URL}/api/routes/`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(params),
    })
  } catch {
    throw new Error('Cannot reach the server. Please try again.')
  }

  const data = await response.json().catch(() => ({}))
  if (!response.ok) {
    throw new Error(formatApiError(data))
  }
  return data
}

/** DRF errors look like {"detail": "..."} or {"field": ["msg", ...]}. */
function formatApiError(data) {
  if (data.detail) return data.detail
  const messages = Object.entries(data).map(([field, errors]) => {
    const text = Array.isArray(errors) ? errors.join(' ') : String(errors)
    return field === 'non_field_errors' ? text : `${field.replaceAll('_', ' ')}: ${text}`
  })
  return messages.join('\n') || 'Something went wrong.'
}
