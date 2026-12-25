import { useState, type FormEvent } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { apiDocs, errorText, json, request, useSession } from '../api'
import { useToast } from '../components/toast'
import { Badge, Button, ErrorNotice, Field, PageHeading, Panel } from '../components/ui'
import type { Account } from '../types'
import { Collaboration } from '../components/collaboration'
import { MonitoringOperations } from '../components/monitoring-ops'

export function AuthFields({ onSignedIn }: { onSignedIn: (account: Account) => void }) {
  const [register, setRegister] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); setBusy(true); setError('')
    const data = new FormData(event.currentTarget)
    try { onSignedIn(await request<Account>(register ? '/auth/register' : '/auth/login', '',
      json('POST', { email: data.get('email'), password: data.get('password') }))) }
    catch (err) { setError(errorText(err)) } finally { setBusy(false) }
  }
  return <form className="stack" onSubmit={submit}>
    {error && <ErrorNotice error={error}/>}
    <Field label="Email"><input type="email" name="email" required autoComplete="email" maxLength={254}/></Field>
    <Field label="Password"><input type="password" name="password" required minLength={10} maxLength={128}
      autoComplete={register ? 'new-password' : 'current-password'}/></Field>
    <div className="actions"><Button type="submit" disabled={busy} variant="primary">{register ? 'Create account' : 'Sign in'}</Button>
      <Button type="button" variant="ghost" onClick={() => { setRegister(!register); setError('') }}>
        {register ? 'Already have an account?' : 'Create an account'}
      </Button></div>
  </form>
}
export function SettingsPage() {
  const { account, token, signIn, signOut } = useSession()
  const query = useQueryClient()
  const toast = useToast()
  const [name, setName] = useState(account.name)
  const [error, setError] = useState('')
  const [pending, setPending] = useState(false)
  const [confirmation, setConfirmation] = useState('')
  const [password, setPassword] = useState('')
  async function rename(event: FormEvent) {
    event.preventDefault(); setPending(true); setError('')
    try {
      await request('/auth/workspace', token, json('PATCH', { name }))
      await query.invalidateQueries({ queryKey: ['session', token] })
      toast('Workspace renamed')
    } catch (err) { setError(errorText(err)) } finally { setPending(false) }
  }
  return <>
    <PageHeading title="Settings" description="Manage your workspace name, sign-in, and session."/>
    {error && <ErrorNotice error={error}/>}
    <div className="split equal"><Panel title="Workspace" action={<Badge tone="violet">{account.guest ? 'Guest' : 'Private'}</Badge>}>
      <form className="form-bar" onSubmit={rename}><Field label="Workspace name"><input required maxLength={100}
        value={name} disabled={account.role !== undefined && account.role !== 'owner'} onChange={(event) => setName(event.target.value)}/></Field><Button disabled={pending || (account.role !== undefined && account.role !== 'owner')} type="submit">Save name</Button></form>
    </Panel><Panel title={account.guest ? 'Open a private workspace' : 'Account'} className="stack">
      {account.guest ? <><p className="muted">Your guest session expires after 24 hours. Signing in opens your separate private workspace.</p>
        <AuthFields onSignedIn={signIn}/></> : <><p>{account.email}</p><div className="actions"><Button onClick={async () => {
          try { await signOut() } catch (err) { setError(errorText(err)) }
        }}>Sign out</Button></div></>}
    </Panel></div>
    <Collaboration/>
    <MonitoringOperations/>
    {(account.guest || !account.role || account.role === 'owner') && <Panel className="mt-4" title={account.guest ? 'Reset guest workspace' : 'Delete account and workspace'}
      description="Permanently removes your uploads, models, deployments, predictions, keys, and account. Cancel active training first.">
      <form className="stack" onSubmit={async (event) => {
        event.preventDefault(); setPending(true); setError('')
        try {
          await request('/auth/workspace', token, json('DELETE', { confirmation, password: account.guest ? null : password }))
          await signOut()
        } catch (err) { setError(errorText(err)) } finally { setPending(false) }
      }}>
        <Field label={'Type workspace name to confirm · ' + account.name}><input required value={confirmation}
          autoComplete="off" onChange={(event) => setConfirmation(event.target.value)}/></Field>
        {!account.guest && <Field label="Current password"><input type="password" required value={password}
          autoComplete="current-password" onChange={(event) => setPassword(event.target.value)}/></Field>}
        <Button type="submit" variant="destructive" disabled={pending || confirmation !== account.name}>
          {account.guest ? 'Permanently reset guest workspace' : 'Permanently delete my account'}
        </Button>
      </form>
    </Panel>}
  </>
}

export function Documentation() {
  return <>
    <PageHeading title="Documentation" description="A practical guide to the workspace and its API."/>
    <div className="split equal">
      <Panel title="Train your first model"><div className="prose-content"><ol>
        <li>Open Dataset Studio and choose Iris or upload your own labelled file.</li>
        <li>Inspect missing values, distributions, and the class balance in Data Explorer.</li>
        <li>Choose classification and logistic regression in Model Training. Set the target and start training.</li>
        <li>Open Model Evaluation to review the held-out results.</li>
        <li>Use Prediction Studio for inference or register an experiment to activate a deployment.</li>
      </ol></div></Panel>
      <Panel title="Evaluation and leakage"><div className="prose-content"><p>Training, validation, and test rows are separated first. Each cross-validation fold fits its own preprocessing pipeline. AutoML compares candidates on validation data and scores the selected refit on the test data.</p>
      <p>Use a split strategy that fits your source data. Correlated records and time-ordered data need grouping or chronological evaluation before production use.</p></div></Panel>
      <Panel title="API reference"><div className="prose-content">
        <p>Workspace endpoints accept a bearer session token. Active inference deployments accept an X-API-Key header tied to a workspace.</p>
        <p>Download and upload limits are configured on the server. Inference uses the fitted pipeline saved with the selected run.</p>
        <Button asChild><a href={apiDocs} target="_blank" rel="noreferrer">Open Swagger API reference</a></Button>
      </div></Panel>
      <Panel title="Sample datasets"><div className="prose-content"><ul>
        <li><a href="https://archive.ics.uci.edu/dataset/53/iris" target="_blank" rel="noreferrer">Iris</a></li>
        <li><a href="https://archive.ics.uci.edu/dataset/109/wine" target="_blank" rel="noreferrer">Wine</a></li>
        <li><a href="https://archive.ics.uci.edu/dataset/17/breast+cancer+wisconsin+diagnostic" target="_blank" rel="noreferrer">Breast Cancer Wisconsin</a></li>
        <li><a href="https://scikit-learn.org/stable/modules/generated/sklearn.datasets.load_diabetes.html" target="_blank" rel="noreferrer">Diabetes</a></li>
      </ul><p>Examples are supplied through scikit-learn for education. The medical datasets are intended for classroom evaluation.</p></div></Panel>
    </div>
  </>
}
