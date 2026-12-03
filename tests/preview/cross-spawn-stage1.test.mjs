import assert from 'node:assert/strict';
import { existsSync, mkdtempSync, readFileSync, realpathSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join, resolve } from 'node:path';
import { createRequire } from 'node:module';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';

const root = resolve(dirname(fileURLToPath(import.meta.url)), '../..');
const graphs = [
  ['root', root],
  ['isolated EAS CLI', join(root, '.github', 'preview-eas-cli')],
];
const windowsAcceptance = process.env.CROSS_SPAWN_WINDOWS_ACCEPTANCE === '1';

if (windowsAcceptance) {
  assert.equal(process.platform, 'win32', 'Windows acceptance requires a real Windows runner');
}

function assertPatched(version) {
  const match = /^7\.(\d+)\.(\d+)$/.exec(version);
  assert.ok(match && Number(match[1]) >= 1, `cross-spawn ${version} is not patched 7.x`);
}

function installedSpawn(t, name, graph) {
  const expectedPath = join(graph, 'node_modules', 'cross-spawn', 'package.json');
  if (!existsSync(expectedPath)) {
    if (windowsAcceptance) assert.fail(`${name} cross-spawn was not installed`);
    t.skip(`${name} requires its own clean npm ci`);
    return null;
  }

  const graphRequire = createRequire(join(graph, 'package.json'));
  const actualPath = graphRequire.resolve('cross-spawn/package.json');
  assert.equal(realpathSync(actualPath), realpathSync(expectedPath),
    `${name} resolved cross-spawn outside its own dependency graph`);
  const lock = JSON.parse(readFileSync(join(graph, 'package-lock.json'), 'utf8'));
  const version = graphRequire('cross-spawn/package.json').version;
  assert.equal(version, lock.packages['node_modules/cross-spawn'].version, name);
  assertPatched(version);
  return graphRequire('cross-spawn');
}

for (const [name, graph] of graphs) {
  test(`${name} locks every cross-spawn copy to patched 7.x from npm`, () => {
    const lock = JSON.parse(readFileSync(join(graph, 'package-lock.json'), 'utf8'));
    const copies = Object.entries(lock.packages).filter(([path]) =>
      path === 'node_modules/cross-spawn' || path.endsWith('/node_modules/cross-spawn'));
    assert.ok(copies.length > 0, 'cross-spawn must be present in the graph');
    for (const [path, pkg] of copies) {
      assertPatched(pkg.version);
      assert.equal(pkg.resolved,
        `https://registry.npmjs.org/cross-spawn/-/cross-spawn-${pkg.version}.tgz`, path);
      assert.match(pkg.integrity, /^sha512-[A-Za-z0-9+/]+={0,2}$/, path);
    }
  });

  test(`${name} executes a benign command without a shell`, (t) => {
    const spawn = installedSpawn(t, name, graph);
    if (!spawn) return;
    const result = spawn.sync(process.execPath, ['-e', 'process.stdout.write("safe")'],
      { encoding: 'utf8', shell: false });
    assert.equal(result.status, 0, result.stderr || result.error?.message);
    assert.equal(result.stdout, 'safe');
  });

  test(`${name} Windows batch forwarding does not execute a crafted argument`, (t) => {
    if (process.platform !== 'win32') {
      t.skip('requires a real Windows cmd.exe runner');
      return;
    }
    const spawn = installedSpawn(t, name, graph);
    if (!spawn) return;
    const dir = mkdtempSync(join(tmpdir(), 'tio-cross-spawn-'));
    try {
      const batch = join(dir, 'safe.cmd');
      const marker = join(dir, 'injected.txt');
      writeFileSync(batch, '@echo off\r\necho %*\r\n');
      const normal = spawn.sync(batch, ['hello world'], { encoding: 'utf8', shell: false });
      assert.equal(normal.status, 0, normal.stderr || normal.error?.message);
      assert.match(normal.stdout, /hello world/);

      // A successful breakout would write only this harmless marker.
      const crafted = `\" & echo injected > \"${marker}\" & \"`;
      const attempt = spawn.sync(batch, [crafted], { encoding: 'utf8', shell: false });
      assert.equal(attempt.status, 0, attempt.stderr || attempt.error?.message);
      assert.equal(existsSync(marker), false, 'batch argument escaped into a command');
      assert.throws(() => spawn.sync(batch, ['line\nbreak'], { shell: false }), TypeError);
    } finally {
      rmSync(dir, { recursive: true, force: true });
    }
  });
}
