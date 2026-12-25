import { useQueryClient } from '@tanstack/react-query'
import { Download, KeyRound, RadioTower } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { apiBase, asLabel, download, errorText, humanNumber, json, request, useExperiments, useResource, useSession } from '../api'
import { useToast } from '../components/toast'
import { Badge, Button, DataTable, Empty, ErrorNotice, Field, PageHeading, Panel, Skeleton } from '../components/ui'
import type { Metric, Prediction, RegisteredModel } from '../types'
import { DistributionChart } from './data'
import { ExperimentSelect, Scores } from './experiments'

type Deploy = { id: string; name: string; version: number; experiment_id: string; active: boolean; threshold: number | null }
type ApiKey = { id: string; name: string; created_at: string; expires_at: string | null }
type MonitoringSnapshot = { id: string; created_at: string; threshold: number; alerts: string[]; sample: number }
type Monitor = {
  predictions: number; latency_ms: number; error_rate: number; sample: number; labelled: number; performance: Metric | null
  distribution: Record<string, number>; recent: (Prediction & { label: string | null })[]
  drift: { feature: string; missing_rate: number; method?: string; score?: number; ks_pvalue?: number; alert?: boolean }[]
}

function useAction() {
  const { token } = useSession()
  const query = useQueryClient()
  const toast = useToast()
  const [error, setError] = useState('')
  const [pending, setPending] = useState(false)
  async function run(work: () => Promise<unknown>, message?: string) {
    setPending(true); setError('')
    try {
      await work()
      if (message) toast(message)
      await query.invalidateQueries({ queryKey: [token] })
    } catch (err) { setError(errorText(err)) } finally { setPending(false) }
  }
  return { token, error, pending, run }
}

export function ModelRegistry() {
  const { token, error, pending, run } = useAction()
  const registry = useResource<RegisteredModel[]>('/models')
  const experiments = useExperiments()
  const [params, setParams] = useSearchParams()
  const [name, setName] = useState('')
  const [purpose, setPurpose] = useState('')
  const [existing, setExisting] = useState('')
  const [confirm, setConfirm] = useState('')
  const id = params.get('run') || experiments.data?.[0]?.id || ''
  function register(event: FormEvent) {
    event.preventDefault()
    void run(async () => {
      await request('/models', token, json('POST', { experiment_id: id, name: name.trim() || 'Registered model',
        model_id: existing || null, ...(purpose.trim() ? { intended_use: purpose.trim() } : {}) }))
      setName(''); setPurpose(''); setExisting('')
    }, existing ? 'Model version registered' : 'Model registered')
  }
  return <>
    <PageHeading title="Model Registry" description="Version fitted pipelines and manage promotion, export, and serving."/>
    {error && <ErrorNotice error={error}/>}
    {registry.isError && <ErrorNotice error={registry.error.message}/>}
    <div className="stack"><Panel title="Register an experiment"><form className="stack" onSubmit={register}>
      <div className="form-grid"><ExperimentSelect rows={experiments.data || []} selected={id} setSelected={(value) => setParams(value ? { run: value } : {})}/>
        <Field label="Register to"><select value={existing} onChange={(event) => setExisting(event.target.value)}>
          <option value="">New model</option>{registry.data?.filter((model) => !model.demo).map((model) =>
            <option value={model.id} key={model.id}>{model.name}</option>)}</select></Field>
        {!existing && <><Field label="Model name"><input value={name} maxLength={120} required onChange={(event) => setName(event.target.value)}/></Field>
          <Field label="Intended use"><input value={purpose} maxLength={2500} onChange={(event) => setPurpose(event.target.value)}/></Field></>}
      </div><div className="actions"><Button type="submit" variant="primary" disabled={!id || pending}>Register model</Button></div>
    </form></Panel>
    {registry.isPending && <Skeleton/>}
    {registry.data?.length === 0 && <Panel><Empty title="No registered models"/></Panel>}
    {registry.data?.map((model) => <Panel key={model.id} title={model.name} description={model.intended_use}
      action={model.demo ? <Badge tone="violet">Sample</Badge> : <Button size="small" variant="destructive" disabled={pending} onClick={() => {
        if (confirm !== model.id) { setConfirm(model.id); return }
        void run(() => request('/models/' + model.id, token, json('DELETE')), 'Model removed')
      }}>{confirm === model.id ? 'Confirm deletion' : 'Delete model'}</Button>}>
      <div className="stack">{model.versions.map((version, index) => <details key={version.id} open={index === 0}>
        <summary>Version {version.version} · {asLabel(version.task)}{version.alias ? ' · ' + asLabel(version.alias) : ''}</summary>
        <div className="stack mt-3"><p className="muted">{version.dataset} · dataset version {version.dataset_version} · {version.limitation}</p>
          <Scores metrics={version.metrics}/><div className="actions">
            <Button size="small" asChild><Link to={`/workspace/evaluation?run=${version.experiment_id}`}>View evaluation</Link></Button>
            <Button size="small" disabled={pending} onClick={() => run(() => download('/models/'+model.id+'/card',token,'model-card.json'))}>Download model card</Button>
            <Button size="small" disabled={pending} onClick={() => run(() => download(`/experiments/${version.experiment_id}/artifact`, token,
              `model-v${version.version}.joblib`))}><Download size={14}/> Export artifact</Button>
            {version.deployable && !model.demo && <Button size="small" asChild><Link to={`/workspace/deploy?version=${version.id}`}>Deploy version</Link></Button>}
          </div>
          {!model.demo && <div className="inline-select"><Field label="Version alias"><select value={version.alias || ''} disabled={pending}
            onChange={(event) => run(() => request('/models/versions/' + version.id, token, json('PATCH', { alias: event.target.value || null })), 'Alias updated')}>
            <option value="">Unassigned</option><option value="champion">Champion</option><option value="challenger">Challenger</option>
          </select></Field></div>}
          <details><summary>Input schema</summary><DataTable columns={['Field', 'Type']} rows={Object.entries(version.schema)}/></details>
        </div>
      </details>)}</div>
    </Panel>)}</div>
  </>
}

