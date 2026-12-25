import { useQueryClient } from '@tanstack/react-query'
import { useReducedMotion } from 'framer-motion'
import { Download, FlaskConical, Play } from 'lucide-react'
import { useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { Bar, BarChart, CartesianGrid, Line, LineChart, ResponsiveContainer, Scatter, ScatterChart, Tooltip, XAxis, YAxis } from 'recharts'
import { asLabel, download, errorText, humanNumber, json, request, useExperiments, useResource, useSession } from '../api'
import { useToast } from '../components/toast'
import { Badge, Button, DataTable, Empty, ErrorNotice, Field, PageHeading, Panel, Skeleton } from '../components/ui'
import type { Experiment, Job, Metric } from '../types'
import { DistributionChart } from './data'

type Kind = 'evaluation' | 'experiments' | 'explain' | 'reports'
const headings = {
  evaluation: ['Model Evaluation', 'Review performance, validation comparisons, and diagnostic plots.'],
  experiments: ['Experiment Tracker', 'Find, compare, and reproduce saved runs and their configurations.'],
  explain: ['Explainable AI', 'Inspect how model scores respond to changes in input features.'],
  reports: ['Reports', 'Export a real experiment and its metrics, preprocessing recipe, and limitations.'],
}
const tooltip = { background: 'var(--surface-high)', border: '1px solid var(--stroke)', borderRadius: 8 }

export function ExperimentSelect({ rows, selected, setSelected, label = 'Experiment' }: {
  rows: Experiment[]; selected: string; setSelected: (value: string) => void; label?: string
}) {
  return <Field label={label}><select value={selected} onChange={(event) => setSelected(event.target.value)}>
    <option value="">Select an experiment</option>{rows.map((item) => <option key={item.id} value={item.id}>
      {item.name} · {item.demo ? 'Sample' : item.id.slice(0, 8)}
    </option>)}</select></Field>
}

export function Scores({ metrics }: { metrics: Metric }) {
  return Object.keys(metrics).length ? <div className="score-grid">{Object.entries(metrics).map(([key, value]) =>
    <div key={key}>{asLabel(key)}<strong>{humanNumber(value)}</strong></div>)}</div> : <Empty title="No applicable metrics"/>
}

function Curve({ title, points, first, second }: { title: string; points: object[]; first: string; second: string }) {
  return <Panel title={title}><ResponsiveContainer width="100%" height={240}><LineChart data={points}>
    <CartesianGrid stroke="var(--stroke)" strokeDasharray="4 5"/><XAxis dataKey={first} tick={{ fill: 'var(--muted)', fontSize: 11 }}/>
    <YAxis tick={{ fill: 'var(--muted)', fontSize: 11 }} tickFormatter={humanNumber}/><Tooltip contentStyle={tooltip}/>
    <Line dataKey={second} stroke="#a98bff" strokeWidth={2} dot={false}/></LineChart></ResponsiveContainer></Panel>
}

function ProbabilityCurves({ detail }: { detail: Experiment['detail'] }) {
  const [label, setLabel] = useState('')
  const [threshold, setThreshold] = useState(0.5)
  const options = detail.probability_curves ?? []
  const chosen = options.find((item) => item.label === label) ?? options[0]
  const roc = chosen?.roc ?? detail.roc
  const pr = chosen?.pr ?? detail.pr
  const adjusted = detail.threshold_analysis?.find((row) => Math.abs(row.threshold - threshold) < 0.001)
  if (!roc || !pr) return null

  const panels = [
    { title: 'ROC curve', xLabel: 'False positive rate', yLabel: 'True positive rate', points: roc },
    { title: 'Precision–recall curve', xLabel: 'Recall', yLabel: 'Precision', points: pr },
  ]
  return <Panel title="Probability curves" description={
    chosen ? 'Each class is compared with all other classes combined.' :
      detail.positive_class ? `Positive class · ${detail.positive_class}` : undefined
  }>
    {adjusted && <div className="stack mb-4">
      <Field label={'Decision threshold · ' + threshold.toFixed(2)}><input type="range" min={0} max={1} step={0.05}
        value={threshold} onChange={(event) => setThreshold(Number(event.target.value))}/></Field>
      <Scores metrics={{precision: adjusted.precision, recall: adjusted.recall, f1: adjusted.f1}}/>
      <DataTable columns={['Actual / predicted', 'Negative', 'Positive']} rows={[
        ['Negative', ...adjusted.confusion[0]], ['Positive', ...adjusted.confusion[1]],
      ]}/>
      <p className="muted">Explores saved held-out outputs. Choose operational thresholds on separate validation data.
        Activation uses the independently approved threshold when workspace policy requires review. Check calibration and sample size before making decisions.</p>
    </div>}
    {chosen && <div className="form-bar mb-4">
      <Field label="Class for probability curves"><select value={chosen.label} onChange={(event) => setLabel(event.target.value)}>
        {options.map((item) => <option key={item.label}>{item.label}</option>)}
      </select></Field>
      <p className="muted">ROC AUC {humanNumber(chosen.roc_auc)} · Average precision {humanNumber(chosen.average_precision)}</p>
    </div>}
    <div className="split equal">{panels.map(({ title, xLabel, yLabel, points }) => <Panel key={title} title={title}>
      <ResponsiveContainer width="100%" height={240}>
        <LineChart data={points} margin={{ left: 6, right: 18, bottom: 20 }}>
          <CartesianGrid stroke="var(--stroke)" strokeDasharray="4 5"/>
          <XAxis dataKey="x" type="number" domain={[0, 1]} label={{ value: xLabel, position: 'insideBottom', offset: -10 }}/>
          <YAxis dataKey="y" type="number" domain={[0, 1]} label={{ value: yLabel, angle: -90, position: 'insideLeft' }}/>
          <Tooltip contentStyle={tooltip} formatter={(value) => [humanNumber(Number(value)), yLabel]}/>
          <Line name={yLabel} dataKey="y" type="linear" stroke="#a98bff" dot={false} isAnimationActive={false}/>
        </LineChart>
      </ResponsiveContainer>
    </Panel>)}</div>
  </Panel>
}

type ShapResult = {
  output: string; samples: number; baseline: number; prediction: number;
  summary: { feature: string; importance: number }[];
  waterfall: { feature: string; value: number; start: number; effect: number; end: number }[];
  dependence: { x: number; y: number }[]; partial: { x: number; y: number }[];
  category_levels: Record<string, string[]>;
}

function ShapPanel({ exp }: { exp: Experiment }) {
  const { account, token } = useSession()
  const capability = useResource<{ shap: boolean }>('/explain/capabilities')
  const features = Object.keys(exp.schema)
  const [feature, setFeature] = useState(features[0] || '')
  const [label, setLabel] = useState('')
  const [result, setResult] = useState<ShapResult>()
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const valid = ['classification', 'regression'].includes(exp.task) && features.length <= 12
  if (!capability.data?.shap || account.guest || !valid) return null
  return <Panel title="SHAP explanations" description="Approximate feature contributions for a bounded sample of the saved dataset." className="stack">
    <div className="form-bar"><Field label="Dependence feature"><select value={feature} onChange={(event) => {
      setFeature(event.target.value); setResult(undefined)
    }}>{features.map((name) => <option key={name}>{name}</option>)}</select></Field>
    {exp.task === 'classification' && <Field label="Class to explain"><select value={label} onChange={(event) => {
      setLabel(event.target.value); setResult(undefined)
    }}><option value="">First class</option>{exp.classes?.map((item) => <option key={item}>{item}</option>)}</select></Field>}
    <Button disabled={busy || !feature} onClick={async () => {
      setBusy(true); setError('')
      try {
        const query = new URLSearchParams({ feature })
        if (label) query.set('label', label)
        setResult(await request<ShapResult>(`/experiments/${exp.id}/shap?${query}`, token))
      } catch (err) { setError(errorText(err)) } finally { setBusy(false) }
    }}>{busy ? 'Computing explanations…' : 'Compute SHAP'}</Button></div>
    {error && <ErrorNotice error={error}/>}
    {result?.category_levels[feature] && <p className="muted">Category positions · {
      result.category_levels[feature].map((name, index) => index + ' = ' + name).join(' · ')
    }. Contributions group each original input through its fitted transformations.</p>}
    {result && <>
      <p className="muted">{result.output} · {result.samples} samples</p>
      <div className="split equal"><Panel title="SHAP summary">
        <ResponsiveContainer width="100%" height={Math.max(220, features.length * 23)}><BarChart layout="vertical" data={result.summary} margin={{ right: 16 }}>
          <CartesianGrid stroke="var(--stroke)"/><XAxis type="number"/><YAxis type="category" dataKey="feature" width={119}/>
          <Tooltip contentStyle={tooltip}/><Bar name="Mean absolute contribution" dataKey="importance" fill="#a98bff"/>
        </BarChart></ResponsiveContainer></Panel>
        <Panel title="Local waterfall" description={`Baseline ${humanNumber(result.baseline)} · output ${humanNumber(result.prediction)}`}>
          <DataTable columns={['Feature', 'Input', 'Contribution', 'Running output']} rows={result.waterfall.map((row) =>
            [row.feature, humanNumber(row.value), humanNumber(row.effect), humanNumber(row.end)])}/></Panel>
      </div>
      <div className="split equal"><Panel title="SHAP dependence">
        <ResponsiveContainer width="100%" height={220}><ScatterChart><CartesianGrid stroke="var(--stroke)"/>
          <XAxis type="number" dataKey="x" name={feature}/><YAxis type="number" dataKey="y" name="Contribution"/>
          <Tooltip contentStyle={tooltip}/><Scatter data={result.dependence} fill="#a98bff"/>
        </ScatterChart></ResponsiveContainer></Panel>
        <Curve title="Partial dependence" points={result.partial.map(({ x, y }) => ({ feature: x, output: y }))} first="feature" second="output"/>
      </div>
    </>}
  </Panel>
}

function Evaluation({ exp }: { exp: Experiment }) {
  const detail = exp.detail
  const reducedMotion = useReducedMotion()
  return <div className="stack">
    <Panel title={exp.name} description={exp.basis} action={<Badge tone="violet">{asLabel(exp.task)}</Badge>}>
      <Scores metrics={exp.metrics}/>
      {detail.confidence_interval?.metric && <p className="muted">95% bootstrap interval for {asLabel(detail.confidence_interval.metric)}:
        {' '}{humanNumber(detail.confidence_interval.low)}–{humanNumber(detail.confidence_interval.high)}. Sampling uncertainty on this held-out split.</p>}
      {exp.calibration && <p className="muted">Probability calibration: {asLabel(exp.calibration)} · {exp.calibration_rows || 0} reserved calibration rows.</p>}
      <p className="muted">{Object.entries(exp.splits).map(([key, value]) => `${asLabel(key)}: ${value}`).join(' · ')} · {humanNumber(exp.duration)} seconds</p>
    </Panel>
    {Boolean(exp.leaderboard?.length) && <Panel title="Candidate model comparison" description={`Selection metric · ${asLabel(exp.primary_metric || '')}`}>
      <DataTable columns={['Algorithm', 'Train', 'Cross-validation', 'Validation', 'Before tuning', 'Seconds', 'Train–validation gap', 'Transformed features', 'Status']}
        rows={exp.leaderboard!.map((item) => [asLabel(item.algorithm) + (item.selector ? ' · ' + asLabel(item.selector) : ''), humanNumber(item.train), humanNumber(item.cv),
          humanNumber(item.validation), humanNumber(item.baseline), humanNumber(item.duration), humanNumber(item.generalization_gap),
          humanNumber(item.transformed_features), item.error || ((item.candidate_id ? item.candidate_id === exp.selected_candidate : item.algorithm === exp.algorithm) ? 'Selected' : 'Evaluated')])}/>
      <p className="muted">A positive gap can indicate overfitting. Feature count describes transformed input size. Interpret both alongside the metric and model family.</p>
      {exp.leaderboard!.some((row) => row.cv_scores) && <DataTable columns={['Algorithm', 'Fold scores']} rows={
        exp.leaderboard!.filter((row) => row.cv_scores).map((row) => [asLabel(row.algorithm), row.cv_scores!.map(humanNumber).join(' · ')])}/>}
    </Panel>}
    {Boolean(detail.calibration_curve?.length) && <Panel title="Probability calibration" description="Held-out observed frequencies in probability bins. Small bins have substantial sampling uncertainty.">
      <DataTable columns={['Mean predicted probability', 'Observed positive rate', 'Rows']} rows={detail.calibration_curve!.map((row) =>
        [humanNumber(row.predicted), humanNumber(row.observed), row.count])}/>
    </Panel>}
    {Boolean(exp.learning_curve?.length && exp.learning_curve.length > 1) && <Panel title="Learning curve"
      description={`Training and fixed validation scores · ${asLabel(exp.primary_metric || '')}`}>
      <ResponsiveContainer width="100%" height={225}><LineChart data={exp.learning_curve} margin={{ right: 15 }}>
        <CartesianGrid stroke="var(--stroke)" strokeDasharray="4 5"/>
        <XAxis dataKey="rows" type="number" domain={['dataMin', 'dataMax']} tick={{ fill: 'var(--muted)', fontSize: 11 }}/>
        <YAxis tickFormatter={humanNumber} tick={{ fill: 'var(--muted)', fontSize: 11 }}/>
        <Tooltip contentStyle={tooltip} formatter={(value) => typeof value === 'number' ? humanNumber(value) : value}
          labelFormatter={(value) => value + ' training rows'}/>
        <Line name="Training" dataKey="train" stroke="#a98bff" strokeWidth={2} isAnimationActive={!reducedMotion}/>
        <Line name="Validation" dataKey="validation" stroke="#46d6c3" strokeWidth={2} isAnimationActive={!reducedMotion}/>
      </LineChart></ResponsiveContainer>
    </Panel>}
    {Boolean(exp.optimization?.length) && <div className="split equal"><Curve title="Optimization history" points={exp.optimization!.map((item, index) => ({
      trial: index + 1, score: ['mae', 'mse', 'rmse'].includes(exp.primary_metric || '') ? -item.score : item.score,
    }))} first="trial" second="score"/>
      <Panel title="Trial parameters"><DataTable columns={['Algorithm', 'Parameters', 'Score']} rows={exp.optimization!.map((item) =>
        [asLabel(item.algorithm), JSON.stringify(item.params), humanNumber(['mae', 'mse', 'rmse'].includes(exp.primary_metric || '') ? -item.score : item.score)])}/>
        {exp.optimization!.some((item) => item.importance && Object.keys(item.importance).length) && <div className="mt-3">
          <Scores metrics={exp.optimization!.find((item) => item.importance && Object.keys(item.importance).length)!.importance!}/></div>}</Panel></div>}
    {detail.confusion && detail.labels && <div className="split equal">
      <Panel title="Confusion matrix" description="Rows are actual classes. Columns are predicted classes.">
        <DataTable columns={['Actual', ...detail.labels]} rows={detail.confusion.map((row, index) => [detail.labels![index], ...row])}/></Panel>
      {detail.classification && <Panel title="Classification report"><DataTable columns={['Class', 'Precision', 'Recall', 'F1', 'Support']}
        rows={detail.classification.map((row) => [row.label, ...['precision', 'recall', 'f1', 'support'].map((key) => humanNumber(Number(row[key])))])}/></Panel>}
    </div>}
    {detail.points?.length && <div className="split equal">
      <Panel title={exp.task === 'regression' ? 'Actual vs. predicted' : 'Feature projection'}>
        <ResponsiveContainer width="100%" height={240}><ScatterChart><CartesianGrid stroke="var(--stroke)"/>
          <XAxis type="number" dataKey={exp.task === 'regression' ? 'actual' : 'x'}/>
          <YAxis type="number" dataKey={exp.task === 'regression' ? 'predicted' : 'y'}/><Tooltip contentStyle={tooltip}/>
          <Scatter data={detail.points} fill="#a98bff"/></ScatterChart></ResponsiveContainer></Panel>
      {detail.groups?.length ? <Panel title="Group sizes"><DistributionChart rows={detail.groups}/></Panel> :
        exp.task === 'regression' && <Panel title="Prediction residuals"><ResponsiveContainer width="100%" height={240}>
          <ScatterChart><CartesianGrid stroke="var(--stroke)"/><XAxis type="number" dataKey="predicted"/>
            <YAxis type="number" dataKey="residual"/><Tooltip contentStyle={tooltip}/><Scatter data={detail.points} fill="#51d5cb"/>
          </ScatterChart></ResponsiveContainer></Panel>}
    </div>}
    <ProbabilityCurves key={exp.id} detail={detail}/>
  </div>
}

export function ExperimentPage({ kind }: { kind: Kind }) {
  const { token } = useSession()
  const [params, setParams] = useSearchParams()
  const all = useExperiments()
  const [search, setSearch] = useState('')
  const [filter, setFilter] = useState('')
  const [sort, setSort] = useState('latest')
  const [compare, setCompare] = useState('')
  const [error, setError] = useState('')
  const [pending, setPending] = useState(false)
  const [reportShap, setReportShap] = useState(false)
  const toast = useToast()
  const query = useQueryClient()
  const id = params.get('run') || all.data?.[0]?.id || ''
  const info = useResource<Experiment>('/experiments/' + id, Boolean(id))
  const exp = info.data
  const [title, description] = headings[kind]
  const filtered = (all.data || []).filter((item) => (!filter || item.task === filter) &&
    (item.name + ' ' + item.id).toLowerCase().includes(search.trim().toLowerCase())).sort((left, right) =>
    sort === 'speed' ? left.duration - right.duration : sort === 'name' ? left.name.localeCompare(right.name) :
      right.created_at.localeCompare(left.created_at))
  const comparison = all.data?.find((item) => item.id === compare && item.task === exp?.task)
  async function action(work: () => Promise<unknown>, message?: string) {
    setPending(true); setError('')
    try { await work(); if (message) toast(message) }
    catch (err) { setError(errorText(err)) } finally { setPending(false) }
  }
  return <>
    <PageHeading title={title} description={description}/>
    {error && <ErrorNotice error={error}/>}
    {all.isError && <ErrorNotice error={all.error.message}/>}
    {all.isPending && <Skeleton/>}
    {kind === 'experiments' && <Panel title="Saved experiments" className="mb-4">
      <div className="form-grid three mb-3"><Field label="Search experiments"><input value={search} onChange={(event) => setSearch(event.target.value)}/></Field>
        <Field label="Task filter"><select value={filter} onChange={(event) => setFilter(event.target.value)}><option value="">All tasks</option>
          {[...new Set(all.data?.map((item) => item.task))].map((task) => <option key={task} value={task}>{asLabel(task)}</option>)}</select></Field>
        <Field label="Sort by"><select value={sort} onChange={(event) => setSort(event.target.value)}>
          <option value="latest">Newest</option><option value="speed">Duration</option><option value="name">Algorithm</option></select></Field>
      </div><DataTable columns={['Experiment', 'Task', 'Source', 'Duration']} rows={filtered.map((item) => [
        <Link to={`?run=${item.id}`} key={item.id}>{item.name}</Link>, asLabel(item.task), item.demo ? 'Sample' : 'Workspace',
        `${humanNumber(item.duration)} s`,
      ])}/>
    </Panel>}
    {all.data?.length === 0 && <Panel><Empty title="No experiments" details="Complete a training job to populate this page.">
      <Button asChild><Link to="/workspace/training"><FlaskConical size={15}/> Model Training</Link></Button></Empty></Panel>}
    {Boolean(all.data?.length) && <div className="stack"><Panel><div className="form-bar">
      <ExperimentSelect rows={all.data || []} selected={id} setSelected={(value) => setParams(value ? { run: value } : {})}/>
      {kind === 'evaluation' && id && <Button asChild><Link to={`/workspace/registry?run=${id}`}>Register model</Link></Button>}
      {kind === 'evaluation' && exp?.supports_prediction && <Button asChild variant="primary">
        <Link to={`/workspace/predict?run=${id}`}>Try prediction</Link></Button>}
    </div></Panel>
    {info.isPending && <Skeleton/>}{info.isError && <ErrorNotice error={info.error.message}/>}
    {exp && kind === 'evaluation' && <Evaluation exp={exp}/>}
    {exp && kind === 'experiments' && <div className="split equal">
      <Panel title="Run configuration" action={<Button size="small" disabled={pending} onClick={() => action(async () => {
        await request<Job>(`/experiments/${id}/reproduce`, token, json('POST'))
        await query.invalidateQueries({ queryKey: [token, '/jobs'] })
      }, 'Reproduction queued. Follow it in Model Training.')}><Play size={14}/> Reproduce</Button>}>
        <pre className="code-block">{JSON.stringify(exp.config, null, 2)}</pre>
        <details className="mt-3"><summary>Training logs</summary><pre className="code-block">{exp.logs?.join('\n')}</pre></details>
      </Panel>
      <Panel title="Compare a run" description="Select an experiment for the same task. Datasets and splits can differ.">
        <ExperimentSelect label="Comparison experiment" rows={(all.data || []).filter((row) => row.task === exp.task && row.id !== id)}
          selected={comparison?.id || ''} setSelected={setCompare}/>
        {comparison && <div className="mt-3"><DataTable columns={['Metric', exp.name, comparison.name]}
          rows={[...new Set([...Object.keys(exp.metrics), ...Object.keys(comparison.metrics)])].map((key) =>
            [asLabel(key), humanNumber(exp.metrics[key]), humanNumber(comparison.metrics[key])])}/></div>}
      </Panel></div>}
    {exp && kind === 'explain' && <><Panel title="Permutation feature importance" description="Measured on validation data before the final refit.">
      {exp.permutation?.length ? <ResponsiveContainer width="100%" height={Math.max(255, exp.permutation.length * 24)}>
        <BarChart data={exp.permutation} layout="vertical" margin={{ right: 22 }}><CartesianGrid stroke="var(--stroke)"/>
          <XAxis type="number"/><YAxis type="category" dataKey="feature" width={135} tick={{ fill: 'var(--muted)', fontSize: 11 }}/>
          <Tooltip contentStyle={tooltip}/><Bar dataKey="importance" fill="#a98bff"/></BarChart></ResponsiveContainer> :
        <Empty title="Permutation importance is unavailable" details="This diagnostic runs on bounded supervised experiments."/>}
      <p className="muted">The score change after shuffling measures model sensitivity. It does not show whether a feature causes the outcome.</p>
      {exp.supports_prediction && <Button className="mt-3" asChild><Link to={`/workspace/predict?run=${exp.id}`}>Explain a prediction</Link></Button>}
    </Panel><ShapPanel exp={exp} key={exp.id}/></>}
    {exp && kind === 'reports' && <Panel title={exp.name} description={`${exp.basis} · ${asLabel(exp.task)}`} className="stack">
      <label className="check"><input type="checkbox" checked={reportShap} onChange={(event) => setReportShap(event.target.checked)}/>
        Include bounded SHAP analysis · requires the Full profile</label>
      <Scores metrics={exp.metrics}/><div className="actions">{['pdf', 'html', 'csv', 'json'].map((format) => <Button key={format}
        variant={format === 'pdf' ? 'primary' : 'secondary'} disabled={pending} onClick={() => action(() =>
          download(`/experiments/${id}/report/${format}?include_shap=${reportShap}`, token, `modelforge-experiment.${format}`))}><Download size={15}/> {format.toUpperCase()}</Button>)}</div>
    </Panel>}
    </div>}
  </>
}
