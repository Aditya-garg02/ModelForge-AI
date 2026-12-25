import { Activity, AppWindow, Beaker, Box, ChevronRight, Clock3, Database, FlaskConical, Rocket, Sparkles, Zap } from 'lucide-react'
import { useState } from 'react'
import { useReducedMotion } from 'framer-motion'
import { Link } from 'react-router-dom'
import { Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { asLabel, humanNumber, useDatasets, useResource } from '../api'
import { UploadLink } from '../components/shell'
import { Badge, Button, Empty, ErrorNotice, PageHeading, Panel, Skeleton } from '../components/ui'
import type { Job, Overview } from '../types'

const cards = [
  ['Datasets', 'datasets', 'datasets', 'violet', Database, 'Available in this workspace'],
  ['Experiments', 'experiments', 'experiments', 'cyan', FlaskConical, 'Completed training runs'],
  ['Registered models', 'models', 'registry', 'indigo', Box, 'Versioned in the registry'],
  ['Predictions', 'predictions', 'predict', 'teal', Zap, 'Successful inference rows'],
] as const

function dateShort(date: string) {
  return new Intl.DateTimeFormat(undefined, { month: 'short', day: 'numeric' }).format(new Date(date))
}

export default function OverviewPage() {
  const view = useResource<Overview>('/overview', true, 4500)
  const datasets = useDatasets()
  const jobs = useResource<Job[]>('/jobs', true, 4000)
  const [task, setTask] = useState('classification')
  const [tab, setTab] = useState('activity')
  const reducedMotion = useReducedMotion()
  const datasetDistribution = [...(datasets.data || [])].sort((left, right) => right.profile.rows - left.profile.rows)
  const largestDataset = datasetDistribution[0]?.profile.rows || 1
  const rows = view.data?.history.filter((item) => item.task === task) || []
  const series = task === 'classification'
    ? [{ name: 'Accuracy', key: 'accuracy', color: '#a98bff' }, { name: 'Macro F1', key: 'f1_macro', color: '#46d6c3' }]
    : [{ name: 'R²', key: 'r2', color: '#a98bff' }]
  const benchmark = rows.filter((item) => item.metrics[series[0].key] != null).sort((a, b) =>
    (b.metrics[series[0].key] ?? 0) - (a.metrics[series[0].key] ?? 0)).slice(0, 4)
  const points = rows.map((entry, index) => ({ ...entry.metrics, name: `Run ${index + 1}`, algorithm: entry.name }))
  const classificationMin = Math.max(0, Math.min(.75, Math.floor(
    Math.min(1, ...rows.flatMap((row) => series.map(({ key }) => row.metrics[key] ?? 1))) * 10
  ) / 10))
  return <>
    <div className="section-kicker"><AppWindow size={14}/> Workspace</div>
    <PageHeading title="Overview" description="Track datasets, experiments, and models across your machine learning workflow.">
      <Button asChild><Link to="training"><FlaskConical size={16}/> New experiment</Link></Button><UploadLink/>
    </PageHeading>
    {view.isError && <ErrorNotice error={view.error.message}/>}
    <Panel title="Guided demo" className="mb-4" description="Run the workspace with public sample data. Each step uses your real session and saved experiments.">
      <div className="split equal">{[
        ['iris', 'Classification', 'Predict an Iris species from flower measurements. Choose Logistic Regression and target.'],
        ['diabetes', 'Regression', 'Predict the numeric Diabetes sample target. Choose Ridge Regression and target.'],
      ].map(([source, label, description]) => {
        const dataset = datasets.data?.find((row) => row.source === source && row.demo)
        return <div key={source} className="stack"><strong>{label}</strong><p className="muted">{description}</p>
          {dataset && <div className="actions">
            <Button asChild><Link to={'datasets?dataset=' + dataset.id}>1. Inspect sample</Link></Button>
            <Button asChild><Link to={'training?dataset=' + dataset.version_id}>2. Configure training</Link></Button>
          </div>}
          <p className="muted">Open evaluation when training completes, register the model, then use Try prediction.
            Deployment Center activates your version. Model Monitoring records its actual prediction traffic.</p>
        </div>
      })}</div>
      <p className="muted mt-3">Use Settings to reset your guest workspace after completing the demo.</p>
    </Panel>
    <div className="stats-grid">{cards.map(([title, key, route, tone, Icon, description]) =>
      <Link to={route} className="panel stat" key={key}><div className="stat-header"><span className={`metric-icon ${tone}`}><Icon size={17}/></span><ChevronRight size={15} className="stat-chevron"/></div>
        <div className="stat-label">{title}</div><strong className="stat-number">{view.isPending ? '·' : humanNumber(view.data?.counts[key])}</strong>
        <div className="stat-description">{description}</div></Link>)}</div>
    <div className="overview-grid">
      <Panel title="Model performance" description="Held-out test scores from completed experiments." action={
        <select className="compact" aria-label="Performance task" value={task} onChange={(event) => setTask(event.target.value)}>
          <option value="classification">Classification</option><option value="regression">Regression</option>
        </select>
      }>
        {view.isPending ? <Skeleton/> : points.length ? <div className="overview-chart">
          <div className="chart-legend">{series.map((item) => <span key={item.key}><i style={{ background: item.color }}/>{item.name}</span>)}
            {rows.some((item) => item.demo) && <span className="muted sample-note">Includes sample runs</span>}</div>
          <ResponsiveContainer width="100%" height={230}>
            <AreaChart data={points} margin={{ top: 15, right: 12, left: -13, bottom: 0 }}>
              <defs>{series.map((item) => <linearGradient id={item.key} key={item.key} x1="0" x2="0" y1="0" y2="1">
                <stop offset="0%" stopColor={item.color} stopOpacity={.23}/><stop offset="100%" stopColor={item.color} stopOpacity={0}/>
              </linearGradient>)}</defs>
              <CartesianGrid vertical={false} stroke="var(--stroke)" strokeDasharray="4 6"/>
              <XAxis dataKey="name" axisLine={false} tickLine={false} tick={{ fill: 'var(--muted)', fontSize: 12 }} tickMargin={10}/>
              <YAxis tickLine={false} axisLine={false} domain={task === 'classification' ? [classificationMin, 1] : ['auto', 1]}
                tickFormatter={(n) => task === 'classification' ? `${Math.round(n * 100)}%` : humanNumber(n)}
                tick={{ fill: 'var(--muted)', fontSize: 11 }}/>
              <Tooltip contentStyle={{ background: 'var(--surface-high)', border: '1px solid var(--stroke)', borderRadius: 9 }}
                labelFormatter={(label, payload) => payload[0]?.payload.algorithm || label}
                formatter={(value) => typeof value === 'number' ? humanNumber(value) : value}/>
              {series.map((item) => <Area key={item.key} name={item.name} dataKey={item.key} type="linear" stroke={item.color}
                strokeWidth={2.4} isAnimationActive={!reducedMotion}
                dot={{ r: 3, strokeWidth: 1, fill: 'var(--surface)' }} fill={`url(#${item.key})`}/>)}
            </AreaChart>
          </ResponsiveContainer>
        </div> : <Empty title="No completed experiments" details="Run a training job to populate the chart."/ >}
      </Panel>
      <Panel title="Recent activity" className="activity-panel" action={<Activity size={16} className="muted"/>}>
        <div className="segmented activity-tabs" aria-label="Activity view">
          <button aria-pressed={tab === 'activity'} onClick={() => setTab('activity')}>Activity</button>
          <button aria-pressed={tab === 'jobs'} onClick={() => setTab('jobs')}>Training jobs</button>
        </div>
        {tab === 'activity' ? (view.data?.activity.length ? <ul className="activity-list">
          {view.data.activity.slice(0, 4).map((item) => {
            const Icon = item.action.startsWith('training') ? FlaskConical : item.action.startsWith('dataset') ? Database : Box
            return <li key={item.id}><span className="activity-icon"><Icon size={15}/></span><div><strong>{item.subject}</strong>
              <small>{asLabel(item.action.replace('.', ' '))}{item.demo ? ' · Sample' : ''}</small></div><time dateTime={item.time}>{dateShort(item.time)}</time></li>
          })}
        </ul> : <Empty title="No recent activity"/>) : (jobs.data?.length ? <ul className="activity-list">
          {jobs.data.slice(0, 4).map((job) => <li key={job.id}><span className="activity-icon"><Clock3 size={15}/></span>
            <div><Link to={`training?job=${job.id}`}>Training job</Link><small>{job.progress}% complete</small></div><Badge>{asLabel(job.status)}</Badge></li>)}
        </ul> : <Empty title="No workspace jobs"/>)}
        <Link className="panel-link" to="experiments">View experiments <ChevronRight size={15}/></Link>
      </Panel>
    </div>
    <div className="overview-grid lower-grid">
      <Panel title="Top models" description={task === 'classification' ? 'Ranked by held-out accuracy' : 'Ranked by held-out R²'}
        action={<Button asChild size="small"><Link to="evaluation">Evaluate</Link></Button>}>
        {benchmark.length ? <div className="benchmarks">{benchmark.map((entry) => <Link key={entry.id} to={`evaluation?run=${entry.id}`}>
          <span className="metric-icon violet"><Beaker size={15}/></span><span><strong>{entry.name}</strong><small>{entry.demo ? 'Sample experiment' : 'Workspace experiment'}</small></span>
          <strong>{humanNumber(entry.metrics[series[0].key])}</strong></Link>)}</div> : <Empty title="No scores for this task"/>}
      </Panel>
      <Panel title="Workspace summary" description="Live inventory and runtime data">
        <dl className="summary-list"><div><dt><Rocket size={16}/> Active deployments</dt><dd>{humanNumber(view.data?.counts.deployed)}</dd></div>
          <div><dt><Clock3 size={16}/> Total training time</dt><dd>{view.data ? `${humanNumber(view.data.duration)} s` : '—'}</dd></div>
          <div><dt><Database size={16}/> Dataset rows</dt><dd>{humanNumber(datasets.data?.reduce((sum, d) => sum + d.profile.rows, 0))}</dd></div>
          <div><dt><Sparkles size={16}/> Workspace training jobs</dt><dd>{humanNumber(view.data?.counts.jobs)}</dd></div>
        </dl>
      </Panel>
    </div>
    {Boolean(datasets.data?.length) && <Panel title="Dataset distribution" description="Row counts in the latest dataset versions">
      <div className="dataset-distribution">
        {datasetDistribution.slice(0, 10).map((dataset) =>
          <Link key={dataset.id} to={`datasets?dataset=${dataset.id}`} className="dataset-distribution-row">
            <span>{dataset.name}</span>
            <span className="dataset-distribution-track">
              <i style={{ width: `${dataset.profile.rows * 100 / largestDataset}%` }}/>
            </span>
            <strong>{humanNumber(dataset.profile.rows)}</strong>
          </Link>)}
      </div>
    </Panel>}
  </>
}
