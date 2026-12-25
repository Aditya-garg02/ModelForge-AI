import { CloudUpload, Database, Download, Trash2 } from 'lucide-react'
import { useQueryClient } from '@tanstack/react-query'
import { Suspense, lazy, useState, type ChangeEvent } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Scatter, ScatterChart, Tooltip, XAxis, YAxis } from 'recharts'
import { asLabel, download, errorText, fileBody, humanNumber, json, request, useDatasetOptions, useDatasets, useResource, useSession } from '../api'
import { useToast } from '../components/toast'
import { Badge, Button, DataTable, Empty, ErrorNotice, Field, PageHeading, Panel, Skeleton, cx } from '../components/ui'
import type { Dataset, Scalar } from '../types'
import { QualityPanel } from '../components/quality'

const DistributionPlot = lazy(() => import('../components/distribution-plot'))

export function DatasetSelect({ datasets, value, onChange }: {
  datasets: Dataset[]; value: string; onChange: (value: string) => void
}) {
  return <Field label="Dataset"><select value={value} onChange={(event) => onChange(event.target.value)}>
    <option value="">Select a dataset</option>
    {datasets.map((dataset) => <option value={dataset.version_id} key={dataset.version_id}>
      {dataset.name} · v{dataset.version}{dataset.demo ? ' · sample' : ''}
    </option>)}</select></Field>
}

