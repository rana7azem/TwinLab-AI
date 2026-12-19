import assert from 'node:assert/strict'
import { mkdir } from 'node:fs/promises'
import { chromium } from 'playwright-core'
import { preview } from 'vite'

const captures = '../test-results'
await mkdir(captures,{recursive:true})
const port = Number(process.env.EXPLORER_TEST_PORT || 8011)
if (!Number.isInteger(port) || port<1 || port>65535) throw new Error('Invalid test API port')
const origin = 'http://127.0.0.1:15174'
const server = await preview({configFile:false, preview:{
  host:'127.0.0.1', port:15174, strictPort:true,
  proxy:{'/explorer/api':'http://127.0.0.1:'+port}
}})
try {
const browser = await chromium.launch({ channel: 'msedge' })
try {
  const page = await browser.newPage({ viewport: { width: 1440, height: 960 } })
  page.setDefaultTimeout(8000)
  await page.context().grantPermissions(['clipboard-read','clipboard-write'],{origin})
  await page.route('**/executions/*',async route=>{
    const req=route.request()
    if(req.method()==='POST' && req.postDataJSON().planner!=='baseline') return route.abort()
    return route.continue()
  })
  await page.goto(origin)
  const submit = page.locator('.submit')
  const input = page.locator('textarea')
  const download = page.getByRole('button',{name:'Download JSON'})
  const copy = page.getByRole('button',{name:'Copy JSON'})
  assert(await download.isDisabled() && await copy.isDisabled())
  await input.fill('   ')
  assert(await submit.isDisabled())
  await page.getByText('Wet braking', {exact:true}).click()
  await page.evaluate(() => {
    const original = window.fetch
    window.fetch = async (...args) => {
      const response = await original(...args)
      if (String(args[0]).includes('/executions/') && args[1]?.method === 'POST') {
        window.fetch = original
        window.capturedProposal = response.clone().text().then(text => {
          const last = text.trim().split('\n\n').at(-1)
          return JSON.parse(last.slice(6)).proposal
        })
      }
      return response
    }
  })
  const pending = page.waitForResponse(r => r.url().includes('/executions/'))
  await submit.click()
  const response = await pending
  assert.equal(response.status(), 200)
  assert.match(response.headers()['content-type'], /text\/event-stream/)
  // Read the delivered SSE frames in the page. Edge can discard streamed bodies
  // before the DevTools Network.getResponseBody call.
  await page.waitForFunction(() => !!window.capturedProposal)
  const data = await page.evaluate(() => window.capturedProposal)
  await page.getByText(data.scenario.mock_scenario_id, {exact:true}).waitFor()
  const output = await page.locator('.result').innerText()
  for (const value of [data.draft.scenario.name, 'friction_coefficient', 'time_to_collision', 'validation passed']) {
    assert(output.includes(value))
  }
  assert.equal(data.draft.number_of_runs, 9)
  const readDownload = async () => {
    const pending = page.waitForEvent('download')
    await download.click()
    const file = await pending
    const chunks = []
    for await (const chunk of await file.createReadStream()) chunks.push(chunk)
    return {name:file.suggestedFilename(),text:Buffer.concat(chunks).toString()}
  }
  const first = await readDownload()
  const record = JSON.parse(first.text)
  const id = response.url().split('/').at(-1)
  assert.equal(first.name,'twinlab-research-proposal-'+id+'.json')
  assert.equal(record.execution_id,id)
  assert.equal(record.status,'proposal_only')
  assert.equal(record.simulation_executed,false)
  assert.equal(record.safety_verified,false)
  assert.equal(record.model,'deterministic')
  assert.equal(record.planner,'baseline')
  assert.equal(record.objective,data.draft.objective)
  assert.deepEqual(record.draft,data.draft)
  assert.deepEqual(record.validation,data.validation)
  assert.deepEqual(record.mock_scenario,data.scenario)
  assert.equal(record.trace.length,8)
  assert(record.elapsed_ms>0 && Date.parse(record.generated_at)>0)
  await input.fill('Changed after completion')
  await page.locator('#planner').selectOption('llm')
  assert.equal(await page.locator('#model').inputValue(),'gemini-3.1-flash-lite')
  await page.locator('#model').selectOption('gemini-3.5-flash-lite')
  await copy.click()
  await page.getByText('JSON copied').waitFor()
  assert.deepEqual(JSON.parse(await page.evaluate(()=>navigator.clipboard.readText())),record)
  await page.locator('#planner').selectOption('baseline')
  await input.fill(record.objective)
  await page.getByRole('button',{name:'Methodology'}).click()
  await page.getByText('Human review and Simulation Hub').waitFor()
  await page.screenshot({path:captures+'/methodology.png',fullPage:true})
  await page.setViewportSize({width:390,height:844})
  assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
  await page.screenshot({path:captures+'/methodology-mobile.png',fullPage:true})
  await page.setViewportSize({width:1440,height:960})
  await page.getByRole('button',{name:'Playground'}).click()
  assert.deepEqual(await readDownload(),first)
  console.log('PASS download, filename, clipboard, metadata, immutable snapshot, methodology desktop/mobile')
  assert.equal(await page.locator('#trace details').count(), 4)
  await page.locator('#trace summary').nth(1).click()
  const points = page.locator('.plane button')
  assert.equal(await points.count(), 9)
  await points.first().hover()
  assert.match(await page.getByRole('tooltip').innerText(), /speed \(km\/h\): 30 .*friction coefficient \(unitless\): 0.3/)
  await page.screenshot({ path: captures+'/export.png', fullPage: true })
  await page.getByRole('button',{name:'Benchmarks'}).click()
  const records = page.locator('.records details')
  const view = page.locator('.bench')
  async function checkRows(count) {
    await view.getByText('Scenario evaluations · '+count,{exact:true}).waitFor()
    assert.equal(await records.count(),count)
  }
  await checkRows(48)
  assert.equal(await view.locator('.cards section').count(),4)
  assert.match(await view.locator('.cards section').last().innerText(),/N\/A/)
  await page.screenshot({path:captures+'/benchmarks.png'})
  await view.getByLabel('model').selectOption('gemini-3.5-flash-lite')
  await checkRows(16)
  await view.getByLabel('trial').selectOption('02')
  await checkRows(8)
  await view.getByLabel('scenario').selectOption('S01')
  await checkRows(1)
  await records.locator('summary').click()
  assert.match(await records.innerText(),/heavy rain/)
  await view.getByLabel('Dataset').selectOption('heldout')
  await checkRows(9)
  await page.setViewportSize({width:390,height:844})
  assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
  await view.locator('.cards').scrollIntoViewIfNeeded()
  await page.screenshot({path:captures+'/benchmarks-mobile.png'})
  await view.getByLabel('Dataset').selectOption('untimed')
  await checkRows(16)
  await page.getByRole('button',{name:'Playground'}).click()
  assert.equal(await points.count(),9)
  console.log('PASS dashboard filters, sources, scenario details, three datasets, mobile, retained Playground')
  await page.setViewportSize({ width: 390, height: 844 })
  await page.getByText('Dry road', {exact:true}).click()
  await submit.click()
  await page.getByRole('heading', {name:'Initial engineering scenario'}).waitFor()
  assert((await page.locator('strong').innerText()).startsWith('3'))
  assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth))
  assert.equal(await page.locator('.line button').count(), 3)
  await points.last().focus()
  assert.match(await page.getByRole('tooltip').innerText(), /70/)
  await page.screenshot({ path: captures+'/parameters-mobile.png', fullPage: true })
  await submit.click()
  await page.getByText('Cancel execution').click()
  await page.getByText('Execution cancelled').waitFor()
  assert(await download.isDisabled())
  await page.getByText('Live LLM').click()
  assert.equal(await page.locator('#model').inputValue(),'gemini-3.5-flash-lite')
  await page.locator('#model').selectOption('gemini-3.5-flash-lite')
  await page.route('**/executions/*', async route => {
    if (route.request().method() === 'DELETE') return route.continue()
    assert.equal(route.request().postDataJSON().model, 'gemini-3.5-flash-lite')
    await page.getByText('Generating proposal…').waitFor()
    assert(await download.isDisabled())
    const events = [{type:'node',node:'plan_experiment',status:'failed',ms:1,update:{}},
      {type:'error',category:'quota',message:'Check project quota.'}]
    await route.fulfill({contentType:'text/event-stream',body:events.map(e=>'data: '+JSON.stringify(e)+'\n\n').join('')})
  })
  await submit.click()
  await page.getByRole('alert').waitFor()
  await page.locator('#trace summary').click()
  assert.match(await page.locator('#trace pre').innerText(),/quota/)
  assert(await download.isDisabled() && await copy.isDisabled())
  assert(await submit.isEnabled())
  await page.route('**/executions/*',route=>route.fulfill({contentType:'text/event-stream',
    body:'data: '+JSON.stringify({type:'complete',execution_id:id,proposal:data})+'\n\n'}),{times:1})
  await submit.click()
  await page.getByRole('alert').filter({hasText:'Execution ID mismatch.'}).waitFor()
  assert(await download.isDisabled())
  await page.route('**/executions/*',route=>route.fulfill({contentType:'text/event-stream',
    body:'data: '+JSON.stringify({type:'complete',proposal:data})+'\n\n'}),{times:1})
  await submit.click()
  await page.getByRole('alert').filter({hasText:'Missing execution metadata'}).waitFor()
  assert(await download.isDisabled() && await copy.isDisabled())
  // All Gemini-mode submissions below are fulfilled locally, including malformed cases.
  let requests = 0
  let ranges
  await page.route('**/executions/*', async route => {
    if (route.request().method() !== 'POST') return route.continue()
    requests++
    const proposal = {...data, draft:{...data.draft, parameter_ranges:ranges, number_of_runs:7}}
    await route.fulfill({contentType:'text/event-stream',
      body:'data: '+JSON.stringify({type:'complete',proposal,execution_id:route.request().url().split('/').at(-1),
        planner:'llm',model:route.request().postDataJSON().model,generated_at:new Date().toISOString(),elapsed_ms:2})+'\n\n'})
  })
  async function fixture(values) {
    ranges = values
    const sent = page.waitForResponse(r=>r.url().includes('/executions/') && r.request().method()==='POST')
    await submit.click()
    await sent
    await page.locator('.result').waitFor()
  }
  await fixture({speed_kmh:[50,10,10], gap_m:[1,2,3], angle_deg:[-10,20,30,40]})
  assert.equal(await page.locator('.counts output').innerText(),'24')
  assert.equal(await points.count(),6)
  assert.equal(await page.locator('.counts span').last().evaluate(el=>el.lastChild.textContent),'7')
  await page.getByLabel('X axis').selectOption('2')
  assert.equal(await points.count(),12)
  await page.getByLabel('Y axis').selectOption('2')
  assert.equal(await page.getByLabel('X axis').inputValue(),'1')
  await points.first().click()
  assert.match(await page.getByRole('tooltip').innerText(), /angle \(°\): -10/)
  assert.equal(requests,1)
  const gemini = JSON.parse((await readDownload()).text)
  assert.equal(gemini.model,'gemini-3.5-flash-lite')
  assert.equal(gemini.planner,'llm')
  assert.deepEqual(gemini.draft.parameter_ranges,ranges)
  assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth))
  const big = Array.from({length:10000},(_,i)=>i)
  await fixture({a:big,b:big,c:big,d:big,e:big})
  assert.equal(await page.locator('.counts output').innerText(),'100,000,000,000,000,000,000')
  assert.equal(await points.count(),192)
  assert.equal(await page.locator('.range b').count(),60)
  await page.getByText(/Sampled 192/).waitFor()
  await fixture({a:big})
  assert.equal(await points.count(),24)
  await fixture({a:[-1,-1]})
  assert.equal(await points.count(),1)
  for (const bad of [{}, {a:[]}, {a:[null]}, {a:null}]) {
    await fixture(bad)
    await page.getByText(/Parameter space unavailable/).waitFor()
    assert.equal(await points.count(),0)
  }
  console.log('PASS number line, grid, projection, units, tooltips, unique counts, bounded sampling, invalid ranges')
  console.log('PASS blank input, SSE wet and dry proposals, trace details, mobile, cancellation, model selection, loading and error controls')
} finally {
  await browser.close()
}
} finally {
  await server.close()
}
