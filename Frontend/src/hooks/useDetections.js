import { useCallback, useEffect, useRef, useState } from 'react'
import { fetchDetections, fetchHealth } from '../lib/api'

const REFRESH_INTERVAL_MS = 5 * 60 * 1000

/**
 * Loads detections and data-freshness info from the API, refreshing periodically.
 * If a refresh fails, previously loaded data is kept and `error` is set.
 */
export function useDetections(intervalMs = REFRESH_INTERVAL_MS) {
  const [state, setState] = useState({
    detections: [],
    health: null,
    status: 'loading', // loading | ready | error
    error: null,
    lastFetched: null,
  })
  const controllerRef = useRef(null)

  const load = useCallback(() => {
    controllerRef.current?.abort()
    const controller = new AbortController()
    controllerRef.current = controller

    return Promise.all([
      fetchDetections(controller.signal),
      fetchHealth(controller.signal).catch(() => null),
    ]).then(
      ([detections, health]) => {
        setState({ detections, health, status: 'ready', error: null, lastFetched: new Date() })
      },
      (error) => {
        if (error.name === 'AbortError') return
        setState((previous) => ({ ...previous, status: 'error', error: error.message }))
      },
    )
  }, [])

  useEffect(() => {
    load()
    const timer = setInterval(load, intervalMs)
    return () => {
      clearInterval(timer)
      controllerRef.current?.abort()
    }
  }, [load, intervalMs])

  return { ...state, reload: load }
}
