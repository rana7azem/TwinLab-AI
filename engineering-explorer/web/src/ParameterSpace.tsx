import { useMemo, useState } from 'react'
import './parameters.css'

const units: Record<string, string> = {
  kmh: 'km/h', km_h: 'km/h', kph: 'km/h', mps: 'm/s', m_s: 'm/s',
  mps2: 'm/s²', m_s2: 'm/s²', deg: '°', percent: '%', pct: '%',
  m: 'm', km: 'km', cm: 'cm', mm: 'mm', ms: 'ms', s: 's', mph: 'mph'
}

function label(name: string) {
  const lower = name.toLowerCase()
  const suffix = Object.keys(units).find(key => lower.endsWith('_' + key))
  if (suffix) return name.slice(0, -suffix.length - 1).replaceAll('_', ' ') + ' (' + units[suffix] + ')'
  return name.replaceAll('_', ' ') + (lower === 'friction_coefficient' ? ' (unitless)' : '')
}

function dimensions(ranges: Record<string, number[]>) {
  if (!ranges || typeof ranges !== 'object' || Array.isArray(ranges)) return []
  const axes = []
  for (const [name, raw] of Object.entries(ranges)) {
    if (!name.trim() || !Array.isArray(raw) || !raw.length || !raw.every(Number.isFinite)) return []
    const values = [...new Set(raw)].sort((a,b) => a-b)
    axes.push({name, title: label(name), values})
  }
  return axes
}

function sample(values: number[], limit: number) {
  if (values.length <= limit) return values
  return Array.from({length:limit}, (_,i) =>
    values[Math.round(i * (values.length - 1) / (limit - 1))])
}

// Normalize extreme finite inputs without overflowing the span.
function position(v: number, values: number[]) {
  const low = values[0], high = values[values.length - 1]
  if (low === high) return 50
  const scale = Math.max(Math.abs(low), Math.abs(high))
  return 100 * ((v / scale - low / scale) / (high / scale - low / scale))
}

function ticks(values: number[]) {
  if (values.length < 3) return values
  const middle = values[Math.floor(values.length / 2)]
  const p = position(middle, values)
  return p > 30 && p < 70 ? [values[0], middle, values[values.length-1]] :
    [values[0], values[values.length-1]]
}

function tick(v: number) {
  return String(v).length > 7 ? v.toExponential(1) : String(v)
}

export function ParameterSpace({ranges, runs}: {ranges: Record<string, number[]>, runs: number}) {
  const axes = useMemo(() => dimensions(ranges), [ranges])
  const [xIndex, setX] = useState(0)
  const [yIndex, setY] = useState(1)
  const [tip, setTip] = useState('')
  const x = axes[xIndex], y = axes[yIndex]
  if (!x) return <p role="status">Parameter space unavailable. Each range needs finite numeric values.</p>
  const total = axes.reduce((n, axis) => n * BigInt(axis.values.length), 1n)
  const xs = sample(x.values, y ? 16 : 24)
  const ys = y ? sample(y.values, 12) : [0]
  const projected = x.values.length * (y?.values.length ?? 1)
  const shown = xs.length * ys.length
  const multidimensional = axes.length > 2

  return <div className="space">
    <h4>Parameter space</h4>
    <div className="counts">
      <span><small>Unique combinations</small><output>{total.toLocaleString('en-US')}</output></span>
      <span><small>Proposed runs</small>{runs}</span>
    </div>
    {multidimensional && <>
      <div className="selectors">{['X','Y'].map((axis,i) =>
        <label key={axis}>{axis} axis
          <select value={i ? yIndex : xIndex} onChange={e=>{
            const next = Number(e.target.value)
            if (i) { if (next === xIndex) setX(yIndex); setY(next) }
            else { if (next === yIndex) setY(xIndex); setX(next) }
            setTip('')
          }}>
            {axes.map((a,j)=><option key={a.name} value={j}>{a.name}</option>)}
          </select>
        </label>)}</div>
      <p>Projection across all other dimensions. Each point represents {(total / BigInt(projected)).toLocaleString('en-US')} proposed configurations.</p>
    </>}
    <div className="plot" role="group" aria-label="Proposed configurations">
      {y && <div className="axis">Y · {y.title}</div>}
      <div className={y ? 'plane' : 'plane line'}>
        {y && ticks(ys).map(v=><span className="ytick" key={v} style={{bottom:position(v,ys)+'%'}}>{tick(v)}</span>)}
        {ticks(xs).map(v=><span className="xtick" key={v} style={{left:position(v,xs)+'%'}}>{tick(v)}</span>)}
        {ys.map(b=>xs.map(a=>{
          const text = x.title + ': ' + a + (y ? ' · ' + y.title + ': ' + b : '')
          return <button type="button" key={a+','+b} aria-label={'Proposed configuration · '+text}
            style={{left:position(a,xs)+'%',bottom:position(b,ys)+'%'}}
            onMouseEnter={()=>setTip(text)} onMouseLeave={()=>setTip('')}
            onFocus={()=>setTip(text)} onBlur={()=>setTip('')} onClick={()=>setTip(text)}/>
        }))}
      </div>
      <div className="axis">{y ? 'X · ' : ''}{x.title}</div>
      <div className="readout" role="tooltip">{tip || 'Hover, focus or tap a point for values'}</div>
    </div>
    <p>Proposed configurations only · No simulation results</p>
    {shown < projected && <p>Sampled {shown} of {projected.toLocaleString('en-US')} visible-axis combinations, including endpoints.</p>}
  </div>
}
