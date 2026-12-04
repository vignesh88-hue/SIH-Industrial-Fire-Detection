import { useMemo, useState } from 'react'
import { useData } from '../data/context'
import { ALL_BANDS, countByBand } from '../lib/bands'
import { useDrawer } from '../lib/useDrawer'
import BandFilter from '../components/BandFilter'
import DetectionMap from '../components/DetectionMap'

export default function MapPage() {
  const { detections } = useData()
  const { openId, open } = useDrawer()
  const [bands, setBands] = useState(ALL_BANDS)
  const [cluster, setCluster] = useState(true)

  const counts = useMemo(() => countByBand(detections), [detections])
  const visible = useMemo(() => detections.filter((d) => bands.has(d.priority_band)), [detections, bands])

  return (
    <div className="page page-fill">
      <header className="page-head">
        <div>
          <h1>Live map</h1>
          <p className="muted">
            {visible.length} of {detections.length} detections. Clusters take the colour of their most severe detection.
          </p>
        </div>
        <label className="switch">
          <input type="checkbox" checked={cluster} onChange={(e) => setCluster(e.target.checked)} />
          <span>Group nearby detections</span>
        </label>
      </header>

      <BandFilter selected={bands} onChange={setBands} counts={counts} />

      <div className="card map-card">
        <DetectionMap detections={visible} selectedId={openId} onSelect={open} cluster={cluster} />
      </div>
    </div>
  )
}
