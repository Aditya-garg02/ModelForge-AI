import { useState } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { errorText, json, request, useExperiments, useResource, useSession } from '../api'
import { Button, DataTable, ErrorNotice, Field, Panel } from './ui'

type Schedule = {id: string; experiment_id: string; interval_minutes: number; threshold: number; enabled: boolean; next_run: string}
type Notice = {id: string; subject: string; read: boolean; created_at: string;
  details: {status?: string; alerts?: string[]; error?: string}}

export function MonitoringOperations() {
  const {token, account} = useSession()
  const query = useQueryClient()
  const experiments = useExperiments()
  const schedules = useResource<Schedule[]>('/operations/schedules', !account.guest)
  const notices = useResource<Notice[]>('/operations/notifications', !account.guest)
  const [experiment, setExperiment] = useState('')
  const [minutes, setMinutes] = useState(60)
  const [threshold, setThreshold] = useState(0.2)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  async function run(work: () => Promise<unknown>) {
    setBusy(true); setError('')
    try { await work(); await query.invalidateQueries({queryKey:[token]}) }
    catch (err) {setError(errorText(err))} finally {setBusy(false)}
  }
  if (account.guest) return null
  const canEdit = account.role !== 'reviewer'
  return <div className="stack mt-4" id="notifications">
    {error && <ErrorNotice error={error}/>}
    <Panel title="Scheduled drift monitoring" description="Checks run while the free API is awake. An overdue check resumes after the service wakes. Alerts are delivered to this workspace's in-app inbox.">
      {canEdit && <form className="stack" onSubmit={(event) => {
        event.preventDefault(); void run(() => request('/operations/schedules',token,
          json('POST',{experiment_id:experiment,interval_minutes:minutes,threshold,enabled:true})))
      }}><div className="form-grid"><Field label="Experiment to monitor"><select required value={experiment}
        onChange={(event) => setExperiment(event.target.value)}><option value="">Choose an experiment</option>
        {experiments.data?.filter((item) => item.supports_prediction).map((item) => <option key={item.id} value={item.id}>{item.name}</option>)}
        </select></Field><Field label="Monitoring interval in minutes"><input type="number" min={15} max={1440} required
          value={minutes} onChange={(event) => setMinutes(event.target.valueAsNumber)}/></Field>
        <Field label="Scheduled drift threshold"><input type="number" min={0.01} max={1} step={0.01} required
          value={threshold} onChange={(event) => setThreshold(event.target.valueAsNumber)}/></Field></div>
        <Button disabled={busy || !experiment}>Save monitoring schedule</Button></form>}
      <DataTable columns={['Experiment', 'Interval', 'Next check', 'Actions']} rows={(schedules.data || []).map((row) =>
        [experiments.data?.find((item) => item.id === row.experiment_id)?.name || row.experiment_id, row.interval_minutes+' min',
          row.enabled ? new Date(row.next_run).toLocaleString() : 'Paused', canEdit ? <div className="actions" key={row.id}>
            <Button disabled={busy} onClick={() => run(() => request('/operations/schedules/'+row.id+'/run',token,json('POST')))}>Run now</Button>
            <Button disabled={busy} onClick={() => run(() => request('/operations/schedules',token,json('POST',{
              experiment_id:row.experiment_id, interval_minutes:row.interval_minutes, threshold:row.threshold,enabled:!row.enabled,
            })))}>{row.enabled ? 'Pause' : 'Resume'}</Button></div> : 'Read only'])}/>
    </Panel>
    <Panel title="Notifications and delivery history" description="Workspace-scoped monitoring alerts and failed checks. Retained for 30 days.">
      <DataTable columns={['Time', 'Notification', 'Delivery', 'Details', 'Status']} rows={(notices.data || []).map((row) =>
        [new Date(row.created_at).toLocaleString(),row.subject,row.details.status || 'delivered',
          row.details.alerts?.join(', ') || row.details.error || '—', row.read ? 'Read' : <Button key={row.id} disabled={busy}
            onClick={() => run(() => request('/operations/notifications/'+row.id+'/read',token,json('POST')))}>Mark read</Button>])}/>
      {!notices.data?.length && <p className="muted">No monitoring notifications yet.</p>}
    </Panel>
  </div>
}
