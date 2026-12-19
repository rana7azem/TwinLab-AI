import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { spawnSync } from 'node:child_process';
import { createRequire } from 'node:module';

const require = createRequire(import.meta.url);
const esbuild = require(require.resolve('esbuild', {
  paths: [path.resolve(process.cwd(), 'twinlab-frontend/node_modules'), process.cwd()],
}));

const testEntry = path.resolve(import.meta.dirname, 'integration-remediation.test.ts');
const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), 'twinlab-tests-'));

async function buildAndRun(mockMode) {
  const outFile = path.join(tmpDir, `suite.${mockMode ? 'mock' : 'live'}.mjs`);
  await esbuild.build({
    entryPoints: [testEntry],
    bundle: true,
    platform: 'node',
    format: 'esm',
    target: 'node22',
    outfile: outFile,
    external: ['node:*'],
    // The legacy workspace is deliberately pinned to demo data. Exercise its dormant
    // HTTP branches only in this isolated bundle, using the real client and mocked fetch.
    plugins: mockMode ? [] : [{
      name: 'legacy-http-test',
      setup(build) {
        const api = path.resolve(import.meta.dirname, '../src/services/api');
        build.onResolve({ filter: /\/api$/ }, ({ resolveDir, path: specifier }) => {
          if (path.resolve(resolveDir, specifier) === api)
            return { path: 'legacy-api', namespace: 'legacy-http-test' };
        });
        build.onLoad({ filter: /.*/, namespace: 'legacy-http-test' }, () => ({
          resolveDir: import.meta.dirname,
          contents: "export * from '../src/services/api.ts'; export const USE_MOCK_DATA = false;",
        }));
      },
    }],
    banner: {
      js: `globalThis.__EXPECTED_MOCK_MODE__ = ${JSON.stringify(mockMode)};`,
    },
    define: {
      'import.meta.env.VITE_API_BASE_URL': JSON.stringify('http://localhost:8000/api/v1'),
      'import.meta.env.VITE_USE_MOCK_DATA': JSON.stringify(mockMode ? 'true' : 'false'),
    },
  });

  console.log(`\n=== Running TwinLab Integration Remediation Suite (${mockMode ? 'MOCK MODE' : 'LIVE API MODE'}) ===`);
  const result = spawnSync(process.execPath, ['--test', outFile], {
    stdio: 'inherit',
  });
  if (result.status !== 0) {
    process.exitCode = result.status ?? 1;
  }
}

try {
  await buildAndRun(false);
  await buildAndRun(true);
} finally {
  fs.rmSync(tmpDir, { recursive: true, force: true });
}
