import { test } from 'node:test';
import { strict as assert } from 'node:assert';
import * as app from './app.js';

const TEXT = 'Note: 🧾\r\nVendor: Example Goods\r\nInvoice No: INV-1\r\nDate: 2024-02-29\r\nSubtotal: $1,000.10\r\nTax: 0.20\r\nTotal: 1,000.30\r\n';
const state = (text = TEXT) => app.extract(text, 'synthetic.txt');

test('fixed schema, exact code-point source evidence and provenance', () => {
  const got = state();
  assert.deepEqual(Object.keys(got.fields), [...app.FIELDS]);
  assert.equal(got.fields.total.value, '1000.30');
  assert.deepEqual(app.validate(got), []);
  for (const field of Object.values(got.fields)) for (const e of field.evidence) {
    assert.equal(Array.from(TEXT).slice(e.start, e.end).join(''), e.snippet);
  }
  assert.equal(got.provenance.engine, 'deterministic-regex-v1-not-slm');
});
test('missing, invalid calendar and strict money', () => {
  assert.ok(app.validate(state('')).includes('missing:vendor'));
  for (const date of ['2023-02-29', '2024-04-31', '0000-01-01', '2024-2-01']) {
    assert.ok(app.validate(state(TEXT.replace('2024-02-29', date))).includes('invalid:invoice_date'));
  }
  for (const amount of ['1,00.30', '1e3', 'NaN', '-1.00', '1.001', '1.00 junk', '1000000000000.00']) {
    assert.ok(app.validate(state(TEXT.replace('1,000.30', amount))).includes('invalid:total'));
  }
});
test('conflicts, equal duplicates, blank lines and exact integer cents arithmetic', () => {
  assert.ok(app.validate(state(TEXT + 'Total: 2.00\n')).includes('conflict:total'));
  assert.deepEqual(app.validate(state(TEXT + 'Total: $1000.30\n')), []);
  assert.ok(app.validate(state(TEXT.replace('1,000.30', '1,000.31'))).includes('mismatch:total'));
  assert.ok(app.validate(state(TEXT.replace('Example Goods', ''))).includes('missing:vendor'));
});
test('immutable corrections retain original evidence with reasoned sequential audit', () => {
  const before = state(TEXT + 'Total: 2.00\n');
  const original = JSON.stringify(before);
  let after = app.correct(before, 'total', '1000.30', 'Compared with original invoice');
  assert.equal(JSON.stringify(before), original);
  assert.deepEqual(after.fields.total.evidence, before.fields.total.evidence);
  assert.equal(after.fields.total.original_value, '1000.30');
  assert.equal(after.audit[0].reason, 'Compared with original invoice');
  assert.ok(!app.validate(after).includes('conflict:total'));
  after = app.correct(after, 'vendor', 'Corrected name', 'Human review');
  assert.equal(after.fields.vendor.evidence[0].snippet, 'Example Goods');
  for (const [field, value, reason] of [['total', 'NaN', 'bad'], ['unknown', 'x', 'reason'], ['vendor', 'x', '  ']]) {
    assert.throws(() => app.correct(before, field, value, reason));
  }
});
test('missing field correction never fabricates evidence', () => {
  const got = app.correct(state(''), 'vendor', '=SUM(A1)', 'Provided by reviewer');
  assert.deepEqual(got.fields.vendor.evidence, []);
  assert.equal(got.fields.vendor.original_value, null);
});
test('JSON import replays audit and rejects malformed or inconsistent state', () => {
  const got = app.correct(state(), 'vendor', 'Reviewed', 'Checked');
  assert.deepEqual(app.importState(app.exportJson(got)), got);
  for (const path of ['value', 'snippet', 'audit', 'version']) {
    const bad = JSON.parse(JSON.stringify(got));
    if (path === 'value') bad.fields.total.value = '0.00';
    if (path === 'snippet') bad.fields.vendor.evidence[0].snippet = 'fake';
    if (path === 'audit') bad.audit[0].before = 'fake';
    if (path === 'version') bad.version = 99;
    assert.throws(() => app.importState(JSON.stringify(bad)));
  }
  for (const value of ['null', '{}', '[1]', '{', 'NaN']) assert.throws(() => app.importState(value));
});
test('complete JSON and quoted spreadsheet-safe CSV', () => {
  const got = app.correct(state(), 'vendor', '\t=HYPERLINK("bad")', 'CSV test');
  assert.ok(JSON.parse(app.exportJson(got)).source);
  assert.ok(JSON.parse(app.exportJson(got)).audit);
  assert.ok(app.exportCsv(got).includes('"\'=HYPERLINK(""bad"")"'));
  for (const value of ['=1', '+1', '-1', '@SUM(A1)', '\r=1']) {
    assert.ok(app.exportCsv(app.correct(state(), 'vendor', value, 'CSV test')).includes(`"'${value.trim()}"`));
  }
});
test('input limits', () => {
  assert.throws(() => state('x'.repeat(app.MAX_TEXT + 1)));
  assert.throws(() => app.extract(123 as unknown as string));
});
test('explicit save/resume/clear with unavailable, quota, missing and malformed errors', () => {
  const data = new Map<string, string>();
  const storage = {
    getItem: (key: string) => data.get(key) ?? null,
    setItem: (key: string, value: string) => { data.set(key, value); },
    removeItem: (key: string) => { data.delete(key); },
  };
  assert.equal(data.size, 0);
  assert.throws(() => app.resume(storage), /No saved/);
  app.save(storage, state());
  assert.deepEqual(app.resume(storage), state());
  app.clearSaved(storage);
  assert.equal(data.size, 0);
  storage.setItem(app.STORAGE_KEY, '{}');
  assert.throws(() => app.resume(storage), /Invalid/);
  const blocked = { ...storage, setItem: () => { throw new Error('QuotaExceededError'); } };
  assert.throws(() => app.save(blocked, state()), /save.*quota|quota.*save/i);
  assert.throws(() => app.resume({ ...storage, getItem: () => { throw new Error('blocked'); } }), /storage/i);
});