export function DatasetStudio() {
  const { token } = useSession()
  const datasets = useDatasets()
  const query = useQueryClient()
  const toast = useToast()
  const [params, setParams] = useSearchParams()
  const [version, setVersion] = useState('')
  const [dragging, setDragging] = useState(false)
  const [pending, setPending] = useState(false)
  const [error, setError] = useState('')
  const [label, setLabel] = useState<string>()
  const selected = datasets.data?.find((row) => row.id === params.get('dataset')) || datasets.data?.[0]
  const versions = useResource<Dataset[]>(`/datasets/${selected?.id}/versions`, Boolean(selected))
  const data = versions.data?.find((row) => row.version_id === version) || selected
  const [confirm, setConfirm] = useState(false)
  const [compareVersion, setCompareVersion] = useState('')
  const comparison = useResource<{ rows_delta: number; missing_delta: number; duplicate_delta: number;
    added_columns: string[]; removed_columns: string[]; type_changes: {column: string; before: string; after: string}[] }>(
    '/datasets/versions/' + data?.version_id + '/compare/' + compareVersion, Boolean(data && compareVersion))

  async function action(work: () => Promise<unknown>, success?: string) {
    setPending(true); setError('')
    try {
      await work()
      if (success) toast(success)
      await query.invalidateQueries({ queryKey: [token] })
    } catch (err) { setError(errorText(err)) }
    finally { setPending(false) }
  }
  function upload(file?: File, addVersion = false) {
    if (!file || pending) return
    void action(async () => {
      const path = addVersion && selected ? `/datasets/${selected.id}/versions` : '/datasets'
      const result = await request<Dataset>(path, token, fileBody(file))
      setParams({ dataset: result.id }); setVersion(result.version_id)
    }, addVersion ? 'Dataset version saved' : 'Dataset uploaded')
  }
  function chooseFile(event: ChangeEvent<HTMLInputElement>, addVersion = false) {
    upload(event.target.files?.[0], addVersion)
    event.target.value = ''
  }
  return <>
    <PageHeading title="Dataset Studio" description="Upload, validate, and version datasets for your workspace."/>
    {error && <ErrorNotice error={error}/>}
    <div className="split"><div className="stack">
      <Panel title="Upload dataset" description="CSV, XLSX, or JSON records" className="stack">
        <label className={cx('dropzone', dragging && 'dragging')} onDragOver={(event) => { event.preventDefault(); setDragging(true) }}
          onDragLeave={() => setDragging(false)} onDrop={(event) => { event.preventDefault(); setDragging(false); upload(event.dataTransfer.files[0]) }}>
          <CloudUpload size={27}/><strong>{pending ? 'Working…' : 'Choose a file or drag it here'}</strong>
          <input className="file-hidden" aria-label="Upload dataset file" type="file" disabled={pending} accept=".csv,.xlsx,.json"
            autoFocus={params.has('upload')} onChange={chooseFile}/>
        </label>
      </Panel>
      <Panel title="Dataset library" description="Samples are read-only. Import a copy to edit them.">
        {datasets.isPending ? <Skeleton/> : datasets.isError ? <ErrorNotice error={datasets.error.message}/> :
          datasets.data.length ? <div className="dataset-list">{datasets.data.map((item) =>
            <button type="button" className="dataset-option" aria-pressed={selected?.id === item.id} key={item.id} onClick={() => {
              setParams({ dataset: item.id }); setVersion(''); setConfirm(false)
              setLabel(undefined); setCompareVersion('')
            }}><span className="metric-icon violet"><Database size={15}/></span><span><strong>{item.name}</strong>
              <small>{humanNumber(item.profile.rows)} rows · {item.profile.column_count} columns</small></span>
              <Badge tone={item.demo ? 'violet' : 'neutral'}>{item.demo ? 'Sample' : 'v' + item.version}</Badge></button>)}</div> :
          <Empty title="No datasets" details="Upload your first file to begin."/>}
      </Panel>
    </div>
    {data ? <div className="stack"><Panel title={data.name} description={'Version ' + data.version}>
      <div className="score-grid">{Object.entries({ Rows: data.profile.rows, Features: data.profile.column_count,
        Missing: data.profile.missing, Duplicates: data.profile.duplicates, 'Memory (KiB)': data.profile.memory_bytes / 1024 }).map(([key, val]) =>
        <div key={key}>{key}<strong>{humanNumber(val)}</strong></div>)}</div>
      <div className="form-grid mt-4">
        <Field label="Version"><select value={data.version_id} onChange={(event) => setVersion(event.target.value)}>
          {(versions.data || [data]).map((item) => <option value={item.version_id} key={item.version_id}>Version {item.version}</option>)}</select></Field>
        <Field label="Target column"><select disabled={data.demo || pending || data.version_id !== selected?.version_id} value={data.target || ''}
          onChange={(event) => action(() => request('/datasets/' + data.id, token, json('PATCH', { target: event.target.value || null })), 'Target saved')}>
          <option value="">No target selected</option>{data.profile.columns.map((item) => <option key={item.name}>{item.name}</option>)}</select></Field>
      </div>
      {!data.demo && <form className="form-bar mt-3" onSubmit={(event) => {
        event.preventDefault()
        if (label?.trim()) void action(async () => {
          await request('/datasets/' + data.id, token, json('PATCH', { name: label.trim() }))
          setLabel(undefined)
        }, 'Dataset renamed')
      }}><Field label="Dataset name"><input value={label ?? data.name} maxLength={160} onChange={(event) => setLabel(event.target.value)}/></Field>
        <Button type="submit" size="small" disabled={pending || !label?.trim() || label === data.name}>Save name</Button>
      </form>}
      <div className="actions mt-4">
        <Button asChild><Link to={`/workspace/explore?dataset=${data.version_id}`}>Explore data</Link></Button>
        <Button asChild variant="primary"><Link to={`/workspace/training?dataset=${data.version_id}`}>Train a model</Link></Button>
        <Button onClick={() => action(() => download(`/datasets/versions/${data.version_id}/download`, token, data.name + '.csv'))}
          aria-label="Download dataset"><Download size={16}/></Button>
      </div>
      {data.demo && data.source ? <Button className="mt-3" size="small" disabled={pending} onClick={() => action(async () => {
        const imported = await request<Dataset>(`/datasets/samples/${data.source}`, token, json('POST'))
        setParams({ dataset: imported.id }); setVersion('')
      }, 'Sample imported')}>Import sample copy</Button> : <div className="form-grid mt-4">
        <Field label="Add a version"><input type="file" disabled={pending} accept=".csv,.xlsx,.json" onChange={(event) => chooseFile(event, true)}/></Field>
        <div className="actions self-end"><Button variant="destructive" disabled={pending} onClick={() => {
          if (!confirm) { setConfirm(true); return }
          void action(async () => { await request('/datasets/' + data.id, token, json('DELETE')); setParams({}); setConfirm(false) }, 'Dataset removed')
        }}><Trash2 size={14}/>{confirm ? 'Confirm deletion' : 'Delete dataset'}</Button>{confirm &&
          <Button variant="ghost" onClick={() => setConfirm(false)}>Cancel</Button>}</div>
      </div>}
    </Panel>
    <Panel title="Column profile"><DataTable sortable columns={['Column', 'Type', 'Missing', 'Unique']} rows={data.profile.columns.map((item) =>
      [item.name, asLabel(item.kind), item.missing, item.unique])}/></Panel>
    <QualityPanel key={data.version_id + data.target} version={data.version_id}
      target={data.profile.columns.some((column) => column.name === data.target) ? data.target : null}/>
    {Boolean(versions.data && versions.data.length > 1) && <Panel title="Compare dataset versions" className="stack">
      <Field label="Compare against version"><select value={compareVersion} onChange={(event) => setCompareVersion(event.target.value)}>
        <option value="">Choose an earlier version</option>{versions.data?.filter((row) => row.version_id !== data.version_id).map((row) =>
          <option key={row.version_id} value={row.version_id}>Version {row.version}</option>)}
      </select></Field>
      {comparison.isError && <ErrorNotice error={comparison.error.message}/>}
      {comparison.data && <><p>Rows {comparison.data.rows_delta >= 0 ? '+' : ''}{comparison.data.rows_delta} · Missing {comparison.data.missing_delta} · Duplicates {comparison.data.duplicate_delta}</p>
        <p>Added columns · {comparison.data.added_columns.join(', ') || 'None'}</p>
        <p>Removed columns · {comparison.data.removed_columns.join(', ') || 'None'}</p>
        {comparison.data.type_changes.map((change) => <p key={change.column}>{change.column} · {change.before} → {change.after}</p>)}</>}
    </Panel>}</div> : <Panel><Empty title="Select a dataset"/></Panel>}</div>
    {data && <Panel className="mt-4" title="Dataset preview" description="First 12 rows"><DataTable
      columns={data.profile.columns.map((item) => item.name)} rows={data.profile.preview.map((row) =>
        data.profile.columns.map(({ name }) => row[name] == null ? '—' : String(row[name])))}/></Panel>}
  </>
}

