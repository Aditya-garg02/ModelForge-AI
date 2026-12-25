import { useQueryClient } from '@tanstack/react-query'
import { FlaskConical, Play, XCircle } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { asLabel, errorText, json, request, useDatasetOptions, useResource, useSession } from '../api'
import { useToast } from '../components/toast'
import { Badge, Button, DataTable, Empty, ErrorNotice, Field, PageHeading, Panel, Skeleton } from '../components/ui'
import type { Job, Scalar } from '../types'
import { DatasetSelect } from './data'
import type { Quality } from '../components/quality'

type Kind = 'training' | 'automl' | 'optimization' | 'preprocessing' | 'features'
type Algorithm = { id: string; name: string; params: Record<string, (string | number)[]>; class_weight: boolean }
type Catalog = { tasks: Record<string, Algorithm[]>; metrics: Record<string, string[]> }
type Preview = { input_shape: number[]; output_shape: number[]; source_rows: number; preview: number[][] }
const headings = {
  training: ['Model Training', 'Configure a reproducible training job and save its fitted pipeline.'],
  automl: ['AutoML Studio', 'Compare candidate estimators using validation data and evaluate the winner on a held-out test set.'],
  optimization: ['Hyperparameter Optimization', 'Run a bounded search across estimator parameters using training-fold cross-validation.'],
  preprocessing: ['Preprocessing Studio', 'Preview feature transformations on a sample, then reuse the recipe in a training job.'],
  features: ['Feature Engineering', 'Configure numeric interactions, column drops, and fitted feature selection.'],
}

