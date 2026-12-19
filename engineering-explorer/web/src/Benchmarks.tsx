import { useEffect, useState } from 'react'
import { ChartColumn, FileText } from 'lucide-react'
import './benchmarks.css'

type Metric = number | null
type Summary = {
  attempts:number, successful:number, failed:number, errors:Record<string,number>,
  execution_success_rate:Metric, validation_rate:Metric, parameter_adherence:Metric,
  condition_adherence:Metric, full_constraint_match_rate:Metric,
  successful_constraint_match_rate:Metric, successful_average_response_time_seconds:Metric
}
type Row = {
  model:string, trial:string, scenario_id:string, name:string, objective:string,
  success:boolean, valid:boolean, response_time_seconds:Metric, file:string,
  parameter_adherence:Metric, condition_adherence:Metric, all_constraints_matched:boolean,
  error_category:string|null
}
type Data = {
  models:Record<string,string>, trials:string[], scenarios:Record<string,string>,
  summaries:Record<string,Summary>, rows:Row[],
  sources:{file:string,raw:string,trial:string,evaluator:string,baseline:boolean,unavailable?:boolean}[]
}
const datasets = {timed:'Timed comparison',heldout:'Held-out evaluation',untimed:'Untimed history'}
const pct = (v:Metric) => v == null ? 'N/A' : Number((100*v).toFixed(2))+'%'
const seconds = (v:Metric) => v == null ? 'N/A' : Number(v.toFixed(5))+' s'
const initial = {dataset:'timed',model:'',trial:'',scenario:''}

function Rate({label,value,n,count=true}:{label:string,value:Metric,n:number,count?:boolean}) {
  return <div className="rate"><span>{label}</span><span>{pct(value)}
    {value != null && count && <i> {Math.round(value*n)}/{n}</i>}</span>
    {value != null && <div><div style={{width:value*100+'%'}}/></div>}</div>
}

function Card({name,s}:{name:string,s:Summary}) {
  return <section><h3>{name}</h3>
    <p>{s.attempts} total · {s.successful} successful · {s.failed} failed</p>
    <small>All attempts · n = {s.attempts}</small>
    <Rate label="Execution success" value={s.execution_success_rate} n={s.attempts}/>
    <Rate label="Validation" value={s.validation_rate} n={s.attempts}/>
    <Rate label="Parameter adherence" value={s.parameter_adherence} n={s.attempts} count={false}/>
    <Rate label="Condition adherence" value={s.condition_adherence} n={s.attempts} count={false}/>
    <Rate label="Full constraint match" value={s.full_constraint_match_rate} n={s.attempts}/>
    <small>Successful only · n = {s.successful}</small>
    <Rate label="Full constraint match" value={s.successful_constraint_match_rate} n={s.successful}/>
    <div className="rate">Mean response time <span>{seconds(s.successful_average_response_time_seconds)}</span></div>
    <small>Errors</small>
    <p>{Object.entries(s.errors).map(([k,n])=>k.replaceAll('_',' ')+' × '+n).join(' · ') || 'None'}</p>
  </section>
}

