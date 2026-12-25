import { useState, type FormEvent } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { errorText, json, request, useResource, useSession } from '../api'
import type { Account, RegisteredModel } from '../types'
import { Button, DataTable, ErrorNotice, Field, Panel } from './ui'

type Member = { id: string; email: string; role: string }
type Space = { id: string; name: string; role: string; current: boolean }
type Review = { id: string; version_id: string; decision: string; comment: string;
  requester_id: string; reviewer_id: string | null; threshold: number | null }

export function Collaboration() {
  const { token, account, signIn } = useSession()
  const query = useQueryClient()
  const enabled = !account.guest
  const spaces = useResource<Space[]>('/collaboration/workspaces', enabled)
  const members = useResource<Member[]>('/collaboration/members', enabled)
  const policy = useResource<{require_approval: boolean}>('/collaboration/policy', enabled)
  const reviews = useResource<Review[]>('/collaboration/reviews', enabled)
  const registry = useResource<RegisteredModel[]>('/models', enabled)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [email, setEmail] = useState('')
  const [role, setRole] = useState('reviewer')
  const [code, setCode] = useState('')
  const [issued, setIssued] = useState('')
  const [version, setVersion] = useState('')
  const [threshold, setThreshold] = useState('')
  const [comment, setComment] = useState('')
  const [policyChange, setPolicyChange] = useState<boolean | null>(null)
  const owner = (account.role || 'owner') === 'owner'
  const canReview = owner || account.role === 'reviewer'
  const versions = registry.data?.filter((item) => !item.demo).flatMap((item) => item.versions.map((row) =>
    ({ ...row, name: item.name }))) || []
  async function run(work: () => Promise<unknown>) {
    setBusy(true); setError('')
    try { await work(); await query.invalidateQueries({queryKey:[token]}) }
    catch (err) { setError(errorText(err)) } finally { setBusy(false) }
  }
  function invite(event: FormEvent) {
    event.preventDefault()
    void run(async () => {
      const output = await request<{code: string}>('/collaboration/invitations', token, json('POST', {email, role}))
      setIssued(output.code)
    })
  }
  if (!enabled) return <Panel title="Workspace collaboration"><p>Sign in to invite editors or independent reviewers.</p></Panel>
  return <div className="stack mt-4">
    {error && <ErrorNotice error={error}/>}
    <Panel title="Your workspaces"><div className="stack">{spaces.data?.map((space) =>
      <div className="actions" key={space.id}><span>{space.name} · {space.role}</span>
        <Button disabled={busy || space.current} onClick={() => run(async () => {
          const output = await request<Account>('/collaboration/switch/' + space.id, token, json('POST'))
          signIn(output)
          window.location.assign('/workspace')
        })}>{space.current ? 'Current workspace' : 'Open workspace'}</Button></div>)}
      <form className="form-bar" onSubmit={(event) => { event.preventDefault(); void run(async () => {
        await request('/collaboration/invitations/accept', token, json('POST', {token:code})); setCode('')
      }) }}><Field label="Invitation code"><input value={code} required autoComplete="off"
        onChange={(event) => setCode(event.target.value)}/></Field><Button disabled={busy}>Accept invitation</Button></form>
    </div></Panel>
    <Panel title="Collaborators" description="Editors can change workspace resources. Reviewers can inspect them and decide promotion requests.">
      <DataTable columns={['Account', 'Role', 'Actions']} rows={(members.data || []).map((member) =>
        [member.email, member.role, owner && member.role !== 'owner' ? <Button key={member.id} disabled={busy}
          onClick={() => run(() => request('/collaboration/members/' + member.id, token, json('DELETE')))}>Revoke access</Button> : '—'])}/>
      {owner && <form className="stack mt-4" onSubmit={invite}><div className="form-grid">
        <Field label="Collaborator email"><input type="email" required value={email} onChange={(event) => setEmail(event.target.value)}/></Field>
        <Field label="Collaborator role"><select value={role} onChange={(event) => setRole(event.target.value)}>
          <option value="reviewer">Reviewer</option><option value="editor">Editor</option></select></Field></div>
        <Button disabled={busy}>Create invitation code</Button>
        {issued && <Field label="One-use invitation code · expires in 7 days"><input readOnly value={issued}/></Field>}
        <p className="muted">Share the code directly with the named collaborator through a trusted channel.</p>
      </form>}
    </Panel>
    <Panel title="Independent promotion approval" description="When enabled, another owner or reviewer must approve the exact version and serving threshold before activation.">
      {owner && <label className="check"><input type="checkbox" checked={policyChange ?? Boolean(policy.data?.require_approval)} disabled={busy}
        onChange={(event) => {
          const next = event.target.checked
          setPolicyChange(next)
          void run(() => request('/collaboration/policy', token, json('PATCH', {require_approval:next})))
            .finally(() => setPolicyChange(null))
        }}/> Require independent promotion approval</label>}
      {account.role !== 'reviewer' && <form className="stack mt-4" onSubmit={(event) => {
        event.preventDefault(); void run(() => request('/collaboration/reviews', token,
          json('POST', {version_id:version, threshold:threshold ? Number(threshold) : null})))
      }}><div className="form-grid"><Field label="Version to review"><select value={version} required onChange={(event) => setVersion(event.target.value)}>
        <option value="">Choose a model version</option>{versions.map((item) => <option key={item.id} value={item.id}>{item.name} · v{item.version}</option>)}</select></Field>
        <Field label="Serving threshold · optional, binary only"><input type="number" min={0.01} max={0.99} step={0.01}
          value={threshold} onChange={(event) => setThreshold(event.target.value)}/></Field></div>
        <Button disabled={busy || !version}>Request promotion approval</Button></form>}
      <Field label="Review comment"><input value={comment} maxLength={1000} onChange={(event) => setComment(event.target.value)}/></Field>
      <DataTable columns={['Version', 'Threshold', 'Decision', 'Comment', 'Actions']} rows={(reviews.data || []).map((review) => {
        const item = versions.find((value) => value.id === review.version_id)
        return [item ? <Link key={item.id} to={'/workspace/evaluation?run='+item.experiment_id}>{item.name} · v{item.version}</Link> : review.version_id,
          review.threshold ?? 'Estimator default', review.decision, review.comment || '—',
          canReview && review.decision === 'pending' && review.requester_id !== account.actor_id ? <div className="actions" key={review.id}>
            {['approved','rejected'].map((decision) => <Button key={decision} disabled={busy} onClick={() => run(() =>
              request('/collaboration/reviews/'+review.id+'/decision',token,json('POST',{decision,comment})))}>
              {decision === 'approved' ? 'Approve' : 'Reject'}</Button>)}</div> : '—']
      })}/>
    </Panel>
  </div>
}