type Distribution = { name: string; count: number }[]
type Insight = {
  column: string; numeric: boolean; statistics: Record<string, Scalar>; observations: string[];
  distribution: Distribution; target_distribution: Distribution; target_columns: string[];
  scatter: number[][]; correlation: { columns: string[]; values: (number | null)[][] }; missing: boolean[][];
  box: Record<string, number> | null; distribution_values: number[]
}
const tooltipStyle = { background: 'var(--surface-high)', border: '1px solid var(--stroke)', borderRadius: 8 }
export function DistributionChart({ rows }: { rows: Distribution }) {
  return rows.length ? <ResponsiveContainer width="100%" height={230}><BarChart data={rows} margin={{ left: -18 }}>
    <CartesianGrid vertical={false} stroke="var(--stroke)" strokeDasharray="4 5"/><XAxis dataKey="name" tick={{ fill: 'var(--muted)', fontSize: 11 }}/>
    <YAxis allowDecimals={false} tick={{ fill: 'var(--muted)', fontSize: 11 }}/><Tooltip contentStyle={tooltipStyle} cursor={{ fill: 'var(--surface-high)' }}/>
    <Bar dataKey="count" fill="#a48bf7" radius={[5, 5, 0, 0]}/></BarChart></ResponsiveContainer> : <Empty title="No observations available"/>
}
export function DataExplorer() {
  const [params] = useSearchParams()
  const [selected, setSelected] = useState(params.get('dataset') || '')
  const datasets = useDatasetOptions(selected)
  const [first, setFirst] = useState('')
  const [second, setSecond] = useState('')
  const [chart, setChart] = useState<'histogram' | 'box' | 'violin'>('histogram')
  const data = datasets.data?.find((item) => item.version_id === selected) || (!selected ? datasets.data?.[0] : undefined)
  const numbers = data?.profile.columns.filter((column) => column.kind === 'number') || []
  const search = new URLSearchParams()
  if (first) search.set('x', first)
  if (second && second !== first) search.set('y', second)
  const insights = useResource<Insight>(`/datasets/versions/${data?.version_id}/explore?${search}`, Boolean(data))
  const result = insights.data

  return <>
    <PageHeading title="Data Explorer" description="Inspect distributions, feature relationships, and data quality before training."/>
    <div className="stack"><Panel><div className="form-grid three"><DatasetSelect datasets={datasets.data || []} value={data?.version_id || ''}
      onChange={(value) => { setSelected(value); setFirst(''); setSecond('') }}/><Field label="Feature"><select value={first || result?.column || ''}
      onChange={(event) => { setFirst(event.target.value); if (second === event.target.value) setSecond('') }}>
      <option value="">Automatic</option>{data?.profile.columns.map((item) => <option key={item.name}>{item.name}</option>)}</select></Field>
      <Field label="Compare with"><select value={second} disabled={Boolean(result && !result.numeric)} onChange={(event) => setSecond(event.target.value)}>
        <option value="">No comparison</option>{numbers.filter(({ name }) => name !== (first || result?.column)).map(({ name }) => <option key={name}>{name}</option>)}
      </select></Field></div></Panel>
      {datasets.error && <ErrorNotice error={datasets.error.message}/>}
      {insights.isError && <ErrorNotice error={insights.error.message}/>}
      {data && insights.isPending && <Skeleton/>}
      {!data && !datasets.isPending && <Panel><Empty title="Upload a dataset to explore"/></Panel>}
      {result && <><div className="split equal"><Panel title={'Distribution · ' + result.column} action={result.numeric && (
        <select className="compact" aria-label="Distribution chart" value={chart} onChange={(event) =>
          setChart(event.target.value as 'histogram' | 'box' | 'violin')}>
          <option value="histogram">Histogram</option><option value="box">Box plot</option><option value="violin">Violin plot</option>
        </select>
      )}>
        {result.numeric && chart !== 'histogram' && result.distribution_values.length ?
          <Suspense fallback={<Skeleton/>}><DistributionPlot key={result.column + chart} type={chart} name={result.column}
            values={result.distribution_values}/></Suspense> : <DistributionChart rows={result.distribution}/>}
      </Panel>
        <Panel title="Descriptive statistics"><DataTable columns={['Statistic', 'Value']} rows={Object.entries(result.statistics)
          .map(([key, value]) => [asLabel(key), typeof value === 'number' ? humanNumber(value) : String(value ?? '—')])}/>
          {result.box && <details className="mt-3"><summary>Box plot summary</summary><DataTable columns={['Statistic', 'Value']}
            rows={Object.entries(result.box).map(([key, value]) => [asLabel(key), humanNumber(value)])}/></details>}</Panel></div>
        {result.scatter.length > 0 && second && <Panel title={`${result.column} vs ${second}`}>
          <ResponsiveContainer width="100%" height={260}><ScatterChart><CartesianGrid stroke="var(--stroke)"/>
            <XAxis type="number" dataKey="x" name={result.column}/><YAxis type="number" dataKey="y" name={second}/>
            <Tooltip contentStyle={tooltipStyle}/><Scatter fill="#aa93ff" data={result.scatter.map(([x,y]) => ({ x, y }))}/>
          </ScatterChart></ResponsiveContainer></Panel>}
        <div className="split equal"><Panel title="Observations"><ul className="prose-content">{result.observations.map((item) => <li key={item}>{item}</li>)}</ul>
          {result.target_columns.length > 0 && <p className="muted">Largest numeric target correlations: {result.target_columns.join(', ')}.</p>}</Panel>
          <Panel title="Target distribution"><DistributionChart rows={result.target_distribution}/></Panel></div>
        <div className="split equal"><Panel title="Numeric correlations" description="Pearson correlation · up to 24 features">
          <div className="heatmap" role="img" aria-label="Pearson correlation matrix">{result.correlation.values.map((row, rowIndex) =>
            <div key={rowIndex}>{row.map((value, colIndex) => <span key={colIndex}
              title={`${result.correlation.columns[rowIndex]} / ${result.correlation.columns[colIndex]}: ${humanNumber(value)}`}
              style={value == null ? undefined : { backgroundColor: `color-mix(in srgb, ${value < 0 ? '#51c0de' : '#a681ff'} ${Math.abs(value) * 75}%, var(--surface-high))` }}>
              {value == null ? '·' : value.toFixed(1)}</span>)}</div>)}</div></Panel>
          <Panel title="Missing values" description="First 24 rows · pink cells are missing">
            <div className="heatmap" role="img" aria-label="Missing-value heatmap">{result.missing.map((row, i) => <div key={i}>{row.map((value, j) =>
              <span className={value ? 'missing' : 'present'} title={`Row ${i + 1} · ${data?.profile.columns[j]?.name} · ${value ? 'missing' : 'present'}`} key={j}/>)}</div>)}</div>
          </Panel></div>
      </>}
    </div>
  </>
}
