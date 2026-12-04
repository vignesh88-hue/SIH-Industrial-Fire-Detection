import { AlertOctagon, AlertTriangle, Eye, Factory } from 'lucide-react'

// Single-hue ordinal ramp (validated with the dataviz palette validator:
// monotone lightness, visible step gaps, light end >= 2:1 on white).
// Colour is never used alone: every use pairs it with the band name and icon.
export const BANDS = [
  {
    id: 'Critical',
    color: '#8b1a1a',
    min: 65,
    icon: AlertOctagon,
    description: 'New or intense fire close to hazardous infrastructure. Verify immediately.',
  },
  {
    id: 'High',
    color: '#c23a2b',
    min: 45,
    icon: AlertTriangle,
    description: 'Unusual fire that is not a known routine source. Review soon.',
  },
  {
    id: 'Watch',
    color: '#e56b3c',
    min: 25,
    icon: Eye,
    description: 'Low-intensity or isolated fire. Keep under observation.',
  },
  {
    id: 'Routine',
    color: '#ee9b6b',
    min: 0,
    icon: Factory,
    description: 'Recognised persistent source such as an industrial flare.',
  },
]

export const BAND_BY_ID = Object.fromEntries(BANDS.map((band) => [band.id, band]))

export const bandOf = (detection) => BAND_BY_ID[detection?.priority_band] || BAND_BY_ID.Routine

export const FACTORS = [
  {
    key: 'priority_non_routine',
    label: 'Not a routine source',
    help: '1 − P(industrial) × persistence. Multiplies the other factors.',
  },
  { key: 'priority_novelty', label: 'Novelty', help: 'Few active days at this location in the last 30.', weight: 0.25 },
  { key: 'priority_intensity', label: 'Intensity', help: 'Fire radiative power on a log scale.', weight: 0.35 },
  {
    key: 'priority_hazard',
    label: 'Hazard proximity',
    help: 'Storage tanks, power plants and chimneys within 2 km.',
    weight: 0.4,
  },
]
