import assert from 'node:assert/strict';
import test from 'node:test';
import {
  applyCandidateReviewToSession,
  buildDraftExperiment,
  computeApprovalPayload,
  computeValidationResult,
} from '../src/lib/experimentLogic';
import { evaluateValidationChecks } from '../src/lib/validation';
import {
  ApiError,
  USE_MOCK_DATA,
  isLiveRegistry,
  apiClient,
  setAuthTokenProvider,
} from '../src/services/api';
import { experimentsService } from '../src/features/experiments/services/experimentsService';
import { scenariosService } from '../src/features/scenarios/services/scenariosService';
import { simulationService } from '../src/features/simulation/services/simulationService';
import { assistantService } from '../src/features/assistant/services/assistantService';
import { workspaceService } from '../src/services/workspaceService';
import { INITIAL_EXPERIMENTS, INITIAL_RED_TEAM_SESSION, INITIAL_SCENARIOS } from '../src/services/mockData';

const EXPECTED_MOCK_MODE = (globalThis as { __EXPECTED_MOCK_MODE__?: boolean }).__EXPECTED_MOCK_MODE__;

test('build mode flag matches test target', () => {
  assert.equal(USE_MOCK_DATA, EXPECTED_MOCK_MODE);
  // F9 uses the build default and explicit route overrides independently of legacy transports.
  assert.equal(isLiveRegistry(new URLSearchParams()), !EXPECTED_MOCK_MODE);
  assert.equal(isLiveRegistry(new URLSearchParams('mode=live')), true);
  assert.equal(isLiveRegistry(new URLSearchParams('mode=demo')), false);
});

test('experimentLogic handles empty database safely without fabrication', () => {
  const draft = buildDraftExperiment(
    [],
    [],
    {
      title: 'Wet Braking Baseline',
      objective: '',
      speedMin: 35,
      speedMax: 65,
      frictionMin: 0.25,
      frictionMax: 0.45,
      targetRuns: 15,
    },
    { isDemoData: false, isPersisted: false }
  );

  assert.equal(draft.code, 'EXP-001');
  assert.equal(draft.scenarioId, '');
  assert.equal(draft.status, 'DRAFT');
  assert.equal(draft.isPersisted, false);
  assert.equal(draft.isDemoData, false);

  const checks = evaluateValidationChecks(draft);
  const objectiveCheck = checks.find((c) => c.id === 'chk-obj');
  assert.ok(objectiveCheck);
  assert.equal(objectiveCheck.passed, false, 'Empty objective must fail schema validation');

  const { updated, allPassed } = computeValidationResult(draft, '2026-12-05 10:00');
  assert.equal(allPassed, false);
  assert.equal(updated.status, 'DRAFT');

  const approval = computeApprovalPayload(updated, 'Maya Akl', '2026-12-05 10:01');
  assert.equal(approval.allPassed, false);
  assert.equal(approval.payload, null);
});

test('experimentLogic validation & approval transition passes when all parameters are valid', () => {
  const draft = buildDraftExperiment(
    INITIAL_EXPERIMENTS,
    INITIAL_SCENARIOS,
    {
      title: 'Wet Braking Verification',
      objective: 'Verify braking policy on low-friction wet urban asphalt with pedestrian crossing.',
      scenarioId: INITIAL_SCENARIOS[0].id,
      speedMin: 40,
      speedMax: 75,
      frictionMin: 0.25,
      frictionMax: 0.5,
      targetRuns: 20,
    },
    { isDemoData: false, isPersisted: false }
  );

  assert.equal(draft.code, 'EXP-027');
  assert.equal(draft.status, 'DRAFT');

  const validated = computeValidationResult(draft, '2026-12-05 10:05');
  assert.equal(validated.allPassed, true);
  assert.equal(validated.updated.status, 'VALIDATED');

  // Verify speed inversion fails parameter validation
  const invalidSpeed = {
    ...draft,
    parameters: {
      ...draft.parameters,
      speedKmh: { ...draft.parameters.speedKmh, min: 90, max: 50 },
    },
  };
  const failed = computeValidationResult(invalidSpeed, '2026-12-05 10:06');
  assert.equal(failed.allPassed, false);
  assert.equal(failed.updated.status, 'DRAFT');
  assert.equal(failed.updated.validationChecks.find((c) => c.id === 'chk-param')?.passed, false);

  // Approve validated experiment
  const approved = computeApprovalPayload(validated.updated, 'Maya Akl', '2026-12-05 10:07');
  assert.equal(approved.allPassed, true);
  assert.ok(approved.payload);
  assert.equal(approved.payload.status, 'QUEUED');
  assert.equal(approved.payload.approvedBy, 'Maya Akl');
  assert.equal(approved.payload.approvedAt, '2026-12-05 10:07');
});

