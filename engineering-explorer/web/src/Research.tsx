import { useState } from 'react'
import { Copy, Download } from 'lucide-react'
import './research.css'

export type Snapshot = {json:string, filename:string, model:string}

export function ExportControls({snapshot}:{snapshot?:Snapshot}) {
  const [notice,set] = useState('')
  async function copy() {
    if (!snapshot) return
    try {
      await navigator.clipboard.writeText(snapshot.json)
      set('JSON copied')
    } catch {
      set('Clipboard unavailable. Download the JSON instead.')
    }
  }
  function download() {
    if (!snapshot) return
    const a = document.createElement('a')
    a.href = URL.createObjectURL(new Blob([snapshot.json], {type:'application/json'}))
    a.download = snapshot.filename
    a.click()
    setTimeout(()=>URL.revokeObjectURL(a.href),1000)
  }
  return <div className="exports">
    <button disabled={!snapshot} onClick={download}><Download/>Download JSON</button>
    <button disabled={!snapshot} onClick={copy}><Copy/>Copy JSON</button>
    <span aria-live="polite">{notice}</span>
    {snapshot && <p>Last completed proposal · Includes the submitted objective. Research JSON only, outside the production Experiment v1 contract.</p>}
  </div>
}

export function Methodology() {
  return <article className="methods">
    <h2>Methodology</h2>
    <section><h3>From objective to proposal</h3>
      <p>The Explorer runs the existing Engineering Agent graph in an isolated Python worker. The local baseline chooses a wet-braking template or a generic road template. Gemini receives the objective and returns structured fields. The planner converts these into the same Pydantic ExperimentDraft used by the baseline.</p>
      <ol>
        <li><code>understand_request</code> trims the objective and rejects empty input.</li>
        <li><code>plan_experiment</code> creates a scenario, finite numeric ranges, metrics and a run budget of 1–10,000. The Gemini adapter rejects duplicate parameter names.</li>
        <li><code>validate_plan</code> checks the draft schema and deterministic rules for the objective, metrics and run count. Passing these checks does not establish that every requested constraint was met.</li>
        <li><code>prepare_mock_scenario</code> creates an in-memory identifier for a valid draft. Invalid drafts have no mock scenario.</li>
      </ol>
      <p>Node durations use observed LangGraph task starts and finishes. Server elapsed time includes worker startup through proposal validation. Neither measures simulated driving time.</p>
    </section>
    <section><h3>Reading the parameter space</h3>
      <p>Multiply the distinct value counts across all dimensions to count proposed combinations. The run budget is independent. One axis forms a number line. Two form a grid. Additional dimensions are projected onto the chosen pair. The display samples up to 24 line points or 16 × 12 grid points, retaining endpoints. Physical feasibility and safety remain untested.</p>
    </section>
    <section><h3>Research datasets and trial selection</h3>
      <p>The timed comparison uses eight objectives per trial. Gemini 3.1 Flash Lite contributes trials 01 and 02, Gemini 3.5 Flash Lite 02 and 03, and Gemini 3.5 Flash 01. The 3.5 Flash Lite configuration-debug trial 01 recorded validation errors on every model attempt and is excluded.</p>
      <p>The three held-out objectives use trial 01 from each Lite model. The older untimed 3.5 Flash Lite trial 01 stays separate. Only the first selected file supplies baseline rows per dataset. Earlier evaluator versions and the duplicate benchmark_results.json are excluded.</p>
      <p>Execution and validation rates divide successful and valid records respectively by all selected attempts. Evaluator v2.1 averages the fractions of parameter and condition checks met per attempt. The held-out scorer stores full matches without separate adherence scores. Full match requires successful execution, validity and all expected constraints. The dashboard shows both all-attempt and successful-only denominators. Mean response time uses successes only. Missing or undefined metrics display N/A.</p>
    </section>
    <section><h3>What the recorded trials show</h3>
      <p>Timed full matches were 0/8 for the baseline, 13/16 for 3.1 Flash Lite, 12/16 for 3.5 Flash Lite and 0/8 for 3.5 Flash. Both Lite models matched every successful timed response. Flash had no successful timed responses. Held-out full matches were 0/3, 3/3 and 2/3 for the baseline and the two Lite models respectively.</p>
      <p>Small samples, repeated objectives, timeouts and provider availability limit generalization. These results measure planning on recorded tasks. They cannot establish a universal ranking or driving safety.</p>
      <small>Repository sources</small>
      <p>backend/benchmarks/README.md · evaluate_results.py · benchmark_heldout.py · visualize_final_results.py · final_visualizations/final_comparison.csv</p>
    </section>
    <section><h3>Human review and Simulation Hub</h3>
      <p>Review assumptions, units, constraints and run budget before considering any execution. The standalone Explorer has no production acceptance, persistence or run submission. Production TwinLab manages its own Experiment v1 lifecycle. Simulator adapters belong behind the Simulation Hub boundary. Downloading research JSON grants no approval and performs no simulation or safety verification.</p>
      <p>See docs/development/engineering-agent-experimental.md and docs/integrations/simulation-hub.md.</p>
    </section>
  </article>
}
