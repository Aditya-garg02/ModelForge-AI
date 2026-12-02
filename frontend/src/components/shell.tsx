import {
  Activity, BookOpen, Boxes, BrainCircuit, ChartNoAxesCombined, ChevronDown, ChevronRight, CircleHelp, Database,
  FlaskConical, GitBranch, LayoutDashboard, Menu, Moon, PanelLeftClose, PanelLeftOpen, RadioTower, ScanEye,
  Settings, SlidersHorizontal, Sparkles, Sun, Upload, Workflow, X, FileText, Search, Zap, Layers3, Beaker,
} from 'lucide-react'
import { useState } from 'react'
import { Link, NavLink, Outlet, useLocation } from 'react-router-dom'
import { useResource, useSession } from '../api'
import { Button, cx } from './ui'

export const groups = [
  { title: 'Workspace', links: [
    ['Overview', '', LayoutDashboard], ['Dataset Studio', 'datasets', Database], ['Data Explorer', 'explore', ScanEye],
    ['Preprocessing Studio', 'preprocessing', SlidersHorizontal], ['Feature Engineering', 'features', Layers3],
  ] as const },
  { title: 'Machine Learning', links: [
    ['Model Training', 'training', BrainCircuit], ['AutoML Studio', 'automl', Sparkles],
    ['Hyperparameter Optimization', 'optimization', Workflow], ['Model Evaluation', 'evaluation', ChartNoAxesCombined],
    ['Explainable AI', 'explain', Search], ['Experiment Tracker', 'experiments', FlaskConical],
  ] as const },
  { title: 'Operations', links: [
    ['Model Registry', 'registry', Boxes], ['Prediction Studio', 'predict', Zap], ['Deployment Center', 'deploy', RadioTower],
    ['Model Monitoring', 'monitoring', Activity], ['Reports', 'reports', FileText],
  ] as const },
  { title: 'Resources', links: [
    ['ML Learning Lab', 'learning', Beaker], ['Documentation', 'docs', BookOpen], ['Settings', 'settings', Settings],
  ] as const },
]

export function Brand() {
  return <Link className="brand" to="/"><span className="brand-mark"><Boxes size={20} strokeWidth={1.8}/></span>
    <span>ModelForge <b>AI</b></span></Link>
}

export function Shell() {
  const [collapsed, setCollapsed] = useState(false)
  const [mobile, setMobile] = useState(false)
  const [light, setLight] = useState(() => localStorage.getItem('mf-theme') === 'light')
  const { account } = useSession()
  const location = useLocation()
  const section = groups.flatMap((group) => [...group.links]).find(([, slug]) =>
    ('/workspace' + (slug ? '/' + slug : '')) === location.pathname)?.[0] || 'Workspace'
  const health = useResource<{ status: string }>('/health', true, 15000)
  function toggleTheme() {
    localStorage.setItem('mf-theme', light ? 'dark' : 'light')
    setLight(!light)
  }
  return <div className={cx('shell', collapsed && 'shell-collapsed', light && 'light')}>
    <a className="skip-link" href="#main-content">Skip to content</a>
    {mobile && <button className="scrim" aria-label="Close navigation" onClick={() => setMobile(false)}/>}
    <aside className={cx('sidebar', mobile && 'sidebar-open')} aria-label="Workspace sidebar">
      <div className="sidebar-brand"><Brand/><button className="icon-clean mobile-only" onClick={() => setMobile(false)} aria-label="Close navigation"><X size={19}/></button></div>
      <Link className="workspace-switch" to="settings" onClick={() => setMobile(false)} title={account.name}>
        <span className="workspace-icon"><GitBranch size={15}/></span>
        <span className="workspace-name"><strong>{account.name}</strong><small>{account.guest ? 'Demo workspace' : 'Private workspace'}</small></span>
        <ChevronDown size={14} className="workspace-chevron"/>
      </Link>
      <nav className="side-nav" aria-label="Workspace navigation">
        {groups.map((group) => <div className="nav-group" key={group.title}><p>{group.title}</p>
          {group.links.map(([label, url, Icon]) => <NavLink key={label} to={url ? '/workspace/' + url : '/workspace'} end
            title={label} onClick={() => setMobile(false)}><Icon size={16} strokeWidth={1.75}/><span>{label}</span></NavLink>)}
        </div>)}
      </nav>
      <div className="sidebar-footer"><button className="collapse icon-clean" onClick={() => setCollapsed(!collapsed)} aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}>
        {collapsed ? <PanelLeftOpen size={18}/> : <PanelLeftClose size={18}/>}<span>Collapse sidebar</span>
      </button></div>
    </aside>
    <div className="main-shell">
      <header className="topbar">
        <div className="breadcrumbs"><button className="icon-clean mobile-only" aria-label="Open navigation" onClick={() => setMobile(true)}><Menu size={21}/></button>
          <Link to="/workspace">Workspace</Link><ChevronRight size={13}/><span>{section}</span></div>
        <div className="top-actions">
          <div className={cx('health', health.data && 'healthy')}><i/>{health.isPending ? 'Checking status' : health.data ? 'System operational' : 'API unavailable'}</div>
          <Button variant="ghost" size="icon" onClick={toggleTheme} aria-label={light ? 'Switch to dark theme' : 'Switch to light theme'}>{light ? <Moon size={17}/> : <Sun size={17}/>}</Button>
          <Button asChild variant="ghost" size="icon"><Link to="/workspace/docs" aria-label="Help and documentation"><CircleHelp size={18}/></Link></Button>
          <Link className="avatar" to="/workspace/settings" aria-label="Workspace settings">{account.guest ? 'G' : account.name[0]}</Link>
        </div>
      </header>
      <main className="workspace-main" id="main-content" key={location.pathname}><Outlet/></main>
    </div>
  </div>
}

export function UploadLink() {
  return <Button asChild variant="primary"><Link to="/workspace/datasets?upload=1"><Upload size={16}/> Upload dataset</Link></Button>
}