test('applyCandidateReviewToSession never fabricates promoted records when backend omits them', () => {
  const candId = INITIAL_RED_TEAM_SESSION.candidateScenarios[0].id;
  const approvedNoPromotion = applyCandidateReviewToSession(
    INITIAL_RED_TEAM_SESSION,
    candId,
    'APPROVED_FOR_QUEUE'
  );
  const updatedCand = approvedNoPromotion.candidateScenarios.find((c) => c.id === candId);
  assert.ok(updatedCand);
  assert.equal(updatedCand.approvalStatus, 'APPROVED_FOR_QUEUE');
  assert.equal(updatedCand.promotionStatus, 'NOT_PROMOTED');
  assert.equal(updatedCand.promotedExperimentId, null);
  assert.equal(updatedCand.promotedRunId, null);

  const createdExp = { ...INITIAL_EXPERIMENTS[0], id: 'exp-promoted-1', code: 'EXP-099', isPersisted: true };
  const approvedWithPromotion = applyCandidateReviewToSession(
    INITIAL_RED_TEAM_SESSION,
    candId,
    'APPROVED_FOR_QUEUE',
    { createdExperiment: createdExp }
  );
  const promotedCand = approvedWithPromotion.candidateScenarios.find((c) => c.id === candId);
  assert.ok(promotedCand);
  assert.equal(promotedCand.promotionStatus, 'QUEUED_FOR_EXPERIMENT');
  assert.equal(promotedCand.promotedExperimentId, 'exp-promoted-1');
});

