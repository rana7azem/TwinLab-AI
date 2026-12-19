import { useRef, useState, type FormEvent } from 'react'
import { ExportControls, Methodology, type Snapshot } from './Research'
import { createRoot } from 'react-dom/client'
import { Activity, ArrowRight, BookOpen, Box, ChartColumn, CheckCircle2, CircuitBoard,
  FileText, GitBranch, Layers, LoaderCircle, ScanLine, SlidersHorizontal, Sparkles, Terminal } from 'lucide-react'
import './style.css'
import { Benchmarks } from './Benchmarks'
import { ParameterSpace } from './ParameterSpace'
import { stream, type Task } from './stream'

type Proposal = {
  draft: {
    objective: string
    scenario: Record<string, string>
    parameter_ranges: Record<string, number[]>
    evaluation_metrics: string[]
    number_of_runs: number
  }
  validation: { valid: boolean, errors: string[] }
  scenario: { mock_scenario_id: string, status: string, message: string } | null
}
const examples = {
  'Wet braking': 'Evaluate emergency braking on a wet road at different speeds and friction levels.',
  'Dry road': 'Study stopping distance at different speeds on a dry road.',
  'Rain': 'Compare braking performance in rain across different road friction levels.'
}

function Result({ data }: { data: Proposal }) {
  const { draft, validation, scenario } = data
  return <div className="result">
    <div className="summary"><div><small>Scenario</small><h3>{draft.scenario.name}</h3></div>
      <strong>{draft.number_of_runs}<small>Proposed runs</small></strong></div>
    <dl>{Object.entries(draft.scenario).filter(([key]) => key !== 'name').map(([key, value]) =>
      <div key={key}><dt>{key.replaceAll('_', ' ')}</dt><dd>{value}</dd></div>)}</dl>
    <h4>Parameter ranges</h4>
    {Object.entries(draft.parameter_ranges ?? {}).map(([key, values]) =>
      <div className="range" key={key}><code>{key}</code><div>
        {Array.isArray(values) && values.slice(0,12).map((v,i) =>
          <b key={i}>{Number.isFinite(v) ? v : 'Invalid'}</b>)}
        {values?.length > 12 && <small>First 12 of {values.length} values</small>}
      </div></div>)}
    <ParameterSpace ranges={draft.parameter_ranges} runs={draft.number_of_runs}/>
    <h4>Evaluation metrics</h4>
    <div className="chips">{draft.evaluation_metrics.map(m => <code key={m}>{m}</code>)}</div>
    <p className={validation.valid ? 'pass' : 'error'}>
      {validation.valid && <CheckCircle2 size={16}/>}
      {validation.valid ? 'Deterministic validation passed' : 'Validation failed'}
      {validation.errors.join(' · ')}</p>
    <h4>Mock scenario</h4>
    {scenario ? <><code>{scenario.mock_scenario_id}</code>
      <p>Status · {scenario.status}</p><p>{scenario.message}</p></> : <p>No mock scenario prepared.</p>}
  </div>
}

