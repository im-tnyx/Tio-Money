// Read the verifier's existing cache after failure. Offline and bounded to
// public registry objects. A cache observation alone does not authenticate TUF.
import { createHash } from 'node:crypto';
import { readFile, realpath } from 'node:fs/promises';
import { createRequire } from 'node:module';
import { join } from 'node:path';

const cache = process.env.NPM_CONFIG_CACHE;
const npmRequire = createRequire(await realpath(process.argv[2]));
const cacache = npmRequire('cacache');
const origin = 'https://registry.npmjs.org';
const keyIds = (ids) => [...new Set(ids.filter(id =>
  typeof id === 'string' && /^SHA256:[A-Za-z0-9+/]{43}=?$/.test(id)))].slice(0, 8);
const tuf = join(cache, '_tuf', 'tuf-repo-cdn.sigstore.dev');

async function summarize(name, getBytes, extract) {
  try {
    const bytes = await getBytes();
    if (bytes.length > 2 * 1024 * 1024) throw new Error();
    const value = JSON.parse(bytes.toString('utf8'));
    console.log(JSON.stringify({name, sha256: createHash('sha256').update(bytes).digest('hex'), ...extract(value)}));
  } catch {
    console.log(JSON.stringify({ name, state: 'UNAVAILABLE' }));
  }
}

for (const kind of ['timestamp', 'snapshot', 'targets']) {
  await summarize(kind, () => readFile(join(tuf, kind + '.json')),
    data => ({ version: Number(data.signed.version) }));
}
await summarize('TUF registry keys', () => readFile(join(tuf, 'targets', 'registry.npmjs.org%2Fkeys.json')),
  data => ({ ids: keyIds(data.keys.map(key => key.keyId)) }));
for (const [name, path, extract] of [
  ['registry keys', '/-/npm/v1/keys', data => data.keys.map(key => key.keyid)],
  ['napi-postinstall@0.3.8 attestation signer', '/-/npm/v1/attestations/napi-postinstall@0.3.8',
    data => data.attestations.flatMap(a => a.bundle.dsseEnvelope.signatures.map(s => s.keyid))],
]) {
  await summarize(name, async () => (await cacache.get(join(cache, '_cacache'),
    'make-fetch-happen:request-cache:' + origin + path)).data, data => ({ ids: keyIds(extract(data)) }));
}
