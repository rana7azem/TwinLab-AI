import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import {
  errorText,
  isConflict,
  liveDrafts,
  pageSize,
  reconcile,
  toForm,
  toSpecification,
} from '../src/features/experiments/services/liveDrafts.ts';

const fixture = (name) =>
  JSON.parse(
    readFileSync(
      new URL('../../contracts/api/v1/fixtures/experiment/valid/' + name + '.json', import.meta.url),
    ),
  );
const original = fixture('response-basic');
const wet = fixture('create-wet-road');
const response = (data, status = 200) => Response.json(data, { status });

test('round trips the shared v1 specification fixtures without demo fields', () => {
  for (const name of ['create-basic', 'create-wet-road', 'replace-basic']) {
    const { specification } = fixture(name);
    assert.deepEqual(toSpecification(toForm(specification)), specification);
  }
});

test('rejects empty objectives, invalid budgets and invalid scenario parameters', () => {
  assert.throws(() => toSpecification(toForm()), /objective/);
  const form = toForm(wet.specification);
  assert.throws(() => toSpecification({ ...form, runs: '0' }), /positive/);
  for (const parameters of ['bad', '{}', '{"speedKmh":[]}', '{"x":{"min":2}}']) {
    form.scenarios[0].parameters = parameters;
    assert.throws(() => toSpecification(form), /Scenario 1/);
  }
});

test('page lookahead, detail and empty results', async (t) => {
  const fetch = t.mock.method(globalThis, 'fetch', async (url) => {
    if (url.endsWith(original.id)) return response(original);
    if (url.endsWith('offset=10')) return response([]);
    return response(Array(pageSize + 1).fill(original));
  });
  const page = await liveDrafts.list(0);
  assert.equal(page.rows.length, pageSize);
  assert.equal(page.more, true);
  assert.match(fetch.mock.calls[0].arguments[0], /experiments\?limit=11&offset=0$/);
  assert.deepEqual(await liveDrafts.list(10), { rows: [], more: false });
  assert.deepEqual(await liveDrafts.get(original.id), original);
});

test('sends only the canonical create and replacement request fields', async (t) => {
  const fetch = t.mock.method(globalThis, 'fetch', async (url, options) =>
    response({ ...original, ...wet, specificationVersion: options.method === 'POST' ? 1 : 2 }),
  );
  const form = { ...toForm(wet.specification), id: 'exp-demo', approvedBy: 'demo' };
  const created = await liveDrafts.save(form, null);
  assert.equal(created.id, original.id);
  const replaced = await liveDrafts.save(form, original);
  assert.equal(replaced.specificationVersion, 2);
  const [[postUrl, post], [putUrl, put]] = fetch.mock.calls.map((call) => call.arguments);
  assert.ok(postUrl.endsWith('/experiments'));
  assert.equal(putUrl, postUrl + '/' + original.id);
  assert.equal(post.method, 'POST');
  assert.equal(put.method, 'PUT');
  assert.deepEqual(JSON.parse(post.body), wet);
  assert.deepEqual(JSON.parse(put.body), { ...wet, expectedSpecificationVersion: 1 });
});

test('rejects demo and malformed identifiers before any HTTP call', async (t) => {
  const fetch = t.mock.method(globalThis, 'fetch', async () => response(original));
  for (const id of ['exp-001', 'scen-eb-wet', '../experiments', '']) {
    await assert.rejects(liveDrafts.get(id), /UUID/);
    await assert.rejects(liveDrafts.save(toForm(original.specification), { ...original, id }), /UUID/);
  }
  assert.equal(fetch.mock.callCount(), 0);
});

test('409 keeps local edits and requires explicit reconciliation against fresh version', async (t) => {
  const latest = {
    ...original,
    specificationVersion: 2,
    specification: { ...original.specification, name: 'Remote' },
  };
  const fetch = t.mock.method(globalThis, 'fetch', async (_url, options) => {
    if (options.method === 'GET') return response(latest);
    const body = JSON.parse(options.body);
    if (body.expectedSpecificationVersion === 1)
      return response({ detail: { code: 'version_conflict' } }, 409);
    return response({ ...latest, specification: body.specification, specificationVersion: 3 });
  });
  const local = { ...toForm(original.specification), objective: 'Local' };
  await assert.rejects(liveDrafts.save(local, original), isConflict);
  assert.equal(fetch.mock.callCount(), 1);
  const server = await liveDrafts.get(original.id);
  const merged = reconcile(toForm(server.specification), local, ['objective']);
  assert.equal(fetch.mock.callCount(), 2);
  const saved = await liveDrafts.save(merged, server);
  assert.equal(JSON.parse(fetch.mock.calls[2].arguments[1].body).expectedSpecificationVersion, 2);
  assert.deepEqual(saved.specification, { objective: 'Local', name: 'Remote', scenarios: [] });
});

test('reports validation and identity errors and rejects empty success responses', async (t) => {
  const fetch = t.mock.method(globalThis, 'fetch', async () =>
    response({ detail: [{ loc: ['body', 'objective'], msg: 'missing' }] }, 422),
  );
  await assert.rejects(
    liveDrafts.save(toForm(original.specification), null),
    (e) => errorText(e) === 'body.objective: missing',
  );
  fetch.mock.mockImplementation(async () =>
    response({ detail: { code: 'development_identity_unavailable' } }, 503),
  );
  await assert.rejects(liveDrafts.list(0), (e) => errorText(e).includes('development engineer'));
  fetch.mock.mockImplementation(async () => new Response(null, { status: 204 }));
  await assert.rejects(liveDrafts.save(toForm(original.specification), null), /Unexpected/);
});
