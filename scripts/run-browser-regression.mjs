import process from 'node:process';
import { spawnSync } from 'node:child_process';
import { resolve } from 'node:path';
import { browserPlan } from './browser-regression-plan.mjs';
// Fresh API state per suite and viewport keeps real IP auth limits unchanged.
for (const { suite, project } of browserPlan(process.argv.slice(2))) {
  const report = process.env.PLAYWRIGHT_HTML_OUTPUT_DIR;
  const args = [
    'exec',
    'playwright',
    'test',
    '--config',
    `playwright.${suite}.config.ts`,
    '--project',
    project,
  ];
  if (process.env.PLAYWRIGHT_RESULTS_ROOT)
    args.push('--output', resolve(process.env.PLAYWRIGHT_RESULTS_ROOT, suite, project));
  const jsonRoot = process.env.PLAYWRIGHT_JSON_OUTPUT_DIR;
  if (jsonRoot) args.push('--reporter=list,html,json');
  const result = spawnSync('pnpm', args, {
    stdio: 'inherit',
    env: {
      ...process.env,
      ...(report ? { PLAYWRIGHT_HTML_OUTPUT_DIR: resolve(report, suite, project) } : {}),
      ...(jsonRoot
        ? { PLAYWRIGHT_JSON_OUTPUT_FILE: resolve(jsonRoot, suite, `${project}.json`) }
        : {}),
    },
  });
  if (result.error) throw result.error;
  if (result.status !== 0) process.exit(result.status ?? 1);
}
