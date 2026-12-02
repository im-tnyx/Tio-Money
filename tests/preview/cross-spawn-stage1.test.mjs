import assert from 'node:assert/strict';
import { existsSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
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

for (const [name, graph] of graphs) {
  test(`${name} locks every cross-spawn copy to patched 7.x from npm`, () => {
    const lock = JSON.parse(readFileSync(join(graph, 'package-lock.json'), 'utf8'));
    const copies = Object.entries(lock.packages).filter(([path]) =>
      path === 'node_modules/cross-spawn' || path.endsWith('/node_modules/cross-spawn'));
    assert.ok(copies.length > 0, 'cross-spawn must be present in the graph');
    for (const [path, pkg] of copies) {
      assert.match(pkg.version, /^7\.(?:[1-9]|\d{2,})\.\d+$/, path);
      assert.equal(pkg.resolved,
        `https://registry.npmjs.org/cross-spawn/-/cross-spawn-${pkg.version}.tgz`, path);
      assert.match(pkg.integrity, /^sha512-[A-Za-z0-9+/]+={0,2}$/, path);
    }
  });
}

test('cross-spawn executes a benign command without a shell', () => {
  const require = createRequire(join(root, 'package.json'));
  assert.match(require('cross-spawn/package.json').version, /^7\.(?:[1-9]|\d{2,})\.\d+$/);
  const spawn = require('cross-spawn');
  const result = spawn.sync(process.execPath, ['-e', 'process.stdout.write("safe")'],
    { encoding: 'utf8', shell: false });
  assert.equal(result.status, 0, result.stderr || result.error?.message);
  assert.equal(result.stdout, 'safe');
});

test('Windows batch forwarding does not execute a crafted argument', (t) => {
  if (process.platform !== 'win32') {
    t.skip('requires a real Windows cmd.exe runner');
    return;
  }
  const require = createRequire(join(root, 'package.json'));
  assert.match(require('cross-spawn/package.json').version, /^7\.(?:[1-9]|\d{2,})\.\d+$/);
  const spawn = require('cross-spawn');
  const dir = mkdtempSync(join(tmpdir(), 'tio-cross-spawn-'));
  try {
    const batch = join(dir, 'safe.cmd');
    const marker = join(dir, 'injected.txt');
    writeFileSync(batch, '@echo off\r\necho %*\r\n');
    const normal = spawn.sync(batch, ['hello world'], { encoding: 'utf8', shell: false });
    assert.equal(normal.status, 0, normal.stderr || normal.error?.message);
    assert.match(normal.stdout, /hello world/);

    // If a forwarded argument breaks out on cmd.exe's second parse, it writes
    // a harmless marker. The marker must never be created.
    const crafted = `\" & echo injected > \"${marker}\" & \"`;
    const attempt = spawn.sync(batch, [crafted], { encoding: 'utf8', shell: false });
    assert.equal(attempt.status, 0, attempt.stderr || attempt.error?.message);
    assert.equal(existsSync(marker), false, 'batch argument escaped into a command');
    assert.throws(() => spawn.sync(batch, ['line\nbreak'], { shell: false }), TypeError);
  } finally {
    rmSync(dir, { recursive: true, force: true });
  }
});
