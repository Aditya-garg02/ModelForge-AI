import { useEffect, useRef, useState } from 'react'
import { ErrorNotice, Skeleton } from './ui'

export default function DistributionPlot({ name, values, type }: {
  name: string; values: number[]; type: 'box' | 'violin'
}) {
  const node = useRef<HTMLDivElement>(null)
  const [status, setStatus] = useState('loading')
  useEffect(() => {
    let disposed = false
    let purge: (() => void) | undefined
    const target = node.current
    if (!target) return
    void import('plotly.js-cartesian-dist-min').then(async ({ default: plotly }) => {
      if (disposed) return
      const style = getComputedStyle(target)
      const label = name.replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;')
      const common = { type, y: values, name: label, line: { color: '#a98bff' }, fillcolor: 'rgba(169,139,255,0.24)' }
      const traces = [type === 'violin' ? { ...common, box: { visible: true }, points: false, meanline: { visible: true } }
        : { ...common, boxpoints: 'outliers' }]
      await plotly.newPlot(target, traces, {
        height: 265, margin: { l: 52, r: 14, t: 18, b: 38 },
        paper_bgcolor: 'transparent', plot_bgcolor: 'transparent', showlegend: false,
        font: { color: style.getPropertyValue('--muted').trim(), family: 'Inter, Segoe UI, sans-serif' },
        yaxis: { gridcolor: style.getPropertyValue('--stroke').trim(), zeroline: false },
      }, { responsive: true, displaylogo: false, modeBarButtonsToRemove: ['select2d', 'lasso2d'] })
      purge = () => plotly.purge(target)
      if (disposed) purge()
      else setStatus('ready')
    }).catch(() => { if (!disposed) setStatus('error') })
    return () => { disposed = true; purge?.() }
  }, [name, type, values])
  return <>{status === 'error' && <ErrorNotice error="The distribution plot could not render."/>}
    {status === 'loading' && <Skeleton/>}
    <div ref={node} role="img" aria-label={name + ' ' + type + ' plot'}/></>
}
