import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { generateDraft, acceptDraft, getCapabilities, parameterUnit } from '../src/features/experiments/services/agentDraft.ts';
import { isLiveRegistry, isLiveWorkspace, USE_MOCK_DATA } from '../src/services/api.ts';
import { liveDrafts } from '../src/features/experiments/services/liveDrafts.ts';

const fixture = (name) =>
  JSON.parse(
    readFileSync(
      new URL('../../contracts/api/v1/fixtures/experiment/valid/' + name + '.json', import.meta.url),
    ),
  );
const draft = fixture('create-wet-road');
const { objective } = draft.specification;
const proposalId = 'f37daf5e-a183-456b-8848-a34692fdcdec';
const preview = { proposalId, draft, validation: { valid: true, errors: [] }, planner: 'deterministic', model: null };
const gemini = { ...preview, planner: 'gemini', model: 'gemini-3.1-flash-lite' };
const saved = { ...fixture('response-basic'), ...draft, sourceType: 'ai_drafted' };

test('empty objectives and unreviewed states never submit', async (t) => {
  const fetch = t.mock.method(globalThis, 'fetch', async () => Response.json(preview));
  const states = [];
  const update = (s) => states.push(s);
  await generateDraft('  ', update);
  assert.equal(states.at(-1).phase, 'error');
  for (const phase of ['empty', 'error', 'saving', 'generating', 'saved']) {
    await acceptDraft({ phase }, update);
  }
  assert.equal(fetch.mock.callCount(), 0);
});

test('generation enters loading then review without saving and can be rejected', async (t) => {
  const fetch = t.mock.method(globalThis, 'fetch', async () => Response.json(preview));
  const states = [];
  await generateDraft(' ' + objective + ' ', (s) => states.push(s));
  assert.deepEqual(states, [{ phase: 'generating' }, { phase: 'review', ...preview }]);
  const [url, request] = fetch.mock.calls[0].arguments;
  assert.ok(url.endsWith('/engineering-agent/draft'));
  assert.equal(request.method, 'POST');
  assert.deepEqual(JSON.parse(request.body), { objective });
  assert.equal(fetch.mock.callCount(), 1);
});

test('explicit acceptance posts the reviewed draft then opens the returned Studio UUID', async (t) => {
  const fetch = t.mock.method(globalThis, 'fetch', async (_url, init) =>
    Response.json(saved, { status: init.method === 'POST' ? 201 : 200 }),
  );
  const states = [];
  await acceptDraft({ phase: 'review', proposalId, draft }, (s) => states.push(s));
  assert.deepEqual(states, [
    { phase: 'saving', proposalId, draft },
    { phase: 'saved', id: saved.id },
  ]);
  const [url, request] = fetch.mock.calls[0].arguments;
  assert.ok(url.endsWith('/engineering-agent/draft/accept'));
  assert.deepEqual(JSON.parse(request.body), { accepted: true, proposalId, draft });
  assert.deepEqual(await liveDrafts.get(states.at(-1).id), saved);
  assert.ok(fetch.mock.calls[1].arguments[0].endsWith('/experiments/' + saved.id));
});

test('invalid proposal, validation failures and service errors block saving', async (t) => {
  const fetch = t.mock.method(globalThis, 'fetch', async () =>
    Response.json({ ...preview, validation: { valid: false, errors: ['invalid'] } }),
  );
  const states = [];
  const update = (s) => states.push(s);
  await generateDraft(objective, update);
  assert.equal(states.at(-1).phase, 'error');
  fetch.mock.mockImplementation(async () =>
    Response.json({ detail: { errors: ['Invalid parameter.'] } }, { status: 422 }),
  );
  await generateDraft(objective, update);
  assert.match(states.at(-1).message, /Validation failed/);
  fetch.mock.mockImplementation(async () => Response.json({ detail: 'internal' }, { status: 502 }));
  await generateDraft(objective, update);
  assert.equal(states.at(-1).phase, 'error');
  assert.ok(!states.at(-1).message.includes('internal'));
});

