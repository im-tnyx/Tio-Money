// Called only after the official verifier succeeds. Require positive evidence
// from its report for the packages covered by the root provenance decision.
const assert = require('node:assert/strict');
const { Buffer } = require('node:buffer');
module.exports = function checkRootProvenance(report) {
  assert.deepEqual(report.invalid, []);
  assert.deepEqual(report.missing, []);
  const required = new Set(['napi-postinstall@0.3.8', 'expo@58.1.1', 'expo-router@58.0.34']);
  for (const entry of report.verified) {
    assert.ok(entry.attestationBundles?.length, 'Empty attestation bundle set');
    const id = entry.name + '@' + entry.version;
    if (!required.has(id)) continue;
    const proven = entry.attestationBundles.some(({ bundle }) => {
      const statement = JSON.parse(Buffer.from(bundle.dsseEnvelope.payload, 'base64'));
      return statement.predicateType === 'https://slsa.dev/provenance/v1' &&
        statement.subject.some(s => s.name === 'pkg:npm/' + id);
    });
    assert.ok(proven, 'Missing verified SLSA provenance for ' + id);
    required.delete(id);
  }
  assert.equal(required.size, 0, 'Missing verified provenance: ' + [...required].join(', '));
};
