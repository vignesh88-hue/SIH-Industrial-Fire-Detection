import { useCallback } from 'react'
import { useSearchParams } from 'react-router-dom'

/** The detail drawer is driven by `?d=<detection id>` so every detection is deep-linkable. */
export function useDrawer() {
  const [params, setParams] = useSearchParams()
  const openId = params.get('d')

  const open = useCallback(
    (id) =>
      setParams((current) => {
        const next = new URLSearchParams(current)
        next.set('d', id)
        return next
      }),
    [setParams],
  )

  const close = useCallback(
    () =>
      setParams((current) => {
        const next = new URLSearchParams(current)
        next.delete('d')
        return next
      }),
    [setParams],
  )

  return { openId, open, close }
}
