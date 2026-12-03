import assert from 'node:assert/strict';
import { Buffer } from 'node:buffer';
import { once } from 'node:events';
import { existsSync, mkdtempSync, mkdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { lstat, open } from 'node:fs/promises';
import { createRequire } from 'node:module';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';

const root = fileURLToPath(new URL('../..', import.meta.url));
const easPath = join(root, '.github/preview-eas-cli/package.json');
const eas = createRequire(easPath);
const installed = existsSync(join(dirname(easPath), 'node_modules/eas-cli'));

test('patched EAS archive APIs roundtrip and reject parent traversal', { skip: !installed }, async () => {
  const tar = createRequire(eas.resolve('eas-cli/package.json'))('tar');
  const temp = mkdtempSync(join(tmpdir(), 'tio-tar-compat-'));
  try {
    const source = join(temp, 'source');
    const target = join(temp, 'target');
    mkdirSync(source); mkdirSync(target);
    writeFileSync(join(source, 'file.txt'), 'archive roundtrip');
    const sample = join(source, 'file.txt');
    const other = join(temp, 'other.txt');
    writeFileSync(other, 'archive roundtrip');
    const pathStat = await lstat(sample, { bigint: true });
    const handle = await open(sample, 'r');
    try {
      const handleStat = await handle.stat({ bigint: true });
      const otherStat = await lstat(other, { bigint: true });
      assert.deepEqual([pathStat.dev, pathStat.ino], [handleStat.dev, handleStat.ino]);
      assert.notDeepEqual([otherStat.dev, otherStat.ino], [handleStat.dev, handleStat.ino]);
    } finally {
      await handle.close();
    }
    const archive = join(temp, 'roundtrip.tar.gz');
    await tar.c({ cwd: source, file: archive, gzip: true, strict: true }, ['file.txt']);
    const listed = [];
    await tar.list({ file: archive, strict: true, onEntry: (entry) => listed.push([entry.type, entry.path]) });
    assert.deepEqual(listed, [['File', 'file.txt']]);
    await tar.x({ cwd: target, file: archive });
    assert.equal(readFileSync(join(target, 'file.txt'), 'utf8'), 'archive roundtrip');
    const header = Buffer.alloc(512);
    new tar.Header({ path: '../escaped', size: 1, mode: 0o600, type: 'File' }).encode(header);
    const warnings = [];
    await tar.x({
      cwd: target,
      input: Buffer.concat([header, Buffer.from('x'), Buffer.alloc(511 + 1024)]),
      onwarn: (code) => warnings.push(code),
    });
    assert.equal(existsSync(join(temp, 'escaped')), false);
    assert.ok(warnings.includes('TAR_ENTRY_ERROR'));
  } finally { rmSync(temp, { recursive: true, force: true }); }
});

test('patched EAS glob handles dotfiles, ignores and brace patterns', { skip: !installed }, () => {
  const temp = mkdtempSync(join(tmpdir(), 'tio-glob-compat-'));
  try {
    mkdirSync(join(temp, 'src'));
    for (const name of ['a.ts', 'b.tsx', '.hidden.ts', 'ignore.ts']) writeFileSync(join(temp, 'src', name), '');
    const found = eas('glob').globSync('src/*.{ts,tsx}', {
      cwd: temp, dot: true, ignore: ['**/ignore.ts'],
    }).map((path) => path.replaceAll('\\', '/')).sort();
    assert.deepEqual(found, ['src/.hidden.ts', 'src/a.ts', 'src/b.tsx']);
    const oclif = createRequire(eas.resolve('@oclif/core/package.json'));
    const { minimatch } = oclif('minimatch');
    assert.equal(minimatch('src/a.ts', 'src/*.{ts,tsx}'), true);
    assert.equal(minimatch('src/a.js', 'src/*.{ts,tsx}'), false);
  } finally { rmSync(temp, { recursive: true, force: true }); }
});

test('patched EAS WebSocket supports loopback message and clean close', { skip: !installed, timeout: 10000 }, async () => {
  const { WebSocket, WebSocketServer } = eas('ws');
  const server = new WebSocketServer({ host: '127.0.0.1', port: 0 });
  await once(server, 'listening');
  server.on('connection', (peer) => peer.on('message', (data) => peer.send(data)));
  const client = new WebSocket(`ws://127.0.0.1:${server.address().port}`);
  try {
    await once(client, 'open');
    const reply = once(client, 'message');
    client.send('compatibility');
    assert.equal((await reply)[0].toString(), 'compatibility');
    const closed = once(client, 'close');
    client.close(1000);
    assert.equal((await closed)[0], 1000);
  } finally {
    client.terminate();
    for (const peer of server.clients) peer.terminate();
    await new Promise((resolve) => server.close(resolve));
  }
});

test('patched EAS diff preserves patch generation and application', { skip: !installed }, () => {
  const diff = eas('diff');
  const before = 'one\ntwo\n';
  const after = 'one\nthree\n';
  const patch = diff.createPatch('example.txt', before, after);
  assert.equal(diff.applyPatch(before, patch), after);
  assert.equal(diff.parsePatch(patch).length, 1);
});