// Static UI contract complements core tests; not a claim of real-browser QA.
test('review page exposes labelled controls, safe rendering, explicit persistence and responsive layout', async () => {
  const { readFileSync } = await import('node:fs');
  const html = readFileSync('index.html', 'utf8');
  const main = readFileSync('src/main.ts', 'utf8');
  for (const id of ['text', 'text-file', 'state-file', 'extract', 'save', 'resume', 'clear-saved', 'reset', 'export-json', 'export-csv', 'fields', 'audit', 'errors', 'source']) {
    assert.ok(html.includes(`id="${id}"`), id);
  }
  assert.ok(html.includes('aria-live="polite"'));
  assert.ok(html.includes('@media'));
  assert.ok(!main.includes('innerHTML'));
  assert.ok(main.includes('textContent'));
  assert.ok(main.includes('correct('));
  assert.ok(main.includes('importState('));
});

test('shared synthetic evaluation checks fields and validation errors', async () => {
  const { readFileSync } = await import('node:fs');
  const cases = JSON.parse(readFileSync('../eval/cases.json', 'utf8'));
  assert.ok(cases.length >= 10);
  for (const c of cases) {
    const got = state(c.text);
    for (const [field, expected] of Object.entries(c.fields)) assert.equal(got.fields[field as app.Field].value, expected, c.id);
    assert.deepEqual(got.errors, c.errors, c.id);
  }
});

test('unicode separators, blank labels, maximum exact cents and repeated correction replay', () => {
  const text = TEXT.replace('Example Goods', 'Example\u2028Goods');
  const got = state(text);
  assert.equal(got.fields.vendor.value, 'Example\u2028Goods');
  for (const e of got.fields.vendor.evidence) assert.equal(Array.from(text).slice(e.start, e.end).join(''), e.snippet);
  assert.equal(state('Vendor:   \r\n').fields.vendor.value, null);
  const max = app.correct(state(), 'total', '999999999999.99', 'Limit check');
  assert.equal(max.fields.total.value, '999999999999.99');
  assert.deepEqual(app.importState(app.exportJson(app.correct(max, 'total', '1000.30', 'Second check'))).audit.length, 2);
});
test('file evidence retains raw CRLF, and development server is loopback-only with path allowlist', async () => {
  const { readFileSync } = await import('node:fs');
  const main = readFileSync('src/main.ts', 'utf8');
  const server = readFileSync('serve.mjs', 'utf8');
  assert.ok(main.includes('rawFileText'));
  assert.ok(server.includes('127.0.0.1'));
  assert.ok(server.includes('allowed'));
});

test('repeated Unicode evidence rejects oversized extraction before publishing state', () => {
  assert.throws(() => app.extract('Tax:😀\n'.repeat(33333)), /State too large/);
});
test('near-limit export reopens and oversized correction is atomic', () => {
  let low = 1, high = 33333;
  while (low + 1 < high) {
    const count = Math.floor((low + high) / 2);
    try { app.extract('Tax:😀\n'.repeat(count)); low = count; } catch { high = count; }
  }
  const got = app.extract('Tax:😀\n'.repeat(low));
  const raw = app.exportJson(got);
  assert.ok(raw.length <= app.MAX_STATE);
  assert.deepEqual(app.importState(raw), got);
  assert.throws(() => app.correct(got, 'vendor', 'Reviewed', '😀'.repeat(1000)), /State too large/);
  assert.equal(app.exportJson(got), raw);
  assert.throws(() => app.exportJson({ ...got, source: { ...got.source, text: '😀'.repeat(app.MAX_STATE) } }), /State too large/);
});
