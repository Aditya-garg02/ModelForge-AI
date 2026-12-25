import { useQueryClient } from '@tanstack/react-query'
import { Download, Zap } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { asLabel, errorText, fileBody, humanNumber, json, request, saveBlob, useExperiments, useSession } from '../api'
import { Button, DataTable, Empty, ErrorNotice, Field, PageHeading, Panel, Skeleton } from '../components/ui'
import type { Experiment, PredictionResult, Scalar } from '../types'
import { ExperimentSelect } from './experiments'

function resultCsv(result: PredictionResult) {
  const quote = (value: unknown) => '"' + JSON.stringify(value).replaceAll('"', '""') + '"'
  return ['id,prediction,probabilities', ...result.rows.map((item) => [item.id, quote(item.prediction),
    quote(item.probabilities || null)].join(','))].join('\n')
}

function PredictionForm({ experiment }: { experiment: Experiment }) {
  const { token } = useSession()
  const query = useQueryClient()
  const [values, setValues] = useState<Record<string, string>>({})
  const [explain, setExplain] = useState(false)
  const [response, setResponse] = useState<PredictionResult>()
  const [batch, setBatch] = useState<PredictionResult>()
  const [working, setWorking] = useState('')
  const [error, setError] = useState('')
  const [file, setFile] = useState<File>()
  const schema = Object.entries(experiment.schema)
  const prediction = response?.rows[0]

  async function run(work: string, event: FormEvent) {
    event.preventDefault(); setError(''); setWorking(work)
    try {
      const base = '/experiments/' + experiment.id
      if (work === 'batch' && file) {
        setBatch(await request<PredictionResult>(base + '/batch-csv', token, fileBody(file)))
      } else if (work === 'single') {
        const entries: [string, Scalar][] = schema.map(([name, kind]) => [name, !values[name]?.trim() ? null :
          kind === 'number' ? Number(values[name]) : values[name]])
        setResponse(await request<PredictionResult>(base + '/predict', token, json('POST', { features: Object.fromEntries(entries), explain })))
      }
      await query.invalidateQueries({ queryKey: [token, '/overview'] })
    } catch (err) { setError(errorText(err)) } finally { setWorking('') }
  }
  return <div className="stack">
    {error && <ErrorNotice error={error}/>}
    <div className="split"><Panel title="Single prediction" description="Blank values use the fitted pipeline’s missing-value strategy.">
      <form className="stack" onSubmit={(event) => void run('single', event)}>
        <div className="form-grid">{schema.map(([name, kind]) => <Field key={name} label={name}>
          <input type={kind === 'number' ? 'number' : 'text'} step={kind === 'number' ? 'any' : undefined} value={values[name] || ''}
            onChange={(event) => setValues((current) => ({ ...current, [name]: event.target.value }))}/></Field>)}</div>
        {experiment.demo && experiment.algorithm === 'logistic' && schema.length === 4 && <Button type="button" onClick={() => {
          setValues(Object.fromEntries(schema.map(([name], index) => [name, String([5.1, 3.5, 1.4, 0.2][index])])))
        }}>Use an Iris example</Button>}
        {['classification', 'regression'].includes(experiment.task) && <label className="check">
          <input type="checkbox" checked={explain} onChange={(event) => setExplain(event.target.checked)}/> Show local feature sensitivity
        </label>}
        <div className="actions"><Button type="submit" variant="primary" disabled={Boolean(working)}><Zap size={15}/>
          {working === 'single' ? 'Predicting…' : 'Predict'}</Button></div>
      </form>
    </Panel><Panel title="Prediction result">
      {prediction ? <div className="stack"><div><p className="prediction-value">{Array.isArray(prediction.prediction)
        ? prediction.prediction.map(humanNumber).join(', ') : String(prediction.prediction)}</p>
        <p className="muted">Inference latency · {humanNumber(response?.latency_ms)} ms</p></div>
        {prediction.probabilities && <p className="muted">{experiment.calibration === 'sigmoid'
          ? 'Probabilities use sigmoid calibration fitted on separate training rows. Check the held-out calibration curve before making decisions.'
          : 'Model probabilities are uncalibrated estimates. Validate calibration before using them for decisions.'}</p>}
        {prediction.probabilities && <DataTable columns={['Class', 'Probability']} rows={Object.entries(prediction.probabilities)
          .map(([label, value]) => [label, `${humanNumber(value * 100)}%`])}/>}
        {prediction.explanation?.length && <div className="stack"><p className="muted">The change in output when each input is individually replaced by a missing value.</p>
          <DataTable columns={['Feature', 'Change']} rows={prediction.explanation.map((item) => [item.feature, humanNumber(item.effect)])}/></div>}
        <Button asChild size="small"><Link to={`/workspace/monitoring?run=${experiment.id}`}>Open monitoring</Link></Button>
      </div> : <Empty title="No prediction yet" details="Enter feature values and run inference."/>}
    </Panel></div>
    <Panel title="Batch prediction" description="Upload a CSV with feature headers and up to 1,000 rows.">
      <form className="form-bar" onSubmit={(event) => void run('batch', event)}><Field label="Batch CSV">
        <input type="file" accept=".csv" onChange={(event) => setFile(event.target.files?.[0])}/></Field>
        <Button type="submit" disabled={!file || Boolean(working)}>{working === 'batch' ? 'Processing batch…' : 'Run batch'}</Button>
      </form>
      {working === 'batch' && <progress className="progress mt-3" aria-label="Batch processing"/>}
      {batch && <div className="stack mt-4"><div className="actions">
        <p>{batch.count} rows · {humanNumber(batch.latency_ms)} ms</p><Button size="small" onClick={() =>
          saveBlob(new Blob([resultCsv(batch)], { type: 'text/csv' }), 'modelforge-predictions.csv')}><Download size={15}/> Download results</Button>
      </div><DataTable columns={['Row', 'Prediction']} rows={batch.rows.slice(0, 15).map((item, index) =>
        [index + 1, JSON.stringify(item.prediction)])}/></div>}
    </Panel>
  </div>
}
export function PredictionStudio() {
  const all = useExperiments()
  const [params, setParams] = useSearchParams()
  const supported = (all.data || []).filter((exp) => exp.supports_prediction)
  const selected = supported.find((exp) => exp.id === params.get('run')) ||
    supported.find((exp) => exp.demo && exp.algorithm === 'logistic') || supported[0]
  return <>
    <PageHeading title="Prediction Studio" description="Run single or batch inference using the exact saved preprocessing pipeline."/>
    {all.isError && <ErrorNotice error={all.error.message}/>}
    {all.isPending ? <Skeleton/> : selected ? <div className="stack"><Panel><ExperimentSelect rows={supported} selected={selected.id}
      setSelected={(value) => setParams(value ? { run: value } : {})}/><p className="muted">{asLabel(selected.task)} · {selected.demo ? 'Sample model' : 'Workspace model'}</p></Panel>
      <PredictionForm key={selected.id} experiment={selected}/></div> : <Panel><Empty title="No prediction-capable models"/></Panel>}
  </>
}
