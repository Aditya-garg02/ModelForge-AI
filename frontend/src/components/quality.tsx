import { useState } from 'react'
import { download, useResource, useSession } from '../api'
import { Button, ErrorNotice, Panel, Skeleton } from './ui'

export type Quality = {
  score: number; score_basis: string; suggested_task: string | null; task_guidance: string;
  recommendations: string[]; warnings: string[]; algorithms: string[]; limitations: string;
  template: { impute: string; encoding: string; scaler: string; outliers: string }
}

export function QualityPanel({ version, target }: { version: string; target: string | null }) {
  const { token } = useSession()
  const path = '/datasets/versions/' + version + '/quality' + (target ? '?target=' + encodeURIComponent(target) : '')
  const quality = useResource<Quality>(path)
  const [error, setError] = useState('')
  const [pending, setPending] = useState(false)
  return <Panel title="Data quality guidance" className="stack">
    {quality.isPending ? <Skeleton/> : quality.isError ? <ErrorNotice error={quality.error.message}/> : <>
      <p><strong>{quality.data.score}/100</strong> · Descriptive quality score</p>
      <p className="muted">{quality.data.score_basis}</p>
      {quality.data.suggested_task && <p>Suggested task · {quality.data.suggested_task}. {quality.data.task_guidance}</p>}
      {[...quality.data.warnings, ...quality.data.recommendations].map((text) => <p className="notice" key={text}>{text}</p>)}
      <p className="muted">{quality.data.limitations}</p>
      <Button disabled={pending} onClick={async () => {
        setPending(true); setError('')
        try { await download(path + (target ? '&' : '?') + 'report=true', token, 'data-quality.json') }
        catch (err) { setError(err instanceof Error ? err.message : 'Report download failed.') }
        finally { setPending(false) }
      }}>Download quality report</Button>
    </>}
    {error && <ErrorNotice error={error}/>}
  </Panel>
}
