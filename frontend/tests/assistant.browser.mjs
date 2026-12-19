// Exercise the built application without contacting the backend or any external service.
import assert from 'node:assert/strict';
import { mkdtemp, readFile } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { chromium } from 'playwright-core';
import { preview } from 'vite';

const fixture = async (name) => JSON.parse(await readFile(
  '../contracts/api/v1/fixtures/experiment/valid/' + name + '.json', 'utf8',
));
const draft = await fixture('create-wet-road');
draft.specification.scenarios[0].parameterDefinition.friction = [0.3, 0.5, 0.7];
const saved = { ...await fixture('response-basic'), ...draft, sourceType: 'ai_drafted' };
const proposalId = 'f37daf5e-a183-456b-8848-a34692fdcdec';
const model = 'gemini-3.1-flash-lite';
const { objective } = draft.specification;
const folder = await mkdtemp(join(tmpdir(), 'TwinLab-assistant-'));
console.log('Screenshots', folder);
const server = await preview({ configFile: false, preview: { host: '127.0.0.1', port: 15734, strictPort: true } });
const origin = 'http://127.0.0.1:15734';
let browser;
try {
  browser = await chromium.launch({ channel: process.env.BROWSER_CHANNEL || 'msedge' });
  for (const width of [1440, 390]) {
    const page = await browser.newPage({ viewport: { width, height: width === 390 ? 844 : 1080 } });
    page.setDefaultTimeout(6000);
    const errors = [], requests = [], accepts = [];
    let availability = 'disabled', pending = false, fail = false;
    page.on('pageerror', (error) => errors.push(error.message));
    await page.route('**/*', async (route) => {
      const req = route.request();
      const url = new URL(req.url());
      const path = url.pathname;
      if (!['xhr', 'fetch'].includes(req.resourceType()))
        return url.origin === origin ? route.continue() : route.abort();
      const send = (json, status = 200) => route.fulfill({ json, status });
      if (path.endsWith('/engineering-agent/capabilities')) return send({ gemini: availability, model });
      if (path.endsWith('/engineering-agent/draft')) {
        const data = req.postDataJSON();
        requests.push(data);
        if (pending) await new Promise((resolve) => setTimeout(resolve, 700));
        if (fail) return send({ detail: 'provider private text' }, 502);
        return send({ proposalId, draft, validation: { valid: true, errors: [] },
          planner: data.planner ?? 'deterministic', model: data.planner ? model : null });
      }
      if (path.endsWith('/engineering-agent/draft/accept')) {
        accepts.push(req.postDataJSON());
        return accepts.length === 1 ? send({}, 503) : send(saved);
      }
      if (path.endsWith('/experiments/' + saved.id)) return send(saved);
      if (path.endsWith('/experiments')) return send([]);
      errors.push(path);
      return route.abort();
    });
    const button = (name) => page.getByRole('button', { name, exact: true });
    const input = page.getByLabel('Engineering objective prompt');
    const gemini = page.locator('input[value=gemini]');
    const accept = button('Accept and save draft');
    const submit = () => button('Formulate Draft').click();
    const shot = async (name) => {
      assert.equal(await page.evaluate(() => document.documentElement.scrollWidth), width);
      await page.screenshot({ path: join(folder, name + '-' + width + '.png'), fullPage: true });
    };
    await page.goto(origin + '/assistant');
    await page.getByText('Disabled by the server').waitFor();
    assert(await gemini.isDisabled());
    assert(await page.locator('input[value=deterministic]').isChecked());
    await input.fill(objective);
    await submit();
    await accept.waitFor();
    assert.deepEqual(requests[0], { objective });
    await button('Reject proposal').click();
    assert.equal(await accept.count(), 0);
    assert.equal(accepts.length, 0);
    availability = 'available';
    await page.reload();
    await gemini.check();
    await input.fill(objective);
    pending = true;
    await submit();
    await button('Cancel generation').click();
    pending = false;
    await page.waitForTimeout(800);
    assert.equal(requests.length, 2, 'Cancelling must not submit another objective');
    assert.equal(await accept.count(), 0);
    fail = true;
    await submit();
    await page.getByText(/Generation failed/).waitFor();
    assert(!(await page.locator('body').innerText()).includes('provider private text'));
    fail = false;
    await submit();
    await accept.waitFor();
    await input.fill('Changed objective');
    assert.equal(await accept.count(), 0);
    await page.reload();
    await gemini.check();
    await input.fill(objective);
    await submit();
    await accept.waitFor();
    assert.deepEqual(requests.at(-1), { objective, planner: 'gemini' });
    const panel = await page.getByLabel('Proposal review').innerText();
    for (const text of [model, objective, 'km/h', '30, 50, 70', '0.3, 0.5, 0.7',
      'time_to_collision', 'Structural validation passed', 'Proposed runs', '9']) assert(panel.includes(text));
    assert.doesNotMatch(await page.locator('body').innerText(), /Mock Mode|Prior failure runs|Proposed Experiment Actions/);
    await shot('review');
    await accept.click();
    await button('Retry acceptance').waitFor();
    assert.equal(page.url(), origin + '/assistant');
    await button('Retry acceptance').click();
    await button('Save changes').waitFor();
    assert.deepEqual(accepts, [1, 2].map(() => ({ proposalId, accepted: true, draft })));
    assert.equal(page.url(), origin + '/experiments?mode=live&draft=' + saved.id);
    await page.reload();
    await button('Save changes').waitFor();
    await shot('studio');
    await button('Registry').click();
    await button('Draft with Engineering Agent').click();
    await page.locator('textarea').fill(objective);
    await button('Generate proposal').click();
    await accept.waitFor();
    await button('Reject proposal').click();
    await button('Draft with Engineering Agent').waitFor();
    assert.deepEqual(errors, []);
    await page.close();
    console.log('Passed at width', width);
  }
} finally {
  await browser?.close();
  await server.close();
}
