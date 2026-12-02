// Issue #69/#139: verify the patched matcher through Expo's actual entry point.
import assert from 'node:assert/strict';
import { existsSync, readFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import { dirname, join, resolve } from 'node:path';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '../..');
const readJson = (path) => JSON.parse(readFileSync(join(ROOT, path), 'utf8'));
const requireFromProject = createRequire(join(ROOT, 'package.json'));

// The Node runtime and CommonJS API remain compatible with fingerprint 0.22.0.
// Pin the reviewed major override and exercise its matching contract below.
const REVIEWED_FINGERPRINT_VERSION = '0.22.0';
const REVIEWED_MINIMATCH_VERSION = '11.0.10';

test('the installed Expo fingerprint default matcher does not opt into vulnerable globparts preprocessing', () => {
  const lock = readJson('package-lock.json');
  const lockedFingerprint = lock.packages['node_modules/@expo/fingerprint'];
  assert.equal(
    lockedFingerprint?.version,
    REVIEWED_FINGERPRINT_VERSION,
    'Unreviewed @expo/fingerprint change: re-evaluate GHSA-g3hv-75wg-m249 reachability',
  );

  const installed = requireFromProject('@expo/fingerprint/package.json');
  assert.equal(installed.version, lockedFingerprint.version, 'npm ci must install the locked fingerprint version');

  const requireFromFingerprintPath = createRequire(requireFromProject.resolve('@expo/fingerprint/package.json'));
  const matcherPath = requireFromFingerprintPath.resolve('minimatch/package.json');
  const lockedMinimatch = lock.packages[matcherPath.slice(ROOT.length + 1).replaceAll('\\', '/').replace(/\/package\.json$/, '')];
  assert.equal(
    lockedMinimatch?.version,
    REVIEWED_MINIMATCH_VERSION,
    'Unreviewed nested minimatch change: verify effective optimizationLevel default before accepting',
  );

  // Resolve the exact implementation used by fingerprint, not an unrelated
  // hoisted/root minimatch copy. Lockfile integrity is verified by npm ci.
  const requireFromFingerprint = createRequire(
    requireFromProject.resolve('@expo/fingerprint/package.json'),
  );
  const installedMinimatch = requireFromFingerprint('minimatch/package.json');
  assert.equal(
    installedMinimatch.version,
    lockedMinimatch.version,
    'Installed minimatch must match the reviewed nested lockfile version',
  );
  const { Minimatch } = requireFromFingerprint('minimatch');

  // Verify the actual installed module rather than only a GitHub upstream source snapshot.
  const { buildPathMatchObjects } = requireFromProject('@expo/fingerprint/build/utils/Path.js');
  assert.equal(typeof buildPathMatchObjects, 'function', 'Fingerprint matcher entry point changed: re-review advisory reachability');
  const matchers = buildPathMatchObjects(['**/*.tsx']);
  assert.equal(matchers.length, 1);
  const matcher = matchers[0];
  assert.ok(matcher instanceof Minimatch, 'Fingerprint selected an unreviewed minimatch implementation');
  assert.equal(matcher.options?.dot, true, 'Fingerprint matcher defaults changed');
  assert.equal(
    matcher.options?.optimizationLevel,
    undefined,
    'Fingerprint now supplies optimizationLevel explicitly: security re-review required',
  );
  // Keep default matching behavior while using the upstream vulnerability fixes.
  assert.equal(matcher.match('src/main.tsx'), true);
  assert.equal(matcher.match('.hidden/main.tsx'), true);
});

test('Expo fingerprint patched matcher preserves path selection and literal escaping', () => {
  const fromFingerprint = createRequire(requireFromProject.resolve('@expo/fingerprint/package.json'));
  const { buildPathMatchObjects } = requireFromProject('@expo/fingerprint/build/utils/Path.js');
  for (const [pattern, path, expected] of [
    ['**/*.{ts,tsx}', 'src/a.ts', true],
    ['**/*.{ts,tsx}', 'src/.hidden.tsx', true],
    ['**/*.{ts,tsx}', 'src/a.js', false],
    ['node_modules/**', 'node_modules/example/package.json', true],
    ['**/build/**', 'src/build/generated.js', true],
    ['**/*.json', 'src/data.json.bak', false],
  ]) {
    assert.equal(buildPathMatchObjects([pattern])[0].match(path), expected, `${pattern}: ${path}`);
  }
  const { escape, minimatch } = fromFingerprint('minimatch');
  for (const literal of ['file[1].json', 'a*b.ts', 'a?b.ts', '{one,two}.json']) {
    const pattern = escape(literal, { magicalBraces: true });
    assert.equal(minimatch(literal, pattern), true);
    assert.equal(minimatch('unrelated.json', pattern), false);
  }
});

test('custom fingerprint config changes require input-boundary review (presence alone is not unsafe)', () => {
  const app = readJson('app.json').expo;
  assert.deepEqual(app.runtimeVersion, { policy: 'fingerprint' });
  // Review sentinel, not a claim that a supported config file is exploitable:
  // the GHSA needs attacker-controlled glob AND effective optimizationLevel >= 2.
  for (const path of ['fingerprint.config.js', 'fingerprint.config.ts', '.fingerprintignore']) {
    assert.equal(existsSync(join(ROOT, path)), false, `${path} requires a fresh untrusted-glob input review`);
  }
});