export function Benchmarks() {
  const [filters,set] = useState(initial)
  const [data,store] = useState<Data>()
  const [failed,fail] = useState(false)
  useEffect(()=>{
    const controller = new AbortController()
    fail(false)
    fetch('/explorer/api/v1/benchmarks?'+new URLSearchParams(filters),{signal:controller.signal})
      .then(r=>{if(!r.ok) throw new Error(); return r.json()})
      .then(d=>{if(!controller.signal.aborted) store(d)})
      .catch(()=>{if(!controller.signal.aborted) fail(true)})
    return ()=>controller.abort()
  },[filters])
  function change(next:typeof filters) {
    store(undefined)
    set(next)
  }
  const held = filters.dataset==='heldout'
  return <div className="bench">
    <h2><ChartColumn/>Historical benchmarks</h2>
    <p>Recorded planning attempts only. Small samples describe these trials and do not establish general model rankings.</p>
    <div className="filters">
      <label>Dataset<select value={filters.dataset} onChange={e=>change({...initial,dataset:e.target.value})}>
        {Object.entries(datasets).map(([key,label])=><option key={key} value={key}>{label}</option>)}
      </select></label>
      {(['model','trial','scenario'] as const).map(key=>{
        const options = key==='model' ? data?.models : key==='scenario' ? data?.scenarios :
          Object.fromEntries((data?.trials??[]).map(t=>[t,'Trial '+t]))
        return <label key={key}>{key}<select disabled={!data} value={filters[key]}
          onChange={e=>change({...filters,[key]:e.target.value})}>
          <option value="">All {key}s</option>
          {Object.entries(options??{}).map(([id,text])=><option key={id} value={id}>
            {key==='scenario' ? id+' · ' : ''}{text}</option>)}
        </select></label>
      })}
      <button onClick={()=>change({...initial,dataset:filters.dataset})}>Reset filters</button>
    </div>
    {failed ? <p role="alert">Benchmark API unavailable. Check the Explorer server and reset filters to retry.</p> :
      !data ? <p role="status">Reading saved evaluations…</p> : <>
      {data.sources.some(s=>s.unavailable) && <p role="alert">Incomplete dataset. Missing or invalid trials are excluded. Check the sources below.</p>}
      <p>Adherence is the mean per-attempt score. N/A indicates missing data or no qualifying successes.
        {held && ' Held-out records omit separate adherence scores. Gemini 3.5 Flash has no held-out trial.'}</p>
      <div className="cards">{Object.entries(data.summaries).map(([key,s])=>
        <Card key={key} name={data.models[key]} s={s}/>)}</div>
      {!data.rows.length && <p role="status">No evaluations match these filters.</p>}
      <section className="sources"><h2><FileText/>Dataset sources and selection</h2>
        <p>Trial numbers refer to each model’s own series. The deterministic baseline comes from the first listed file once per scenario and follows its trial filter. Raw files supply scenario context only.</p>
        {held ? <p>Held-out scorer in benchmark_heldout.py. GoogleAPIError is grouped as API error. No evaluator version is recorded.</p> :
          <p>Only evaluator v2.1 scores are included. Older evaluations and the duplicate benchmark_results.json are excluded.</p>}
        {filters.dataset==='timed' && <p>Selection follows visualize_final_results.py and final_comparison.csv. Gemini 3.5 Flash Lite timed trial 01 was a configuration-debug run with ValidationError for every model attempt. It is excluded along with untimed trials.</p>}
        {filters.dataset==='untimed' && <p>Historical trial only. Recorded durations precede the timed protocol and should not be pooled with timed results.</p>}
        {data.sources.map(s=><div key={s.file}>
          <small>Trial {s.trial} · Evaluator {s.evaluator}{s.baseline && ' · Baseline source'}{s.unavailable && ' · Unavailable'}</small>
          <code>{s.file}</code>{s.raw!==s.file && <code>{s.raw}</code>}
        </div>)}
      </section>
      <section className="records"><h2>Scenario evaluations · {data.rows.length}</h2>
        {data.rows.map(r=><details key={[r.model,r.trial,r.scenario_id].join('/')}>
          <summary>{r.scenario_id} · {r.name} · {data.models[r.model]} · Trial {r.trial}
            <span>{!r.success ? 'Failed' : r.all_constraints_matched ? 'Full match' : 'Incomplete match'}</span></summary>
          <p>{r.objective}</p>
          <p>Execution {r.success?'succeeded':'failed'} · Validation {r.valid?'passed':'not passed'} · Recorded time {seconds(r.response_time_seconds)}</p>
          <p>Parameter adherence {pct(r.parameter_adherence)} · Condition adherence {pct(r.condition_adherence)} · Full match {r.all_constraints_matched?'yes':'no'} · Error {r.error_category??'none'}</p>
          <code>{r.file}</code>
        </details>)}
      </section>
    </>}
  </div>
}