test('save failures keep the proposal, stale proposals must be generated again', async (t) => {
  const fetch = t.mock.method(globalThis, 'fetch', async () =>
    Response.json({ detail: 'offline' }, { status: 503 }),
  );
  const states = [];
  const update = (s) => states.push(s);
  await acceptDraft({ phase: 'review', proposalId, draft }, update);
  assert.equal(states.at(-1).phase, 'review');
  assert.deepEqual(states.at(-1).draft, draft);
  fetch.mock.mockImplementation(async () => Response.json({ detail: 'changed' }, { status: 409 }));
  await acceptDraft(states.at(-1), update);
  assert.equal(states.at(-1).phase, 'error');
  assert.match(states.at(-1).message, /changed/);
  assert.equal(fetch.mock.callCount(), 2);
  for (const call of fetch.mock.calls) {
    assert.equal(JSON.parse(call.arguments[1].body).proposalId, proposalId);
  }
});

test('live F9 registry selection leaves the legacy workspace in demo mode', () => {
  assert.equal(USE_MOCK_DATA, true);
  assert.equal(isLiveRegistry(new URLSearchParams('mode=live')), true);
  assert.equal(isLiveRegistry(new URLSearchParams('mode=demo')), false);
});

test('assistant always uses live F9 while demo modules keep their own context', () => {
  for (const pathname of ['/assistant', '/assistant/']) {
    assert.equal(isLiveWorkspace({ pathname, search: '' }), true);
    assert.equal(isLiveWorkspace({ pathname, search: '?mode=demo' }), true);
  }
  assert.equal(isLiveWorkspace({ pathname: '/experiments', search: '?mode=live' }), true);
  assert.equal(isLiveWorkspace({ pathname: '/experiments', search: '?mode=demo' }), false);
  assert.equal(isLiveWorkspace({ pathname: '/simulation', search: '?mode=live' }), false);
});

test('capabilities use read-only server configuration and fail closed', async (t) => {
  const fetch = t.mock.method(globalThis, 'fetch');
  for (const status of ['disabled', 'credentials_missing', 'available']) {
    const config = { gemini: status, model: gemini.model };
    fetch.mock.mockImplementation(async () => Response.json(config));
    assert.deepEqual(await getCapabilities(), config);
    const [url, init] = fetch.mock.calls.at(-1).arguments;
    assert.ok(url.endsWith('/engineering-agent/capabilities'));
    assert.equal(init.method, 'GET');
  }
  fetch.mock.mockImplementation(async () => Response.json({ gemini: 'available' }));
  await assert.rejects(getCapabilities());
});

test('explicit Gemini sends no model, reviews actual provenance and rejects fallback', async (t) => {
  const fetch = t.mock.method(globalThis, 'fetch', async () => Response.json(gemini));
  const states = [];
  const run = () => generateDraft(objective, (s) => states.push(s), 'gemini');
  await run();
  assert.deepEqual(JSON.parse(fetch.mock.calls[0].arguments[1].body), { objective, planner: 'gemini' });
  assert.deepEqual(states.at(-1), { phase: 'review', ...gemini });
  for (const result of [preview, { ...gemini, model: null }, { ...gemini, draft: { specification: {
    ...draft.specification, objective: 'Changed',
  } } }]) {
    fetch.mock.mockImplementation(async () => Response.json(result));
    await run();
    assert.equal(states.at(-1).phase, 'error');
  }
});

test('cancellation suppresses stale success and failure even when fetch ignores abort', async (t) => {
  const fetch = t.mock.method(globalThis, 'fetch');
  for (const failed of [true, false]) {
    const request = new AbortController();
    const states = [];
    const update = (s) => states.push(s);
    const pending = Promise.withResolvers();
    fetch.mock.mockImplementation(async () => pending.promise);
    const stale = generateDraft(objective, update, 'gemini', request.signal);
    request.abort();
    assert.equal(fetch.mock.calls.at(-1).arguments[1].signal.aborted, true);
    fetch.mock.mockImplementation(async () => Response.json(preview));
    await generateDraft(objective, update);
    if (failed) pending.reject(new Error('private'));
    else pending.resolve(Response.json(gemini));
    await stale;
    assert.deepEqual(states.map((s) => s.phase), ['generating', 'generating', 'review']);
    assert.equal(states.at(-1).planner, 'deterministic');
  }
});