function App() {
  const [page, navigate] = useState('playground')
  const history = page === 'benchmarks'
  const [snapshot, save] = useState<Snapshot>()
  const current = useRef('')
  const [planner, setPlanner] = useState('baseline')
  const [model, setModel] = useState('gemini-3.1-flash-lite')
  const [tasks, setTasks] = useState<Task[]>([])
  const [stop, setStop] = useState<AbortController>()
  const [cancelled, setCancelled] = useState(false)
  const [objective, setObjective] = useState<string>(examples['Wet braking'])
  const [data, setData] = useState<Proposal>()
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  function reset() {
    save(undefined)
    setCancelled(false)
    setTasks([])
    setError('')
    setData(undefined)
  }
  async function submit(event: FormEvent) {
    event.preventDefault()
    if (current.current || busy || !objective.trim()) return
    reset()
    setBusy(true)
    const id = crypto.randomUUID()
    current.current = id
    const observed: Task[] = []
    const url = '/explorer/api/v1/executions/' + id
    const controller = new AbortController()
    setStop(controller)
    const signal = AbortSignal.any([controller.signal, AbortSignal.timeout(55000)])
    const cancel = () => {
      fetch(url, {method:'DELETE'}).catch(() => {})
    }
    signal.addEventListener('abort', cancel, {once:true})
    try {
      const body = {objective, planner, model: planner === 'llm' ? model : undefined}
      for await (const event of stream<Proposal>(url, body, signal)) {
        signal.throwIfAborted()
        if (current.current !== id) return
        if (event.type === 'node') {
          observed.push(event)
          setTasks([...observed])
        }
        else {
          if (event.type === 'complete') {
            if (!event.execution_id) throw new Error('Missing execution metadata. Restart the Explorer API.')
            if (event.execution_id !== id) throw new Error('Execution ID mismatch.')
            if (event.planner !== planner || event.model !== (body.model ?? 'deterministic')
              || !Number.isFinite(Date.parse(event.generated_at)) || !Number.isFinite(event.elapsed_ms)
              || event.elapsed_ms < 0) throw new Error('Inconsistent execution metadata. Check the Explorer API.')
            const {draft,validation,scenario} = event.proposal
            if (!draft || !validation) throw new Error('Incomplete proposal.')
            setData(event.proposal)
            save({model:event.model, filename:'twinlab-research-proposal-'+id+'.json', json:JSON.stringify({
                schema_version:'1.0', kind:'twinlab.explorer.research_proposal',
                status:'proposal_only', simulation_executed:false, safety_verified:false,
                execution_id:id, objective:draft.objective, planner:event.planner, model:event.model,
                generated_at:event.generated_at, elapsed_ms:event.elapsed_ms,
                draft, validation, mock_scenario:scenario, trace:observed
            },null,2)})
          }
          if (event.type === 'error') setError(event.category+' · '+event.message)
          if (event.type === 'cancelled') setCancelled(true)
          break
        }
      }
    } catch (err) {
      if (current.current !== id) return
      if (controller.signal.aborted) setCancelled(true)
      else setError(signal.aborted ? 'Request timed out.' :
        err instanceof Error && err.constructor === Error ? err.message : 'Check the local API on port 8011.')
    } finally {
      signal.removeEventListener('abort', cancel)
      if (current.current === id) {
        current.current = ''
        setBusy(false)
        setStop(undefined)
      }
    }
  }
  return <>
    <header><div className="wrap bar"><span className="brand"><Layers/>TwinLab <em>AI</em></span>
      <span className="badge">Research sandbox</span></div></header>
    <main className="wrap">
      <small className="overline"><Activity size={16}/> Engineering agent</small>
      <h1>Engineering Agent Explorer</h1>
      <p>{history ? 'Compare saved Engineering Agent evaluations.' : page==='methods' ?
        'Understand the planning workflow, evidence and limitations.' : 'Turn an engineering objective into a structured experiment proposal.'}</p>
      <nav aria-label="Explorer"><button aria-current={page==='playground'?'page':undefined} onClick={()=>navigate('playground')}><Terminal/>Playground</button>
        <button disabled={busy} onClick={()=>{navigate('playground');setPlanner('llm')}}><Sparkles/>Live LLM</button>
        <button onClick={()=>{navigate('playground');requestAnimationFrame(()=>document.getElementById('trace')?.scrollIntoView())}}><GitBranch/>Execution trace</button>
        <button aria-current={history?'page':undefined} onClick={()=>navigate('benchmarks')}><ChartColumn/>Benchmarks</button>
        <button aria-current={page==='methods'?'page':undefined} onClick={()=>navigate('methods')}><BookOpen/>Methodology</button>
      </nav>
      {history && <Benchmarks/>}
      {page==='methods' && <Methodology/>}
      <div hidden={page!=='playground'}>
      <div className="grid">
        <section><h2><SlidersHorizontal/>Configuration</h2>
          <form onSubmit={submit}><fieldset disabled={busy}>
            <label htmlFor="objective">Engineering objective</label>
            <textarea id="objective" maxLength={4000} value={objective} placeholder="Describe what you want to evaluate…"
              onChange={e=>setObjective(e.target.value)} />
            <div className="count">{objective.length} / 4000</div>
            <small>Examples</small><div className="chips">
              {Object.entries(examples).map(([name,text])=>
                <button type="button" key={name} aria-pressed={objective===text} onClick={()=>setObjective(text)}>{name}</button>)}
            </div>
            <label htmlFor="planner">Planner</label>
            <select id="planner" value={planner} onChange={e=>setPlanner(e.target.value)}>
              <option value="baseline">Deterministic baseline</option><option value="llm">Gemini LLM</option></select>
            {planner === 'llm' && <><label htmlFor="model">Gemini model</label>
              <select id="model" value={model} onChange={e=>setModel(e.target.value)}>
                <option>gemini-3.1-flash-lite</option><option>gemini-3.5-flash-lite</option>
              </select></>}
            <p className="hint"><CircuitBoard size={16}/> {planner === 'llm' ?
              'Sends the objective to Gemini · Uses server quota' : 'Local execution · No API key required'}</p>
            <button className="submit" disabled={!objective.trim()}>{busy ? 'Generating…' : 'Generate Proposal'}<ArrowRight/></button>
          </fieldset>{busy && <button className="cancel" type="button" onClick={()=>stop?.abort()}>Cancel execution</button>}</form>
        </section>
        <section className="output"><h2><FileText/>Experiment proposal</h2>
          <ExportControls key={snapshot?.filename} snapshot={snapshot}/>
          {data && <p className="lastRun">Last completed · {snapshot?.model} · {data.draft.objective}</p>}
          <div aria-live="polite">{data ? <Result data={data}/> :
            <div className="empty">{busy ? <LoaderCircle className="spin"/> : <ScanLine/>}
              <h3>{busy ? 'Generating proposal…' : error ? 'Request failed' : cancelled ? 'Execution cancelled' : 'Ready to plan'}</h3>
              {error ? <p className="error" role="alert">{error}</p> :
                <p>{busy ? (planner === 'llm' ? model : 'Running the deterministic baseline.') : 'Generate a proposal to inspect the scenario, parameter ranges and validation results.'}</p>}
            </div>}</div>
        </section>
      </div>
      <section id="trace"><h2><GitBranch/>Execution trace</h2>
        <p>{tasks.length ? 'LangGraph task events · Observed durations exclude worker startup.' : 'No task events observed yet.'}</p>
        {tasks.map((task,i)=> task.status === 'running' ?
          <div key={i}><code>{task.node}</code> started</div> :
          <details key={i}><summary><code>{task.node}</code> {task.status} · {task.ms?.toFixed(3)} ms</summary>
            <pre>{task.status==='failed' ? error || 'Task failed. Waiting for the final status.' : JSON.stringify(task.update,null,2)}</pre></details>)}
        {error && <p className="error">Execution failed · {error}</p>}
        {cancelled && <p>Cancellation requested. No proposal was retained.</p>}
      </section>
      </div>
      <footer><Box size={16}/>{history?'Read-only research artifacts · No simulation':'In-memory drafts only · No persistence or simulation'}</footer>
    </main>
  </>
}

createRoot(document.getElementById('root')!).render(<App/>)