export function DeploymentCenter() {
  const { token, error, pending, run } = useAction()
  const models = useResource<RegisteredModel[]>('/models')
  const deployments = useResource<Deploy[]>('/deployments')
  const keys = useResource<ApiKey[]>('/keys')
  const history = useResource<{id: string; action: string; subject: string; time: string}[]>('/activity')
  const [params] = useSearchParams()
  const [version, setVersion] = useState(params.get('version') || '')
  const [keyName, setKeyName] = useState('')
  const [secret, setSecret] = useState('')
  const [selected, setSelected] = useState('')
  const [language, setLanguage] = useState('cURL')
  const [servingThreshold, setServingThreshold] = useState('')
  const [testKey, setTestKey] = useState('')
  const [testBody, setTestBody] = useState('')
  const [testOutput, setTestOutput] = useState('')
  const options = (models.data || []).filter((model) => !model.demo).flatMap((model) => model.versions
    .filter((item) => item.deployable).map((item) => ({ ...item, name: model.name })))
  const current = deployments.data?.find((item) => item.id === selected) || deployments.data?.find((item) => item.active)
  const activeVersion = options.find((item) => item.experiment_id === current?.experiment_id)
  const body = JSON.stringify({ features: Object.fromEntries(Object.entries(activeVersion?.schema || {})
    .map(([name, type]) => [name, type === 'number' ? 0 : 'example'])) })
  const endpoint = new URL(apiBase + '/inference/' + current?.id, window.location.origin).href
  const examples: Record<string, string> = {
    cURL: `curl -X POST "${endpoint}/predict" -H "X-API-Key: YOUR_KEY" -H "Content-Type: application/json" --json '${body}'`,
    JavaScript: `const result = await fetch("${endpoint}/predict", {\n  method: "POST",\n  headers: { "X-API-Key": "YOUR_KEY", "Content-Type": "application/json" },\n  body: JSON.stringify(${body})\n})\nconsole.log(await result.json())`,
    Python: `import requests\n\nresponse = requests.post(\n    "${endpoint}/predict",\n    headers={"X-API-Key": "YOUR_KEY"},\n    json=${body}, timeout=20,\n)\nresponse.raise_for_status()\nprint(response.json())`,
  }
  return <>
    <PageHeading title="Deployment Center" description="Activate a registered model version behind the ModelForge API."/>
    {error && <ErrorNotice error={error}/>}
    <div className="split"><div className="stack"><Panel title="Activate a version" description="Activation serves this model from the current ModelForge backend.">
      <div className="form-bar"><Field label="Model version"><select value={version} onChange={(event) => setVersion(event.target.value)}>
        <option value="">Select a version</option>{options.map((item) => <option value={item.id} key={item.id}>{item.name} · v{item.version}</option>)}
      </select></Field><Button disabled={pending || !version} variant="primary" onClick={() => run(async () => {
        const output = await request<{ id: string }>('/deployments/' + version, token,
          json('PUT', {threshold: servingThreshold ? Number(servingThreshold) : null}))
        setSelected(output.id)
      }, 'Deployment activated')}><RadioTower size={15}/> Activate</Button></div>
      <Field label="Binary serving threshold · optional"><input type="number" min={0.01} max={0.99} step={0.01}
        value={servingThreshold} onChange={(event) => setServingThreshold(event.target.value)}/></Field>
      <p className="muted">Choose thresholds using validation data. <Link to="/workspace/settings">Manage independent approval in Settings.</Link></p>
    </Panel><Panel title="Deployments">
      {deployments.isError && <ErrorNotice error={deployments.error.message}/>}
      {deployments.data?.length ? <DataTable columns={['Model', 'Status', 'Actions']} rows={deployments.data.map((item) =>
        [`${item.name} · v${item.version}`, <Badge key={item.id} tone={item.active ? 'green' : 'neutral'}>{item.active ? 'Active' : 'Inactive'}</Badge>,
          item.active && <div className="actions" key={item.id + 'actions'}><Button size="small" onClick={() => setSelected(item.id)}>API examples</Button>
            <Button size="small" disabled={pending} onClick={() => run(async () => {
              await request('/deployments/' + item.id, token, json('DELETE')); setSelected('')
            }, 'Deployment deactivated')}>Deactivate</Button></div>])}/> : <Empty title="No deployments yet"/>}
    </Panel>{current?.active && <Panel title={current.name + ' API'} className="stack">
      <div className="segmented">{Object.keys(examples).map((item) => <button key={item} aria-pressed={item === language}
        onClick={() => setLanguage(item)}>{item}</button>)}</div>
      <pre className="code-block">{examples[language]}</pre>
      <Button size="small" disabled={pending} onClick={() => run(
        () => navigator.clipboard.writeText(examples[language]), 'Inference example copied',
      )}>Copy inference example</Button>
      <DataTable columns={['Method', 'Route']} rows={['info', 'schema', 'health', 'predict', 'batch'].map((suffix) =>
        [['info', 'schema', 'health'].includes(suffix) ? 'GET' : 'POST', '/' + suffix])}/>
      <details><summary>Interactive API playground</summary><form className="stack mt-3" onSubmit={(event) => {
        event.preventDefault(); void run(async () => {
          const payload = JSON.parse(testBody || body)
          const output = await request('/inference/'+current.id+'/predict', '',
            {...json('POST',payload), headers:{'X-API-Key':testKey}})
          setTestOutput(JSON.stringify(output,null,2))
        })
      }}><Field label="Playground API key"><input type="password" autoComplete="off" required value={testKey}
        onChange={(event) => setTestKey(event.target.value)}/></Field>
        <Field label="Playground JSON request"><textarea value={testBody || body} onChange={(event) => setTestBody(event.target.value)}/></Field>
        <Button disabled={pending}>Send test request</Button>
        {testOutput && <pre className="code-block">{testOutput}</pre>}
      </form></details>
    </Panel>}</div>
    <Panel title="Workspace API keys" description="Keys authorize inference for active versions in this workspace." className="stack">
      <form className="form-bar" onSubmit={(event) => {
        event.preventDefault()
        void run(async () => {
          const result = await request<{ key: string }>('/keys', token, json('POST', { name: keyName.trim() }))
          setSecret(result.key); setKeyName('')
        }, 'API key created')
      }}><Field label="Key name"><input required maxLength={100} value={keyName} onChange={(event) => setKeyName(event.target.value)}/></Field>
        <Button disabled={pending} type="submit"><KeyRound size={15}/> Create key</Button></form>
      {secret && <div className="stack"><p className="notice">Copy this key now. It appears once.</p><pre className="code-block">{secret}</pre>
        <Button size="small" onClick={() => setSecret('')}>Hide key</Button></div>}
      <p className="muted">New keys expire after 30 days. Guest keys also require an unexpired guest session.</p>
      {keys.data?.length ? <DataTable columns={['Key', 'Expires', 'Action']} rows={keys.data.map((key) => [key.name,
        key.expires_at ? new Date(key.expires_at).toLocaleString() : 'Legacy key · revoke and replace',
        <Button key={key.id} size="small" variant="destructive" disabled={pending} onClick={() =>
          run(() => request('/keys/' + key.id, token, json('DELETE')), 'Key revoked')}>Revoke</Button>])}/> :
        <Empty title="No API keys"/>}
    </Panel>
    <Panel title="Deployment and model history" className="mt-4">
      {history.isError && <ErrorNotice error={history.error.message}/>}
      <DataTable columns={['Time', 'Action', 'Subject']} rows={(history.data || []).filter((row) =>
        row.action.startsWith('deployment.') || row.action.startsWith('model.') || row.action.startsWith('key.')
      ).map((row) => [new Date(row.time).toLocaleString(), asLabel(row.action), row.subject])}/>
    </Panel></div>
  </>
}

