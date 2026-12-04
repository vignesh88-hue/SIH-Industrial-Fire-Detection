import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { fetchDashboardData } from '../lib/api'
import { DataContext } from './context'

const REFRESH_INTERVAL_MS = 5 * 60 * 1000
// VIIRS passes over Gujarat about twice a day and FIRMS publishes within ~3 h,
// so no new detection for 36 h means the refresh has stopped.
const STALE_AFTER_HOURS = 36

const EMPTY = { detections: [], summary: null, daily: [], sites: [], health: null, model: null }

/**
 * Loads all dashboard data and refreshes it periodically. If a refresh fails,
 * the previous data stays on screen and `error` is set.
 */
export default function DataProvider({ children }) {
  const [state, setState] = useState({ ...EMPTY, status: 'loading', error: null, refreshing: false })
  const controllerRef = useRef(null)

  const load = useCallback(() => {
    controllerRef.current?.abort()
    const controller = new AbortController()
    controllerRef.current = controller
    setState((previous) => ({ ...previous, refreshing: previous.status !== 'loading' }))

    return fetchDashboardData(controller.signal).then(
      (data) => setState({ ...data, status: 'ready', error: null, refreshing: false }),
      (error) => {
        if (error.name === 'AbortError') return
        setState((previous) => ({ ...previous, status: 'error', error: error.message, refreshing: false }))
      },
    )
  }, [])

  useEffect(() => {
    const timer = setInterval(load, REFRESH_INTERVAL_MS)
    const initial = setTimeout(load, 0)
    return () => {
      clearInterval(timer)
      clearTimeout(initial)
      controllerRef.current?.abort()
    }
  }, [load])

  const value = useMemo(() => {
    const byId = new Map(state.detections.map((d) => [d.id, d]))
    const ageHours = state.health?.latest_detection_age_hours ?? state.health?.data_age_hours
    return {
      ...state,
      byId,
      stale: typeof ageHours === 'number' && ageHours > STALE_AFTER_HOURS,
      reload: load,
    }
  }, [state, load])

  return <DataContext.Provider value={value}>{children}</DataContext.Provider>
}
