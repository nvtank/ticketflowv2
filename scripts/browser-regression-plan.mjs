import { parseArgs } from 'node:util';

export const browserSuites = [
  'waiting',
  'auth',
  'events',
  'booking',
  'payments',
  'checkin',
  'google',
  'experience',
  'contact',
  'a11y',
  'favorites',
];

export function browserPlan(args) {
  const { values, positionals } = parseArgs({
    args,
    allowPositionals: true,
    options: { shard: { type: 'string' } },
  });
  if (positionals.some((suite) => !browserSuites.includes(suite)))
    throw new Error('Unknown browser suite');
  let suites = positionals.length ? positionals : browserSuites;
  if (values.shard !== undefined) {
    const match = /^([1-9]\d*)\/([1-9]\d*)$/.exec(values.shard);
    const index = Number(match?.[1]);
    const total = Number(match?.[2]);
    if (
      !Number.isSafeInteger(index) ||
      !Number.isSafeInteger(total) ||
      index > total ||
      total > suites.length
    )
      throw new Error('Shard must be INDEX/TOTAL with 1 <= INDEX <= TOTAL <= suite count');
    suites = suites.filter((_, offset) => offset % total === index - 1);
  }
  return suites.flatMap((suite) =>
    ['desktop-chromium', 'mobile-chromium'].map((project) => ({ suite, project })),
  );
}