if (!EXPECTED_MOCK_MODE) {
  test('apiClient handles 204, empty 200, FastAPI 422 array, malformed JSON, FormData, auth header, and abort', async () => {
    const originalFetch = globalThis.fetch;
    const capturedCalls: Array<{ url: string; method: string; headers: Headers; body: unknown }> = [];

    setAuthTokenProvider(() => 'jwt-test-token');

    try {
      // 1. 204 No Content
      globalThis.fetch = (async (input: RequestInfo | URL, init?: RequestInit) => {
        capturedCalls.push({
          url: String(input),
          method: init?.method ?? 'GET',
          headers: new Headers(init?.headers),
          body: init?.body,
        });
        return new Response(null, { status: 204 });
      }) as typeof fetch;

      const res204 = await apiClient.delete('/experiments/exp-1');
      assert.equal(res204, undefined);
      assert.equal(capturedCalls[0].headers.get('Authorization'), 'Bearer jwt-test-token');

      // 2. Empty 200 body
      globalThis.fetch = (async () => new Response('', { status: 200 })) as typeof fetch;
      const resEmpty200 = await apiClient.post('/experiments/exp-1/noop', { ok: true });
      assert.equal(resEmpty200, undefined);

      // 3. FastAPI 422 Pydantic validation detail array
      globalThis.fetch = (async () =>
        new Response(
          JSON.stringify({
            detail: [
              { loc: ['body', 'objective'], msg: 'String should have at least 10 characters' },
              { loc: ['body', 'targetRuns'], msg: 'Input should be greater than 0' },
            ],
          }),
          { status: 422, headers: { 'content-type': 'application/json' } }
        )) as typeof fetch;

      await assert.rejects(
        () => apiClient.post('/experiments', { title: 'x' }),
        (err: unknown) => {
          assert.ok(err instanceof ApiError);
          assert.equal(err.status, 422);
          assert.match(err.detail, /body\.objective: String should have at least 10 characters/);
          assert.match(err.detail, /body\.targetRuns: Input should be greater than 0/);
          return true;
        }
      );

      // 4. Malformed JSON on 200
      globalThis.fetch = (async () =>
        new Response('{invalid-json', {
          status: 200,
          headers: { 'content-type': 'application/json' },
        })) as typeof fetch;

      await assert.rejects(
        () => apiClient.get('/experiments'),
        (err: unknown) => {
          assert.ok(err instanceof ApiError);
          assert.equal(err.status, 200);
          assert.equal(err.detail, 'Server returned malformed JSON payload');
          return true;
        }
      );

      // 5. Plain text error response
      globalThis.fetch = (async () =>
        new Response('Upstream gateway timeout', {
          status: 504,
          headers: { 'content-type': 'text/plain' },
        })) as typeof fetch;

      await assert.rejects(
        () => apiClient.get('/runs'),
        (err: unknown) => {
          assert.ok(err instanceof ApiError);
          assert.equal(err.status, 504);
          assert.equal(err.detail, 'Upstream gateway timeout');
          return true;
        }
      );

      // 6. FormData does not force application/json
      let formHeaders: Headers | null = null;
      let formBody: unknown = null;
      globalThis.fetch = (async (_input: RequestInfo | URL, init?: RequestInit) => {
        formHeaders = new Headers(init?.headers);
        formBody = init?.body;
        return new Response(JSON.stringify({ uploaded: true }), {
          status: 200,
          headers: { 'content-type': 'application/json' },
        });
      }) as typeof fetch;

      const fd = new FormData();
      fd.append('file', 'hello');
      const uploadRes = await apiClient.post<{ uploaded: boolean }>('/artifacts', fd);
      assert.deepEqual(uploadRes, { uploaded: true });
      assert.ok(formBody instanceof FormData);
      assert.equal(formHeaders?.has('Content-Type'), false);

      // 7. Pre-aborted AbortSignal maps cleanly to ApiError(408)
      const ac = new AbortController();
      ac.abort();
      globalThis.fetch = (async (_input: RequestInfo | URL, init?: RequestInit) => {
        if (init?.signal?.aborted) {
          throw new DOMException('Aborted', 'AbortError');
        }
        return new Response('{}', { status: 200 });
      }) as typeof fetch;

      await assert.rejects(
        () => apiClient.get('/experiments', { signal: ac.signal }),
        (err: unknown) => {
          assert.ok(err instanceof ApiError);
          assert.equal(err.status, 408);
          return true;
        }
      );
    } finally {
      setAuthTokenProvider(null);
      globalThis.fetch = originalFetch;
    }
  });

  test('Live-mode services route POST/PUT/approve/404 and never swallow 500 errors into mock data', async () => {
    const originalFetch = globalThis.fetch;
    const calls: Array<{ url: string; method: string; body: string | undefined }> = [];

    try {
      const sampleExp = { ...INITIAL_EXPERIMENTS[0], id: 'exp-live-1', code: 'EXP-101', isPersisted: false };

      globalThis.fetch = (async (input: RequestInfo | URL, init?: RequestInit) => {
        const url = String(input);
        const method = init?.method ?? 'GET';
        calls.push({ url, method, body: typeof init?.body === 'string' ? init.body : undefined });

        if (url.endsWith('/red-team/exp-missing')) {
          return new Response(JSON.stringify({ detail: 'Red-team session not found' }), {
            status: 404,
            headers: { 'content-type': 'application/json' },
          });
        }
        if (url.endsWith('/red-team/exp-500')) {
          return new Response(JSON.stringify({ detail: 'Database error' }), {
            status: 500,
            headers: { 'content-type': 'application/json' },
          });
        }
        if (url.endsWith('/experiments') && method === 'POST') {
          return new Response(JSON.stringify({ ...sampleExp, id: 'server-exp-1', isPersisted: true }), {
            status: 201,
            headers: { 'content-type': 'application/json' },
          });
        }
        if (url.endsWith('/experiments/server-exp-1') && method === 'PUT') {
          return new Response(JSON.stringify({ ...sampleExp, id: 'server-exp-1', title: 'Updated', isPersisted: true }), {
            status: 200,
            headers: { 'content-type': 'application/json' },
          });
        }
        if (url.endsWith('/experiments/server-exp-1/approve') && method === 'POST') {
          return new Response(
            JSON.stringify({ ...sampleExp, id: 'server-exp-1', status: 'QUEUED', approvedBy: 'Maya Akl' }),
            { status: 200, headers: { 'content-type': 'application/json' } }
          );
        }
        if (url.endsWith('/assistant/draft') && method === 'POST') {
          return new Response(
            JSON.stringify({ id: 'msg-server-1', role: 'agent', timestamp: '10:15', content: 'Draft created.' }),
            { status: 200, headers: { 'content-type': 'application/json' } }
          );
        }
        if (url.includes('/red-team/sessions/') && url.includes('/candidates/') && method === 'PATCH') {
          return new Response(null, { status: 204 });
        }
        return new Response('[]', { status: 200, headers: { 'content-type': 'application/json' } });
      }) as typeof fetch;

      // Empty 404 on Red-Team returns null
      const missingRt = await workspaceService.getRedTeamSession('exp-missing');
      assert.equal(missingRt, null);

      // Real 500 on Red-Team throws ApiError instead of returning mock data
      await assert.rejects(
        () => workspaceService.getRedTeamSession('exp-500'),
        (err: unknown) => err instanceof ApiError && err.status === 500
      );

      // POST create vs PUT update vs POST approve
      const created = await experimentsService.create(sampleExp);
      assert.equal(created.id, 'server-exp-1');
      const updated = await experimentsService.update(created.id, { ...created, title: 'Updated' });
      assert.equal(updated.title, 'Updated');
      const approved = await experimentsService.approveAndQueue(created.id, updated);
      assert.equal(approved.status, 'QUEUED');

      // Assistant context forwarding
      const agentMsg = await assistantService.submitObjective('Test wet braking', {
        experimentId: 'server-exp-1',
        runId: 'run-42',
      });
      assert.equal(agentMsg.id, 'msg-server-1');
      const assistantCall = calls.find((c) => c.url.endsWith('/assistant/draft'));
      assert.ok(assistantCall?.body);
      assert.deepEqual(JSON.parse(assistantCall.body), {
        prompt: 'Test wet braking',
        experimentId: 'server-exp-1',
        runId: 'run-42',
      });

      // Candidate review returning 204 resolves cleanly without throwing
      const reviewRes = await workspaceService.reviewRedTeamCandidate(
        'rt-1',
        'cand-1',
        'APPROVED_FOR_QUEUE'
      );
      assert.equal(reviewRes, undefined);
    } finally {
      globalThis.fetch = originalFetch;
    }
  });
} else {
  test('Mock-mode services return coherent sample datasets locally without network calls', async () => {
    const exps = await experimentsService.list();
    const scens = await scenariosService.list();
    const runs = await simulationService.listRuns();
    const rt = await workspaceService.getRedTeamSession(exps[0].id);
    const agentReply = await assistantService.submitObjective('Probe low friction wet braking');

    assert.ok(exps.length > 0);
    assert.ok(scens.length > 0);
    assert.ok(runs.length > 0);
    assert.ok(rt);
    assert.ok(rt.boundaryPoints.length > 0);
    assert.equal(agentReply.role, 'agent');
    assert.ok(agentReply.proposedExperimentDraft);
  });
}