test('malformed receipts, scenarios and budgets cannot enter review', async (t) => {
  const fetch = t.mock.method(globalThis, 'fetch');
  for (const damage of [
    (p) => { p.proposalId = 'invalid'; },
    (p) => { p.draft.specification.scenarios[0].weather = { hidden: 'private' }; },
    (p) => { p.draft.specification.executionPlan.runCount = 0; },
    (p) => { p.draft.specification.scenarios[0].parameterDefinition.speedKmh = []; },
  ]) {
    const broken = structuredClone(gemini);
    damage(broken);
    fetch.mock.mockImplementation(async () => Response.json(broken));
    const states = [];
    await generateDraft(objective, (s) => states.push(s), 'gemini');
    assert.equal(states.at(-1).phase, 'error');
    assert.doesNotMatch(states.at(-1).message, /private/);
  }
});

test('45 second generation deadline is isolated from the default timeout', async (t) => {
  const delays = [];
  t.mock.method(globalThis, 'setTimeout', (fn, delay) => {
    delays.push(delay);
    queueMicrotask(fn);
  });
  const fetch = t.mock.method(globalThis, 'fetch', async (_, { signal }) =>
    new Promise((_, reject) => signal.addEventListener('abort', () => reject(signal.reason))));
  const states = [];
  await generateDraft(objective, (s) => states.push(s), 'gemini');
  assert.match(states.at(-1).message, /timed out/);
  await assert.rejects(getCapabilities());
  assert.deepEqual(delays, [45000, 15000]);
  assert.equal(fetch.mock.callCount(), 2);
});

test('provider failures are sanitized with no retry or fallback', async (t) => {
  const fetch = t.mock.method(globalThis, 'fetch');
  const states = [];
  for (const [status, code, pattern] of [
    [503, 'gemini_disabled', /disabled/], [503, 'gemini_credentials_missing', /credentials/],
    [504, 'generation_timeout', /timed out/], [502, 'generation_failed', /Generation failed/],
    [422, 'unsupported_parameter', /ambiguous/],
  ]) {
    fetch.mock.mockImplementation(async () => Response.json({ detail: { code, errors: ['private'] } }, { status }));
    await generateDraft(objective, (s) => states.push(s), 'gemini');
    assert.equal(states.at(-1).phase, 'error');
    assert.match(states.at(-1).message, pattern);
    assert.doesNotMatch(states.at(-1).message, /private/);
  }
  assert.equal(fetch.mock.callCount(), 5);
});

test('single acceptance in flight, safe replay of the same snapshot opens persisted Studio', async (t) => {
  const states = [];
  const update = (s) => states.push(s);
  const review = { ...gemini, phase: 'review' };
  const fetch = t.mock.method(globalThis, 'fetch', async () => { throw new Error('lost response'); });
  await Promise.all([acceptDraft(review, update), acceptDraft(review, update)]);
  assert.equal(fetch.mock.callCount(), 1);
  const retry = states.at(-1);
  assert.equal(retry.phase, 'review');
  assert.equal(retry.draft, review.draft);
  assert.equal(retry.model, review.model);
  fetch.mock.mockImplementation(async () => Response.json(saved));
  await acceptDraft(retry, update);
  for (const call of fetch.mock.calls)
    assert.deepEqual(JSON.parse(call.arguments[1].body), { accepted: true, proposalId, draft });
  assert.deepEqual(states.at(-1), { phase: 'saved', id: saved.id });
  assert.deepEqual(await liveDrafts.get(saved.id), saved);
});

test('canonical parameter units distinguish roles, quantities and unsupported names', () => {
  for (const key of ['speedKmh', 'initialSpeedKmh', 'targetSpeedKmh', 'leadVehicleSpeedKmh', 'approachSpeedKmh'])
    assert.equal(parameterUnit(key), 'km/h');
  for (const key of ['followingDistanceMeters', 'targetFollowingDistanceMeters', 'visibilityMeters',
    'obstacleDistanceMeters', 'lidarPointCloudNoiseStdDevMeters']) assert.equal(parameterUnit(key), 'm');
  assert.equal(parameterUnit('friction'), 'dimensionless');
  assert.equal(parameterUnit('lateralWindSpeedMps'), 'm/s');
  assert.equal(parameterUnit('unknown'), 'unit unspecified');
});
