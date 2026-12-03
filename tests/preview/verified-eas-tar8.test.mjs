import assert from 'node:assert/strict';
import { Buffer } from 'node:buffer';
import { spawnSync } from 'node:child_process';
import { createServer } from 'node:http';
import { existsSync, mkdtempSync, mkdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { Readable } from 'node:stream';
import { pipeline } from 'node:stream/promises';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';

const adapter = fileURLToPath(new URL('../../.github/preview-eas-cli/verified-eas.cjs', import.meta.url));
const cliRoot = fileURLToPath(new URL('../../.github/preview-eas-cli/', import.meta.url));
const installed = existsSync(join(cliRoot, 'node_modules/eas-cli'));
const required = installed || process.env.EAS_TAR8_ACCEPTANCE === '1';
const load = createRequire(adapter);

function e2eModules() {
  // The local HTTP fixture is not an npm registry or trust verification.
  // EAS's fetch module reads this proxy variable at import time.
  const priorProxy = process.env.https_proxy;
  process.env.https_proxy = '';
  try {
    const versions = load(adapter);
    const tar = load('tar');
    const { downloadTemplateAsync } = load('./node_modules/eas-cli/build/commandUtils/new/commands.js');
    return { versions, tar, downloadTemplateAsync };
  } finally {
    if (priorProxy === undefined) delete process.env.https_proxy;
    else process.env.https_proxy = priorProxy;
  }
}

async function serve(body, callback) {
  const server = createServer((_request, response) => {
    response.setHeader('content-type', 'application/octet-stream');
    response.end(body);
  });
  await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve));
  try {
    await callback(`http://127.0.0.1:${server.address().port}/template.tgz`);
  } finally {
    await new Promise((resolve) => server.close(resolve));
  }
}

test('verified EAS launcher binds exact installed graph and loads CLI commands', { skip: !required }, () => {
  const { versions } = e2eModules();
  assert.deepEqual(versions, { easVersion: '27.4.1', tarVersion: '8.1.0' });
  for (const args of [['--version'], ['build', '--help'], ['update', '--help'], ['new', '--help']]) {
    const run = spawnSync(process.execPath, [adapter, ...args], {
      encoding: 'utf8', timeout: 30000, env: { ...process.env, EXPO_TOKEN: '', GITHUB_TOKEN: '' },
    });
    assert.equal(run.status, 0, `${args.join(' ')}: ${run.stderr}`);
    assert.match(run.stdout, /eas-cli|USAGE|Usage|build|update|new/i);
  }
});

test('verified EAS launcher extracts a benign streamed template', { skip: !required }, async () => {
  const { tar, downloadTemplateAsync } = e2eModules();
  const temp = mkdtempSync(join(tmpdir(), 'tio-eas-tar8-template-'));
  try {
    mkdirSync(join(temp, 'template'));
    writeFileSync(join(temp, 'template', 'app.json'), '{}');
    const archive = join(temp, 'template.tgz');
    await tar.create({ cwd: temp, file: archive, gzip: true, strict: true }, ['template']);
    await serve(readFileSync(archive), async (tarballUrl) => {
      const target = join(temp, 'out');
      await downloadTemplateAsync(target, { tarballUrl, version: 'fixture' });
      assert.equal(readFileSync(join(target, 'app.json'), 'utf8'), '{}');
    });
  } finally {
    rmSync(temp, { recursive: true, force: true });
  }
});

test('verified EAS launcher rejects malformed and escaping templates and removes partial output', { skip: !required }, async () => {
  const { tar, downloadTemplateAsync } = e2eModules();
  const temp = mkdtempSync(join(tmpdir(), 'tio-eas-tar8-reject-'));
  try {
    const header = Buffer.alloc(512);
    new tar.Header({ path: '../../escaped', size: 1, mode: 0o600, type: 'File' }).encode(header);
    const link = Buffer.alloc(512);
    new tar.Header({ path: 'template/link', type: 'SymbolicLink',
      linkpath: '../../outside', mode: 0o777 }).encode(link);
    const linkedFile = Buffer.alloc(512);
    new tar.Header({ path: 'template/link/escaped', size: 1,
      mode: 0o600, type: 'File' }).encode(linkedFile);
    const cases = [
      Buffer.from('not a tar archive'),
      Buffer.concat([header, Buffer.from('x'), Buffer.alloc(511 + 1024)]),
      Buffer.concat([link, linkedFile, Buffer.from('x'), Buffer.alloc(511 + 1024)]),
    ];
    for (const [index, bytes] of cases.entries()) {
      await serve(bytes, async (tarballUrl) => {
        const target = join(temp, `out-${index}`);
        await assert.rejects(downloadTemplateAsync(target, { tarballUrl, version: 'fixture' }),
          /TAR_BAD_ARCHIVE|TAR_ENTRY_ERROR|Unrecognized archive|path contains|linkpath escapes/);
        assert.equal(existsSync(target), false);
        assert.equal(existsSync(join(temp, 'escaped')), false);
        assert.equal(existsSync(join(temp, 'outside')), false);
      });
    }
    const disconnected = Readable.from((async function* () {
      yield Buffer.from('partial');
      throw new Error('source-disconnected');
    })());
    await assert.rejects(pipeline(disconnected, tar.extract({ cwd: temp, strip: 1 })),
      /source-disconnected/);
  } finally {
    rmSync(temp, { recursive: true, force: true });
  }
});
