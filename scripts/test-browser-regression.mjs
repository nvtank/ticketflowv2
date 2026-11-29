import assert from 'node:assert/strict';
import { existsSync } from 'node:fs';
import test from 'node:test';
import { URL } from 'node:url';
import { browserPlan, browserSuites } from './browser-regression-plan.mjs';

test('the three CI shards cover every suite and viewport exactly once', () => {
  const all = browserPlan([]);
  const shards = [1, 2, 3].flatMap((index) => browserPlan([`--shard=${index}/3`]));
  const names = (runs) => runs.map(({ suite, project }) => `${suite}/${project}`).sort();
  assert.deepEqual(names(shards), names(all));
  assert.equal(new Set(names(shards)).size, browserSuites.length * 2);
  for (const suite of browserSuites)
    assert.ok(existsSync(new URL(`../playwright.${suite}.config.ts`, import.meta.url)));
});

test('local suite selection preserves the existing desktop/mobile order', () => {
  assert.deepEqual(browserPlan(['payments']), [
    { suite: 'payments', project: 'desktop-chromium' },
    { suite: 'payments', project: 'mobile-chromium' },
  ]);
});

test('invalid or empty shard selections fail before starting any browser', () => {
  for (const shard of ['0/3', '4/3', '1/0', '1/12', '1', '1.5/3', '1/3/4', ''])
    assert.throws(() => browserPlan([`--shard=${shard}`]));
  assert.throws(() => browserPlan(['payments', '--shard=2/2']));
  assert.throws(() => browserPlan(['unknown']));
  assert.throws(() => browserPlan(['--unknown']));
});