export function MonitoringPage() {
  const { token, error, pending, run } = useAction()
  const experiments = useExperiments()
  const [params, setParams] = useSearchParams()
  const [threshold, setThreshold] = useState(.2)
  const [prediction, setPrediction] = useState('')
  const [label, setLabel] = useState('')
  const options = (experiments.data || []).filter((exp) => exp.supports_prediction)
  const current = options.find((exp) => exp.id === params.get('run')) || options[0]
  const view = useResource<Monitor>(`/monitoring/${current?.id}?threshold=${threshold}`, Boolean(current), 5000)
  const snapshots = useResource<MonitoringSnapshot[]>(`/monitoring/${current?.id}/snapshots`, Boolean(current))
  const data = view.data
  return <>
    <PageHeading title="Model Monitoring" description="Inspect request outcomes, feature drift, and performance on labelled predictions."/>
    {error && <ErrorNotice error={error}/>}
    {view.isError && <ErrorNotice error={view.error.message}/>}
    <div className="stack"><Panel><div className="form-bar">
      <ExperimentSelect rows={options} selected={current?.id || ''} setSelected={(value) => {
        setParams(value ? { run: value } : {}); setPrediction(''); setLabel('')
      }}/>
      <Field label="Drift alert threshold"><input type="number" value={threshold} min={0.01} max={1} step={0.01}
        onChange={(event) => { if (event.target.validity.valid && event.target.valueAsNumber > 0) setThreshold(event.target.valueAsNumber) }}/></Field>
      <Button disabled={!current || pending} onClick={() => run(() =>
        download(`/monitoring/${current?.id}/export?threshold=${threshold}`, token, 'modelforge-monitoring.json'))}><Download size={15}/> Export</Button>
    </div></Panel>
    {data ? <><Panel title="Request metrics" description={`Drift, latency, and performance use up to ${data.sample} recent successful rows.`}>
      <Scores metrics={{ predictions: data.predictions, latency_ms: data.latency_ms, error_rate: data.error_rate, labelled: data.labelled }}/>
    </Panel>
    <Panel title="Captured monitoring snapshots" description="Save the current sample and drift alert threshold." className="stack"
      action={<Button size="small" disabled={pending || !current || !data.sample} onClick={() => run(() =>
        request(`/monitoring/${current?.id}/snapshots?threshold=${threshold}`, token, json('POST')), 'Monitoring snapshot saved')}>
        Save snapshot
      </Button>}>
      {snapshots.isError && <ErrorNotice error={snapshots.error.message}/>}
      {snapshots.data?.length ? <DataTable columns={['Recorded', 'Sample size', 'Threshold', 'Alerts']}
        rows={snapshots.data.map((item) => [new Date(item.created_at).toLocaleString(), item.sample, item.threshold,
          item.alerts.join(', ') || 'None'])}/> : <Empty title="No monitoring snapshots"/>}
    </Panel>
    <div className="split equal"><Panel title="Feature drift" description="At least 10 observations are required. The reference is the saved dataset version.">
      {data.drift.length ? <DataTable columns={['Feature', 'Missing', 'Method', 'Score', 'KS p-value', 'Alert']} rows={data.drift.map((item) =>
        [item.feature, humanNumber(item.missing_rate), item.method || '—', humanNumber(item.score),
          humanNumber(item.ks_pvalue), item.alert ? 'Threshold exceeded' : ''])}/> : <Empty title="Waiting for more predictions"/>}
    </Panel><Panel title="Prediction distribution"><DistributionChart rows={Object.entries(data.distribution).map(([name, count]) => ({ name, count }))}/></Panel></div>
    <Panel title="Labelled performance" className="stack">
      {data.performance ? <Scores metrics={data.performance}/> : <Empty title="No ground-truth labels recorded"/>}
      {data.recent.length > 0 && current && ['classification', 'regression'].includes(current.task) &&
        <form className="form-bar" onSubmit={(event) => {
          event.preventDefault()
          void run(async () => {
            await request(`/monitoring/predictions/${prediction}/label`, token, json('PUT', {
              label: current.task === 'regression' ? Number(label) : label,
            }))
            setLabel('')
          }, 'Ground-truth label recorded')
        }}><Field label="Recent prediction"><select value={prediction} onChange={(event) => setPrediction(event.target.value)} required>
          <option value="">Select a prediction</option>{data.recent.map((item) => <option key={item.id} value={item.id}>
            {item.id.slice(0, 7)} · {JSON.stringify(item.prediction)}{item.label ? ' · labelled' : ''}</option>)}</select></Field>
          <Field label="Ground-truth value"><input type={current.task === 'regression' ? 'number' : 'text'} step="any" required value={label}
            onChange={(event) => setLabel(event.target.value)}/></Field><Button disabled={pending} type="submit">Save label</Button>
        </form>}
      <Button asChild><Link to="/workspace/training">Start a retraining run</Link></Button>
      <p className="muted">Train with a validated labelled dataset, review the evaluation, then explicitly register and promote the version.</p>
    </Panel></> : current && view.isPending ? <Skeleton/> : null}
    </div>
  </>
}
