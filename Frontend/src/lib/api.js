export const API_URL = import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000'

async function getJson(path, signal) {
  let response
  try {
    response = await fetch(`${API_URL}${path}`, { signal })
  } catch (error) {
    if (error.name === 'AbortError') throw error
    throw new Error(`Cannot reach the API at ${API_URL}`)
  }
  if (!response.ok) {
    let detail = `Backend returned ${response.status}`
    try {
      const body = await response.json()
      if (body?.detail) detail = body.detail
    } catch {
      // body was not JSON; keep the status message
    }
    throw new Error(detail)
  }
  return response.json()
}

export const fetchDetections = (signal) => getJson('/api/detections', signal)

export const fetchHealth = (signal) => getJson('/health', signal)
