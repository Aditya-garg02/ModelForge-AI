import { Activity, Boxes, Database, FlaskConical, GitBranch, Rocket, Sparkles, Terminal } from 'lucide-react'
import { Link } from 'react-router-dom'
import { motion, useReducedMotion } from 'framer-motion'
import { Brand } from '../components/shell'
import { Button } from '../components/ui'

const workflow = [
  { name: 'Prepare your data', text: 'Upload a dataset, check its quality, and inspect distributions before choosing features.', icon: Database, route: 'datasets' },
  { name: 'Train and compare', text: 'Run an estimator or compare candidates with cross-validation and a held-out test set.', icon: FlaskConical, route: 'automl' },
  { name: 'Put a model to work', text: 'Version a fitted pipeline, test it with real inputs, and activate its inference API.', icon: Rocket, route: 'registry' },
]

export default function Landing() {
  const reducedMotion = useReducedMotion()
  return <main className="landing">
    <nav className="landing-nav" aria-label="Main navigation"><Brand/><div>
      <a href="#workflow">Workflow</a><Link to="/workspace/learning">Learning Lab</Link>
      <Button asChild><Link to="/workspace">Open workspace</Link></Button>
    </div></nav>
    <section className="landing-hero">
      <motion.div initial={reducedMotion ? false : { opacity: 0, y: 14 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: .32 }}>
        <span className="landing-kicker"><Sparkles size={15}/> Machine learning workspace</span>
        <h1>From raw data to<br/><em>production intelligence.</em></h1>
        <p>Explore your data, train and explain models, and serve predictions from one workspace. Start with a sample dataset or bring your own.</p>
        <div className="actions"><Button asChild variant="primary"><Link to="/workspace"><Rocket size={17}/> Launch Workspace</Link></Button>
          <Button asChild><Link to="/workspace/learning">Explore Learning Lab</Link></Button></div>
      </motion.div>
      <div className="workflow-art" aria-label="A dataset branches into training and evaluation before reaching a deployed API">
        <div className="art-grid"/>
        <div className="art-header"><Boxes size={17}/><span>ModelForge pipeline</span><span className="art-pill">Workflow</span></div>
        <div className="art-flow"><div className="art-node"><Database size={20}/><div><strong>Dataset</strong><small>Validated input</small></div></div>
          <div className="art-connector"/><div className="art-columns">
            <div className="art-node"><GitBranch size={19}/><div><strong>Training</strong><small>Fitted pipeline</small></div></div>
            <div className="art-node"><Activity size={19}/><div><strong>Evaluation</strong><small>Held-out metrics</small></div></div>
          </div><div className="art-connector"/><div className="art-node art-node-active"><Terminal size={19}/><div><strong>Inference</strong><small>Versioned API</small></div></div>
        </div>
      </div>
    </section>
    <section className="landing-workflow" id="workflow"><h2>One workflow, from dataset to API</h2><div className="landing-cards">
      {workflow.map(({ name, text, icon: Icon, route }) => <Link className="panel" key={name} to={`/workspace/${route}`}>
        <span className="metric-icon violet"><Icon size={18}/></span><h3>{name}</h3><p>{text}</p>
      </Link>)}</div></section>
    <footer className="landing-footer"><Brand/><Link to="/workspace/docs">Documentation</Link></footer>
  </main>
}
