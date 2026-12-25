import { QueryClient, QueryClientProvider, useQuery, useQueryClient } from '@tanstack/react-query'
import { Component, type ErrorInfo, type ReactNode, Suspense, lazy, useEffect, useState } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter, Link, Navigate, Outlet, Route, Routes, useLocation } from 'react-router-dom'
import { ApiError, json, request, Session } from './api'
import { Brand, Shell } from './components/shell'
import { ToastProvider } from './components/toast'
import { Button, ErrorNotice, Panel, Skeleton } from './components/ui'
import Landing from './pages/landing'
import { AuthFields, Documentation, SettingsPage } from './pages/settings'
import type { Account } from './types'
import './styles.css'

const DatasetStudio = lazy(() => import('./pages/data').then((m) => ({ default: m.DatasetStudio })))
const Overview = lazy(() => import('./pages/overview'))
const DataExplorer = lazy(() => import('./pages/data').then((m) => ({ default: m.DataExplorer })))
const TrainingPage = lazy(() => import('./pages/training').then((m) => ({ default: m.TrainingPage })))
const ExperimentPage = lazy(() => import('./pages/experiments').then((m) => ({ default: m.ExperimentPage })))
const PredictionStudio = lazy(() => import('./pages/inference').then((m) => ({ default: m.PredictionStudio })))
const ModelRegistry = lazy(() => import('./pages/operations').then((m) => ({ default: m.ModelRegistry })))
const DeploymentCenter = lazy(() => import('./pages/operations').then((m) => ({ default: m.DeploymentCenter })))
const MonitoringPage = lazy(() => import('./pages/operations').then((m) => ({ default: m.MonitoringPage })))
const LearningLab = lazy(() => import('./pages/learning'))

const client = new QueryClient({ defaultOptions: { queries: { retry: false, staleTime: 3500, refetchOnWindowFocus: true } } })
const key = 'modelforge-session'

function SessionGate() {
  const cache = useQueryClient()
  const [token, setToken] = useState(() => localStorage.getItem(key) || '')
  const [skipGuest, setSkipGuest] = useState(false)
  const authentication = useQuery({
    queryKey: ['session', token, skipGuest],
    queryFn: async () => {
      if (token) {
        try { return await request<Account>('/auth/me', token) }
        catch (err) { if (!(err instanceof ApiError) || err.status !== 401) throw err }
      }
      const guest = await request<Account>('/auth/guest', '', json('POST'))
      if (guest.token) localStorage.setItem(key, guest.token)
      return guest
    },
    enabled: !skipGuest || Boolean(token),
    staleTime: Infinity,
  })
  const issued = authentication.data?.token
  useEffect(() => {
    if (issued && issued !== token && authentication.data) {
      cache.setQueryData(['session', issued, false], authentication.data)
      setToken(issued)
    }
  }, [authentication.data, issued, token, cache])

  function signIn(account: Account) {
    const next = account.token
    if (!next) return
    localStorage.setItem(key, next)
    cache.setQueryData(['session', next, false], account)
    setSkipGuest(false)
    setToken(next)
  }
  async function signOut() {
    try { await request('/auth/session', token, json('DELETE')) }
    catch (err) { if (!(err instanceof ApiError) || err.status !== 401) throw err }
    cache.removeQueries({ queryKey: [token] })
    localStorage.removeItem(key)
    setSkipGuest(true)
    setToken('')
  }
  const account = authentication.data
  const activeToken = account?.token || token
  if (account && activeToken && (!skipGuest || token)) {
    return <Session.Provider value={{ account, token: activeToken, signIn, signOut }}><Outlet/></Session.Provider>
  }
  return <div className="entry-screen"><Brand/>
    {authentication.isPending && !skipGuest ? <Panel title="Opening workspace"><Skeleton/></Panel> :
    <Panel title="Sign in to ModelForge AI" className="stack">
      {authentication.isError && <ErrorNotice error={authentication.error.message}/>}
      <AuthFields onSignedIn={signIn}/>
      <Button variant="ghost" onClick={() => { setSkipGuest(false); void authentication.refetch() }}>Start a guest workspace</Button>
      <Link className="panel-link" to="/">Return to ModelForge AI</Link>
    </Panel>}
  </div>
}

class ErrorBoundary extends Component<{ children: ReactNode; pathname: string }, { failed: boolean }> {
  state = { failed: false }
  static getDerivedStateFromError() { return { failed: true } }
  componentDidCatch(error: Error, info: ErrorInfo) { console.error(error, info.componentStack) }
  componentDidUpdate(previous: { pathname: string }) {
    if (this.state.failed && previous.pathname !== this.props.pathname) this.setState({ failed: false })
  }
  render() {
    return this.state.failed ? <div className="entry-screen"><Panel title="This page could not open">
      <Button asChild><Link to="/workspace">Return to overview</Link></Button></Panel></div> : this.props.children
  }
}
function AppRoutes() {
  const location = useLocation()
  return <ErrorBoundary pathname={location.pathname}><Suspense fallback={<div className="entry-screen"><Panel><Skeleton/></Panel></div>}>
    <Routes>
      <Route path="/" element={<Landing/>}/>
      <Route element={<SessionGate/>}><Route path="/workspace" element={<Shell/>}>
        <Route index element={<Overview/>}/>
        <Route path="datasets" element={<DatasetStudio/>}/>
        <Route path="explore" element={<DataExplorer/>}/>
        {(['preprocessing','features','training','automl','optimization'] as const).map((kind) =>
          <Route key={kind} path={kind} element={<TrainingPage kind={kind}/>}/>)}
        {(['evaluation','explain','experiments','reports'] as const).map((kind) =>
          <Route key={kind} path={kind} element={<ExperimentPage kind={kind}/>}/>)}
        <Route path="predict" element={<PredictionStudio/>}/>
        <Route path="registry" element={<ModelRegistry/>}/>
        <Route path="deploy" element={<DeploymentCenter/>}/>
        <Route path="monitoring" element={<MonitoringPage/>}/>
        <Route path="learning" element={<LearningLab/>}/>
        <Route path="docs" element={<Documentation/>}/>
        <Route path="settings" element={<SettingsPage/>}/>
      </Route></Route>
      <Route path="*" element={<Navigate to="/" replace/>}/>
    </Routes>
  </Suspense></ErrorBoundary>
}
createRoot(document.getElementById('root')!).render(
  <QueryClientProvider client={client}><BrowserRouter><ToastProvider><AppRoutes/></ToastProvider></BrowserRouter></QueryClientProvider>,
)
