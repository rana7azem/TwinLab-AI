import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import { generateDraft, acceptDraft } from '../src/features/experiments/services/agentDraft.ts';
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
const preview = { proposalId, draft, validation: { valid: true, errors: [] } };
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
  assert.deepEqual(states, [{ phase: 'generating' }, { phase: 'review', proposalId, draft }]);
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
  assert.equal(states.at(-1).message, 'Invalid parameter.');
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
