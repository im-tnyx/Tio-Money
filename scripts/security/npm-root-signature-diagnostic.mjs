// A first-attempt, unprivileged diagnostic. No verifier, trust or registry configuration is changed.
import assert from 'node:assert/strict';
import { Buffer } from 'node:buffer';
import { spawnSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { copyFileSync, existsSync, mkdtempSync, mkdirSync, readFileSync, readdirSync, realpathSync, rmSync, statSync, writeFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import { tmpdir } from 'node:os';
import { dirname, isAbsolute, join, resolve } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '../..');
const LOCK_SHA256 = 'aa192b52eb2acc254d3844591835f27c34bdf4672f8b792a5512d8da10545604';
const MANIFEST_SHA256 = 'dbc531babfd1c8af2383d26033ce288b356e38d42c55a8f453055eb5632ce745';
const KEY_ID = /^SHA256:[A-Za-z0-9+/]{43}=?$/;
const HEX = /^[0-9a-f]{64}$/;
const MAX_JSON_BYTES = 2 * 1024 * 1024;

const sha = bytes => createHash('sha256').update(bytes).digest('hex');
export function canonical(value) {
  if (Array.isArray(value)) return `[${value.map(canonical).join(',')}]`;
  if (value && typeof value === 'object') return `{${Object.keys(value).sort().map(k => `${JSON.stringify(k)}:${canonical(value[k])}`).join(',')}}`;
  return JSON.stringify(value);
}
export function classify(url) {
  try {
    const u = new URL(typeof url === 'string' ? url : url?.url);
    if (u.origin !== 'https://registry.npmjs.org' || u.search || u.hash || u.username || u.password) return null;
    if (u.pathname === '/-/npm/v1/keys') return 'registry-keys';
    if (u.pathname === '/napi-postinstall' || u.pathname === '/napi-postinstall/0.3.8') return 'package-metadata';
    if (u.pathname === '/-/npm/v1/attestations/napi-postinstall@0.3.8') return 'attestations';
  } catch { /* Unreviewed URL: no observation. */ }
  return null;
}
const safeIds = ids => [...new Set(ids.filter(x => typeof x === 'string' && KEY_ID.test(x)))].sort().slice(0, 8);
export function observe(kind, value) {
  const normalized = canonical(value);
  const bytes = Buffer.byteLength(normalized);
  assert.ok(bytes > 0 && bytes <= MAX_JSON_BYTES, 'OBSERVATION_SIZE');
  const base = { kind, parsedJsonSha256: sha(normalized), parsedJsonBytes: bytes };
  if (kind === 'registry-keys') {
    assert.ok(Array.isArray(value?.keys), 'OBSERVATION_SHAPE');
    return { ...base, keyIds: safeIds(value.keys.map(k => k?.keyid)) };
  }
  if (kind === 'package-metadata') {
    const version = value?.versions?.['0.3.8'] ?? value;
    assert.equal(version?.version, '0.3.8', 'OBSERVATION_VERSION');
    return { ...base, packageId: 'napi-postinstall@0.3.8',
      signatureKeyIds: safeIds((version.dist?.signatures ?? []).map(s => s?.keyid)),
      hasAttestations: Boolean(version.dist?.attestations) };
  }
  if (kind === 'attestations') {
    assert.ok(Array.isArray(value?.attestations) && value.attestations.length <= 8, 'OBSERVATION_SHAPE');
    const predicateTypes = value.attestations.map(a => a?.predicateType).filter(x =>
      x === 'https://slsa.dev/provenance/v1' ||
      x === 'https://github.com/npm/attestation/tree/main/specs/publish/v0.1');
    return { ...base, packageId: 'napi-postinstall@0.3.8', count: value.attestations.length,
      predicateTypes: [...new Set(predicateTypes)].sort(),
      keyIds: safeIds(value.attestations.flatMap(a =>
        (a?.bundle?.dsseEnvelope?.signatures ?? []).map(s => s?.keyid))) };
  }
  throw new Error('OBSERVATION_KIND');
}

// Called only by NODE_OPTIONS=--import. Observe the original JSON reader's *returned object*;
// preserve that exact object and its errors. Hashes are of canonical parsed JSON, not wire bytes.
export function instrument(fetch, record) {
  const wrapped = (...args) => Promise.resolve().then(() => fetch(...args)).then(response => {
    const kind = classify(args[0]);
    if (!kind || response?.status !== 200 || typeof response.json !== 'function') return response;
    const originalJson = response.json;
    try {
      response.json = function (...readerArgs) {
        return Promise.resolve().then(() => originalJson.apply(this, readerArgs)).then(value => {
          try { record(observe(kind, value)); } catch { /* Observation cannot change verification. */ }
          return value;
        });
      };
    } catch { /* Return the original response even when it cannot be observed. */ }
    return response;
  });
  Object.assign(wrapped, fetch);
  return wrapped;
}
function preload() {
  const reportPath = process.env.TM_ROOT_DIAG_REPORT;
  if (!reportPath || !isAbsolute(reportPath)) return;
  const observations = [];
  let stage = 'PRELOAD_STARTED';
  process.on('exit', () => {
    try { writeFileSync(reportPath, JSON.stringify({ stage, observations }), { mode: 0o600 }); }
    catch { /* Missing report is a diagnostic failure, never a verifier override. */ }
  });
  try {
    const npmRequire = createRequire(realpathSync(process.argv[1]));
    const path = npmRequire.resolve('make-fetch-happen');
    const original = npmRequire(path);
    assert.equal(typeof original, 'function');
    npmRequire.cache[path].exports = instrument(original, item => {
      if (observations.length < 12) observations.push(item);
    });
    stage = 'OBSERVING_PARSED_JSON';
  } catch { stage = 'PRELOAD_UNAVAILABLE'; }
}
if (process.env.TM_ROOT_DIAG_REPORT) preload();

export function tufEvidence(home) {
  const result = [];
  // npm's flatOptions.tufCache is derived from its isolated npm cache.
  const base = join(home, 'cache', '_tuf');
  if (!existsSync(base)) return { state: 'UNAVAILABLE', files: [] };
  const walk = (dir, depth = 0) => {
    if (depth > 5 || result.length >= 30) return;
    for (const entry of readdirSync(dir, { withFileTypes: true })) {
      if (entry.isSymbolicLink()) continue;
      const path = join(dir, entry.name);
      if (entry.isDirectory()) { walk(path, depth + 1); continue; }
      const registryKeys = entry.name === 'registry.npmjs.org%2Fkeys.json' &&
        dirname(path).endsWith('/targets');
      if (!entry.isFile() || (!registryKeys && !/^(root|timestamp|snapshot|targets)\.json$/.test(entry.name))) continue;
      if (statSync(path).size > MAX_JSON_BYTES) continue;
      try {
        const bytes = readFileSync(path);
        const data = JSON.parse(bytes.toString('utf8'));
        const item = { name: registryKeys ? 'registry-keys.json' : entry.name, sha256: sha(bytes) };
        if (Number.isSafeInteger(data.signed?.version)) item.version = data.signed.version;
        if (typeof data.signed?.expires === 'string' &&
          /^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d+)?Z$/.test(data.signed.expires)) item.expires = data.signed.expires;
        if (registryKeys && Array.isArray(data.keys)) item.keyIds = safeIds(data.keys.map(k => k?.keyId));
        result.push(item);
      } catch { /* Report metadata only when well formed. */ }
    }
  };
  walk(base);
  return { state: result.length ? 'CACHE_FILES_OBSERVED_NOT_INDEPENDENTLY_AUTHENTICATED' : 'UNAVAILABLE', files: result };
}
function command(args, cwd, env, timeout = 300000) {
  return spawnSync('npm', args, { cwd, env, encoding: 'utf8', timeout, maxBuffer: 6 * 1024 * 1024 });
}
export function main() {
  const temp = mkdtempSync(join(tmpdir(), 'tm-root-sig-'));
  const report = { gate: 'TM-SEC-NPM-ROOT-SIGNATURE-FIRST-ATTEMPT', result: 'FAIL_CLOSED',
    exactHistoricalResponse: false, parsedJsonHashIsNotWireHash: true,
    instrumentationMayChangeTiming: true, rawResponsesPersisted: false };
  try {
    const manifest = readFileSync(join(ROOT, 'package.json'));
    const lock = readFileSync(join(ROOT, 'package-lock.json'));
    assert.equal(sha(manifest), MANIFEST_SHA256, 'MANIFEST_CHANGED');
    assert.equal(sha(lock), LOCK_SHA256, 'LOCK_CHANGED');
    report.manifestSha256 = sha(manifest);
    report.lockSha256 = sha(lock);
    copyFileSync(join(ROOT, 'package.json'), join(temp, 'package.json'));
    copyFileSync(join(ROOT, 'package-lock.json'), join(temp, 'package-lock.json'));
    mkdirSync(join(temp, 'cache'));
    mkdirSync(join(temp, 'data'));
    writeFileSync(join(temp, 'user.npmrc'), '', { mode: 0o600 });
    writeFileSync(join(temp, 'global.npmrc'), '', { mode: 0o600 });
    const env = { PATH: process.env.PATH, HOME: temp, XDG_DATA_HOME: join(temp, 'data'),
      CI: 'true', LANG: 'C.UTF-8', npm_config_registry: 'https://registry.npmjs.org/',
      npm_config_userconfig: join(temp, 'user.npmrc'),
      npm_config_globalconfig: join(temp, 'global.npmrc'),
      npm_config_cache: join(temp, 'cache'), npm_config_ignore_scripts: 'true',
      npm_config_update_notifier: 'false', npm_config_progress: 'false' };
    const version = command(['--version'], temp, env, 15000);
    assert.equal(version.status, 0, 'NPM_VERSION_UNAVAILABLE');
    report.npmVersion = version.stdout.trim();
    assert.equal(report.npmVersion, process.env.EXPECTED_NPM, 'UNREVIEWED_NPM_VERSION');
    assert.equal(process.version, 'v22.16.0', 'UNREVIEWED_NODE_VERSION');
    const install = command(['ci', '--ignore-scripts', '--no-audit', '--no-fund',
      '--registry=https://registry.npmjs.org/'], temp, env);
    assert.equal(install.status, 0, 'CLEAN_INSTALL_FAILED');
    report.cleanInstall = 'PASS';
    const capture = join(temp, 'capture.json');
    report.firstAttemptStartedUtc = new Date().toISOString();
    const audit = command(['audit', 'signatures', '--registry=https://registry.npmjs.org/'],
      temp, { ...env, NODE_OPTIONS: `--import=${pathToFileURL(fileURLToPath(import.meta.url)).href}`,
        TM_ROOT_DIAG_REPORT: capture }, 240000);
    report.auditExit = Number.isInteger(audit.status) ? audit.status : 'UNAVAILABLE';
    report.auditSignal = audit.signal ? 'SIGNALLED' : 'NONE';
    report.auditCategory = /EMISSINGSIGNATUREKEY/.test(audit.stderr ?? '') ? 'EMISSINGSIGNATUREKEY' :
      /TUF_/.test(audit.stderr ?? '') ? 'TUF_ERROR' : audit.status === 0 ? 'PASS' : 'OTHER_FAILURE';
    report.firstAttemptEndedUtc = new Date().toISOString();
    try {
      const snapshot = JSON.parse(readFileSync(capture, 'utf8'));
      report.observerStage = snapshot.stage === 'OBSERVING_PARSED_JSON' ? snapshot.stage : 'UNAVAILABLE';
      report.observations = sanitize(snapshot.observations);
    } catch { report.observerStage = 'UNAVAILABLE'; report.observations = []; }
    report.tuf = tufEvidence(temp);
    const observedKinds = new Set(report.observations.map(item => item.kind));
    const hasKeyEvidence = observedKinds.has('registry-keys') ||
      report.tuf.files.some(file => file.name === 'registry-keys.json' && file.keyIds?.length);
    const evidenceComplete = observedKinds.has('package-metadata') &&
      observedKinds.has('attestations') && hasKeyEvidence;
    report.result = audit.status === 0 && report.observerStage === 'OBSERVING_PARSED_JSON' &&
      evidenceComplete ? 'FIRST_ATTEMPT_PASS_WITH_BOUNDED_EVIDENCE' :
      audit.status === 0 ? 'FIRST_ATTEMPT_PASS_EVIDENCE_INCOMPLETE' : 'FIRST_ATTEMPT_FAIL';
    if (report.result !== 'FIRST_ATTEMPT_PASS_WITH_BOUNDED_EVIDENCE') process.exitCode = 1;
  } catch (error) {
    report.failureCategory = ['MANIFEST_CHANGED', 'LOCK_CHANGED', 'NPM_VERSION_UNAVAILABLE',
      'UNREVIEWED_NPM_VERSION', 'UNREVIEWED_NODE_VERSION', 'CLEAN_INSTALL_FAILED'].includes(error?.message) ?
      error.message : 'OTHER_SETUP_FAILURE';
    process.exitCode = 1;
  } finally {
    rmSync(temp, { recursive: true, force: true });
    console.log(JSON.stringify(report, null, 2));
  }
}
export function sanitize(items) {
  assert.ok(Array.isArray(items) && items.length <= 12, 'REPORT_SHAPE');
  return items.map(item => {
    assert.ok(['registry-keys', 'package-metadata', 'attestations'].includes(item?.kind) &&
      HEX.test(item.parsedJsonSha256) && Number.isSafeInteger(item.parsedJsonBytes) &&
      item.parsedJsonBytes > 0 && item.parsedJsonBytes <= MAX_JSON_BYTES, 'REPORT_FIELD');
    const expected = item.kind === 'registry-keys' ? ['keyIds'] : item.kind === 'attestations' ?
      ['packageId', 'count', 'predicateTypes', 'keyIds'] : ['packageId', 'signatureKeyIds', 'hasAttestations'];
    assert.deepEqual(Object.keys(item).sort(), ['kind', 'parsedJsonSha256', 'parsedJsonBytes', ...expected].sort(), 'REPORT_EXTRA_FIELD');
    for (const list of [item.keyIds, item.signatureKeyIds]) if (list) assert.deepEqual(list, safeIds(list), 'REPORT_KEY_IDS');
    if (item.packageId) assert.equal(item.packageId, 'napi-postinstall@0.3.8');
    if (item.count !== undefined) assert.ok(Number.isSafeInteger(item.count) && item.count <= 8);
    if (item.hasAttestations !== undefined) assert.equal(typeof item.hasAttestations, 'boolean');
    if (item.predicateTypes !== undefined) assert.ok(Array.isArray(item.predicateTypes) &&
      item.predicateTypes.length <= 2 && item.predicateTypes.every(x =>
        x === 'https://slsa.dev/provenance/v1' || x === 'https://github.com/npm/attestation/tree/main/specs/publish/v0.1'),
    'REPORT_PREDICATE_TYPES');
    return item;
  });
}
if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) main();
