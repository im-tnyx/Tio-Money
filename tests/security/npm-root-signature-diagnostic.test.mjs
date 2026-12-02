import assert from 'node:assert/strict';
import { test } from 'node:test';
import { canonical, classify, instrument, observe, sanitize } from '../../scripts/security/npm-root-signature-diagnostic.mjs';

const key = 'SHA256:DhQ8wR5APBvFHLF/+Tc+AYvPOdTpcIDqOhxsBHRwC7U';
const url = 'https://registry.npmjs.org/-/npm/v1/keys';

test('only exact official public endpoint paths can enter the report', () => {
  assert.equal(classify(url), 'registry-keys');
  assert.equal(classify('https://registry.npmjs.org/-/npm/v1/attestations/napi-postinstall@0.3.8'), 'attestations');
  for (const rejected of [url + '?token=secret', 'https://evil.example/-/npm/v1/keys',
    'http://registry.npmjs.org/-/npm/v1/keys', 'https://registry.npmjs.org/other']) {
    assert.equal(classify(rejected), null);
  }
});

test('canonical parsed JSON digest is independent of property order', () => {
  assert.equal(canonical({ b: 2, a: { d: 4, c: 3 } }), canonical({ a: { c: 3, d: 4 }, b: 2 }));
  assert.match(observe('registry-keys', { keys: [{ keyid: key }] }).parsedJsonSha256, /^[0-9a-f]{64}$/);
});

test('instrumented reader returns the identical parsed object and response', async () => {
  const value = { keys: [{ keyid: key }] };
  const response = { status: 200, json: async () => value };
  const args = [url, { cache: 'default' }];
  let seenArgs;
  const records = [];
  const fetch = instrument(async (...received) => { seenArgs = received; return response; }, x => records.push(x));
  assert.equal(await fetch(...args), response);
  assert.deepEqual(seenArgs, args);
  assert.equal(await response.json(), value);
  assert.deepEqual(records[0].keyIds, [key]);
  assert.deepEqual(Object.keys(records[0]).sort(), ['kind', 'parsedJsonBytes', 'parsedJsonSha256', 'keyIds'].sort());
});

test('observer failure cannot change the value, original rejection or fetch rejection', async () => {
  const value = { keys: [{ keyid: key }] };
  const response = { status: 200, json: async () => value };
  const fetch = instrument(async () => response, () => { throw new Error('observer failure'); });
  await fetch(url);
  assert.equal(await response.json(), value);
  const originalError = new Error('original parser error');
  const parserResponse = { status: 200, json: async () => { throw originalError; } };
  await instrument(async () => parserResponse, () => {})(url);
  await assert.rejects(parserResponse.json(), error => error === originalError);
  const fetchError = new Error('original transport error');
  await assert.rejects(instrument(async () => { throw fetchError; }, () => {})(url), error => error === fetchError);
});

test('non-target and non-200 responses are not read or recorded', async () => {
  let reads = 0;
  const response = { status: 404, json: async () => { reads++; } };
  let records = 0;
  assert.equal(await instrument(async () => response, () => { records++; })(url), response);
  assert.equal(reads, 0);
  assert.equal(records, 0);
});

test('sanitizer rejects raw response and arbitrary fields', () => {
  const item = observe('registry-keys', { keys: [{ keyid: key }] });
  assert.deepEqual(sanitize([item]), [item]);
  assert.throws(() => sanitize([{ ...item, rawBody: 'secret' }]), /REPORT_EXTRA_FIELD/);
  assert.throws(() => sanitize([{ ...item, keyIds: ['attacker-controlled'] }]), /REPORT_KEY_IDS/);
  assert.throws(() => observe('attestations', { attestations: new Array(9).fill({}) }), /OBSERVATION_SHAPE/);
});
