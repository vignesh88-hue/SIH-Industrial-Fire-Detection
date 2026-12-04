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
    let detail = `API returned ${response.status}`
    try {
      const body = await response.json()
      if (typeof body?.detail === 'string') detail = body.detail
    } catch {
      // body was not JSON; keep the status message
    }
    throw new Error(detail)
  }
  return response.json()
}

/** Everything the dashboard needs, fetched in parallel. Optional parts fail soft. */
export async function fetchDashboardData(signal) {
  const optional = (promise) => promise.catch((error) => (error.name === 'AbortError' ? Promise.reject(error) : null))

  const [detections, summary, daily, sites, health, model] = await Promise.all([
    getJson('/api/detections', signal),
    optional(getJson('/api/summary', signal)),
    optional(getJson('/api/stats/daily', signal)),
    optional(getJson('/api/sites', signal)),
    optional(getJson('/health', signal)),
    optional(getJson('/api/model', signal)),
  ])

  return { detections, summary, daily: daily || [], sites: sites || [], health, model }
}