export function TrainingPage({ kind }: { kind: Kind }) {
  const [params, setParams] = useSearchParams()
  const preset = (() => {
    try { return JSON.parse(sessionStorage.getItem('mf-recipe') || '{}') as Record<string, Scalar | string[]> } catch { return {} }
  })()
  const [dataset, setDataset] = useState(params.get('dataset') || (params.has('recipe') ? String(preset.dataset_version_id || '') : ''))
  const [target, setTarget] = useState(params.has('recipe') ? String(preset.target || '') : '')
  const [task, setTask] = useState(params.has('recipe') ? String(preset.task || 'classification') : 'classification')
  const [algorithm, setAlgorithm] = useState('')
  const [values, setValues] = useState<Record<string, Scalar | string[]>>(params.has('recipe') ? preset : {})
  const [hyper, setHyper] = useState<Record<string, Scalar>>({})
  const [mode, setMode] = useState('quick')
  const [metric, setMetric] = useState('')
  const [search, setSearch] = useState('optuna')
  const [space, setSpace] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [preview, setPreview] = useState<Preview>()
  const [pairs, setPairs] = useState('')
  const { token, account } = useSession()
  const query = useQueryClient()
  const toast = useToast()
  const datasets = useDatasetOptions(dataset)
  const catalog = useResource<Catalog>('/algorithms')
  const runs = useResource<Job[]>('/jobs', true, 3000)
  const jobId = params.get('job')
  const job = useResource<Job>('/jobs/' + jobId, Boolean(jobId), 1000)
  const chosen = datasets.data?.find((item) => item.version_id === dataset)
  const supervised = ['classification', 'regression'].includes(task)
  const selectedTarget = target || (chosen?.profile.columns.some((item) => item.name === chosen.target) ? chosen.target : '') || ''
  const guidance = useResource<Quality>('/datasets/versions/' + dataset + '/quality?target=' + encodeURIComponent(selectedTarget),
    Boolean(dataset && selectedTarget))
  const selectedAlgorithm = (catalog.data?.tasks[task] || []).find((item) => item.id === algorithm)
  const isPreview = kind === 'preprocessing' || kind === 'features'
  const isAuto = kind === 'automl'
  const isTuning = kind === 'optimization'
  const [title, description] = headings[kind]
  const options = ['classification', 'regression', ...(isAuto || isTuning ? [] : ['clustering', 'anomaly', 'reduction'])]
  const features = chosen?.profile.columns.filter((item) => item.name !== selectedTarget) || []
  const field = (key: string, value: Scalar | string[]) => setValues((current) => ({ ...current, [key]: value }))
  const active = job.data?.status === 'running' || job.data?.status === 'queued'
  const elapsed = job.data?.started_at ? Math.max(0, Math.round((
    (job.data.finished_at ? Date.parse(job.data.finished_at) : job.dataUpdatedAt) - Date.parse(job.data.started_at)
  ) / 1000)) : null

  function config() {
    const base = { ...values };
    delete base.interaction_pairs
    const interactionPairs = pairs.trim() ? pairs.trim().split('\n').map((row) => row.split(',').map((item) => item.trim())) :
      values.interaction_pairs || []
    return { ...base, smote: task === 'classification' && Boolean(values.smote),
      interaction_pairs: interactionPairs, task, dataset_version_id: dataset,
      target: supervised ? selectedTarget || null : null,
      algorithm: isAuto || isPreview ? null : algorithm || null, mode: isAuto ? mode : 'manual',
      primary_metric: metric || null, params: isAuto ? {} : hyper, search: isTuning ? search : 'none',
      search_space: isTuning && space.trim() ? JSON.parse(space) : {},
    }
  }

  async function submit(event: FormEvent) {
    event.preventDefault()
    setBusy(true); setError('')
    try {
      const body = config()
      if (isPreview) {
        setPreview(await request<Preview>('/datasets/preprocessing', token, json('POST', body)))
        sessionStorage.setItem('mf-recipe', JSON.stringify(body))
        toast('Recipe preview updated')
      } else {
        const started = await request<Job>('/jobs', token, json('POST', body))
        const next = new URLSearchParams(params)
        next.set('job', started.id); setParams(next)
        toast('Training job queued')
        await query.invalidateQueries({ queryKey: [token, '/jobs'] })
      }
    } catch (err) { setError(errorText(err)) } finally { setBusy(false) }
  }

  async function jobAction(action: 'cancel' | 'retry') {
    if (!jobId) return
    setBusy(true); setError('')
    try {
      const result = await request<Job | { cancel_requested: boolean }>(`/jobs/${jobId}/${action}`, token, json('POST'))
      if ('id' in result) setParams({ job: result.id })
      await job.refetch()
      toast(action === 'cancel' ? 'Cancellation requested' : 'Training job queued')
    } catch (err) { setError(errorText(err)) } finally { setBusy(false) }
  }

  function select(key: string, label: string, fallback: string, choices: [string, string][]) {
    return <Field label={label}><select value={String(values[key] ?? fallback)} onChange={(event) => field(key, event.target.value)}>
      {choices.map(([value, caption]) => <option value={value} key={value}>{caption}</option>)}</select></Field>
  }

  function number(key: string, label: string, fallback: number, min: number, max: number, step = 1) {
    return <Field label={label}><input type="number" min={min} max={max} step={step} required value={Number(values[key] ?? fallback)}
      onChange={(event) => field(key, Number(event.target.value))}/></Field>
  }

  return <>
    <PageHeading title={title} description={description}/>
    {error && <ErrorNotice error={error}/>}
    {datasets.error && <ErrorNotice error={datasets.error.message}/>}
    {catalog.isError && <ErrorNotice error={catalog.error.message}/>}
    <div className="split"><Panel title="Configuration" description={isPreview ? 'The preview fits only its own sample.' : 'Transformations are fitted inside each training and cross-validation split.'}>
      <form className="stack" onSubmit={submit}>
        <div className="form-grid">
          <DatasetSelect datasets={datasets.data || []} value={dataset} onChange={(value) => {
            setDataset(value); setTarget(''); setPairs(''); setValues((all) => ({...all, log_columns: [], drop_columns: [], interaction_pairs: []})); setPreview(undefined)
            if (datasets.data?.find((row) => row.version_id === value)?.source === 'diabetes') {
              setTask('regression'); setAlgorithm(''); setMetric(''); setHyper({})
            }
          }}/>
          <Field label="Task"><select value={task} onChange={(event) => {
            setTask(event.target.value); setAlgorithm(''); setMetric(''); setHyper({})
          }}>{options.map((value) => <option key={value} value={value}>{asLabel(value)}</option>)}</select></Field>
          {supervised && <Field label="Target column"><select value={selectedTarget} required={!isPreview} onChange={(event) => setTarget(event.target.value)}>
            <option value="">Choose a target</option>{chosen?.profile.columns.map(({ name }) => <option key={name}>{name}</option>)}</select></Field>}
          {!isPreview && !isAuto && <Field label="Algorithm"><select required value={algorithm} onChange={(event) => { setAlgorithm(event.target.value); setHyper({}) }}>
            <option value="">Select algorithm</option>{catalog.data?.tasks[task]?.map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}
          </select></Field>}
          {isAuto && <Field label="Mode"><select value={mode} onChange={(event) => setMode(event.target.value)}>
            <option value="quick">Quick</option><option value="balanced" disabled={account.guest}>Balanced</option>
            <option value="advanced" disabled={account.guest}>Advanced</option></select></Field>}
          {!isPreview && supervised && <Field label="Selection metric"><select value={metric} onChange={(event) => setMetric(event.target.value)}>
            <option value="">Default</option>{catalog.data?.metrics[task]?.map((name) => <option key={name} value={name}>{asLabel(name)}</option>)}
          </select></Field>}
        </div>
        {!isPreview && !isAuto && selectedAlgorithm && Object.keys(selectedAlgorithm.params).length > 0 && <div className="form-grid">
          {Object.entries(selectedAlgorithm.params).map(([key, spec]) =>
            typeof spec[0] === 'number' ? <Field label={asLabel(key)} key={key}><input type="number" min={spec[0]} max={spec[1]}
              step={spec.every((value) => typeof value === 'number' && Number.isInteger(value)) ? 1 : 'any'} value={Number(hyper[key] ?? spec[2])}
              onChange={(event) => setHyper({ ...hyper, [key]: event.target.valueAsNumber })}/></Field> :
              <Field label={asLabel(key)} key={key}><select value={String(hyper[key] ?? spec[0])}
                onChange={(event) => setHyper({ ...hyper, [key]: event.target.value })}>{spec.map((value) => <option key={value}>{value}</option>)}</select></Field>)}
        </div>}
        {guidance.data?.suggested_task && <div className="stack">
          <p className="muted">Suggested task · {guidance.data.suggested_task}. Confirm it using the meaning of your target.
            Suggested candidates · {guidance.data.algorithms.map(asLabel).join(', ')}.</p>
          <div className="actions">
            <Button type="button" size="small" onClick={() => {
              setTask(guidance.data!.suggested_task!); setAlgorithm(''); setMetric(''); setHyper({})
            }}>Use suggested task</Button>
            <Button type="button" size="small" onClick={() => setValues((current) => ({ ...current, ...guidance.data!.template }))}>
              Apply preprocessing template
            </Button>
          </div>
        </div>}
        {isAuto && <div className="form-grid">{number('time_budget', 'Time budget in seconds', 60, 10, 180)}
          {number('trials', 'Trials per algorithm', 8, 2, 20)}</div>}
        {isTuning && <><div className="form-grid">
          <Field label="Search method"><select value={search} onChange={(event) => setSearch(event.target.value)}>
            <option value="optuna">Optuna</option><option value="grid">GridSearchCV</option><option value="random">RandomizedSearchCV</option>
          </select></Field>{number('trials', 'Trial limit', 8, 2, 20)}{number('time_budget', 'Time budget in seconds', 60, 10, 180)}
        </div><Field label="Custom search space (optional JSON)"><textarea value={space} onChange={(event) => setSpace(event.target.value)}
          placeholder={'{"C": [0.1, 1, 10]}'}/></Field>{account.guest && <p className="notice"><Link to="/workspace/settings">Sign in to run optimization jobs.</Link></p>}</>}
        <details open={isPreview || params.has('recipe')}><summary>Preprocessing and feature recipe</summary>
          <div className="form-grid mt-3">
            {select('impute', 'Numeric imputation', 'median', [['median', 'Median'], ['mean', 'Mean'], ['most_frequent', 'Mode'], ['knn', 'KNN']])}
            {select('encoding', 'Categorical encoding', 'onehot', [['onehot', 'One-hot'], ['ordinal', 'Ordinal']])}
            {select('scaler', 'Numeric scaling', 'standard', [['standard', 'Standard'], ['minmax', 'Min–max'], ['robust', 'Robust'], ['none', 'Off']])}
            {select('outliers', 'Outlier handling', 'keep', [['keep', 'Keep'], ['clip', 'Clip at fitted 1st/99th percentiles']])}
            {select('selector', 'Feature selector', 'none', [['none', 'Off'], ['pca', 'PCA'], ['correlation', 'Correlation filtering'],
              ...(supervised ? [['kbest', 'SelectKBest'], ['mutual_information', 'Mutual information'], ['rfe', 'RFE']] as [string, string][] : [])])}
            {number('select_k', 'Feature limit', 5, 1, 50)}
            <Field label="Drop features"><select multiple size={Math.min(4, Math.max(2, features.length))}
              value={(values.drop_columns as string[]) || []} onChange={(event) => field('drop_columns', Array.from(event.target.selectedOptions, (option) => option.value))}>
              {features.map(({ name }) => <option key={name}>{name}</option>)}</select></Field>
            <Field label="Signed log transform"><select multiple size={Math.min(4, Math.max(2, features.length))}
              value={(values.log_columns as string[]) || []} onChange={(event) => field('log_columns', Array.from(event.target.selectedOptions, (option) => option.value))}>
              {features.filter((item) => item.kind === 'number').map(({ name }) => <option key={name}>{name}</option>)}</select></Field>
          </div>
          <div className="mt-3"><Field label="Multiply numeric features (one comma-separated pair per line)">
            <textarea value={pairs || (Array.isArray(values.interaction_pairs) ? values.interaction_pairs.join('\n') : '')} onChange={(event) => {
              setPairs(event.target.value); if (!event.target.value) field('interaction_pairs', [])
            }}/></Field></div>
          <label className="check mt-3"><input type="checkbox" checked={values.drop_duplicates !== false}
            onChange={(event) => field('drop_duplicates', event.target.checked)}/>Remove exact duplicate rows</label>
          {selectedAlgorithm?.class_weight && <label className="check mt-3"><input type="checkbox" checked={Boolean(values.class_weight)}
            onChange={(event) => field('class_weight', event.target.checked)}/>Balance class weights</label>}
          {task === 'classification' && <label className="check mt-3">
            <input type="checkbox" checked={Boolean(values.smote)} onChange={(event) => field('smote', event.target.checked)}/>
            Apply SMOTE in training folds (numeric features only)
          </label>}
        </details>
        {supervised && !isPreview && <details><summary>Calibration and candidate comparisons</summary>
          <div className="form-grid mt-3">
            {task === 'classification' && select('calibration', 'Probability calibration', 'none',
              [['none', 'Off'], ['sigmoid', 'Sigmoid · separate calibration partition']])}
            <Field label="Compare feature selectors · up to three"><select multiple size={4}
              value={(values.compare_selectors as string[]) || []} onChange={(event) =>
                field('compare_selectors', Array.from(event.target.selectedOptions, (option) => option.value))}>
              <option value="none">No selector</option><option value="kbest">SelectKBest</option>
              <option value="mutual_information">Mutual information</option><option value="pca">PCA</option>
            </select></Field>
          </div><label className="check mt-3"><input type="checkbox" checked={Boolean(values.ensemble)}
            onChange={(event) => field('ensemble', event.target.checked)}/>Include a bounded voting ensemble</label>
          <p className="muted">Calibration reserves additional rows before model selection. Comparisons share the same splits and are limited to twelve candidates.</p>
        </details>}
        {!isPreview && <details><summary>Reproducibility and data splits</summary>
          <div className="form-grid mt-3">{number('seed', 'Random seed', 42, 0, 2147483647)}
            {supervised && <>{number('folds', 'Cross-validation folds', 3, 2, 5)}{number('test_size', 'Test fraction', .2, .1, .4, .01)}
              {number('validation_size', 'Validation fraction', .2, .1, .4, .01)}</>}</div>
          {task === 'classification' && <label className="check mt-3"><input type="checkbox" checked={values.stratify !== false}
            onChange={(event) => field('stratify', event.target.checked)}/>Stratify classification splits</label>}
        </details>}
        <div className="actions"><Button variant="primary" disabled={busy || !chosen || active || (isTuning && account.guest)}
          type="submit"><Play size={15}/>{busy ? 'Working…' : isPreview ? 'Preview preprocessing' : isTuning ? 'Start search' : 'Start training'}</Button>
          {preview && <Button asChild><Link to="/workspace/training?recipe=1">Use this recipe in training</Link></Button>}</div>
      </form>
    </Panel>
    <div className="stack">{isPreview ? <Panel title="Before and after" description="Summary of the independently fitted preview sample.">
      {preview ? <div className="stack"><div className="score-grid"><div>Source rows<strong>{preview.source_rows}</strong></div>
        <div>Input shape<strong>{preview.input_shape.join(' × ')}</strong></div><div>Output shape<strong>{preview.output_shape.join(' × ')}</strong></div></div>
        <DataTable columns={preview.preview[0]?.map((_, index) => `Feature ${index + 1}`) || []} rows={preview.preview}/></div> :
        <Empty title="No preview yet" details="Choose a dataset and preview the recipe."/>}</Panel> : <>
      <Panel title="Training job" action={job.data && <Badge tone={job.data.status === 'completed' ? 'green' : 'violet'}>{asLabel(job.data.status)}</Badge>}>
        {jobId && job.isPending && <Skeleton/>}{job.isError && <ErrorNotice error={job.error.message}/>}
        {job.data ? <div className="stack"><progress className="progress" max={100} value={job.data.progress} aria-label="Training progress"/>
          <p className="muted">{job.data.progress}% complete{elapsed != null ? ` · ${elapsed}s elapsed` : ''}</p>
          {job.data.error && <ErrorNotice error={job.data.error}/>}
          <pre className="code-block">{job.data.logs.join('\n') || 'Waiting for the training worker.'}</pre>
          <div className="actions">{active && <Button disabled={busy} onClick={() => jobAction('cancel')}><XCircle size={16}/> Request cancellation</Button>}
            {['failed', 'cancelled'].includes(job.data.status) && <Button disabled={busy} onClick={() => jobAction('retry')}>Retry job</Button>}
            {job.data.experiment_id && <Button asChild variant="primary"><Link to={`/workspace/evaluation?run=${job.data.experiment_id}`}>View evaluation</Link></Button>}
          </div></div> : !jobId && <Empty title="No job selected" details="Start a job or open an earlier run."/>}
      </Panel>
      <Panel title="Workspace jobs"><div className="link-list">{runs.data?.length ? runs.data.map((item) =>
        <Button key={item.id} asChild size="small"><Link to={`?job=${item.id}`}><FlaskConical size={14}/>{new Date(item.created_at).toLocaleString()} · {asLabel(item.status)}</Link></Button>) :
        <Empty title="No previous jobs"/>}</div></Panel>
    </>}</div></div>
  </>
}
