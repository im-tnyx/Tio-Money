#!/usr/bin/env node
'use strict';

// This launcher runs only from the isolated, locked EAS CLI directory.
// EAS CLI 27.4.1 expects tar.extract(options) to be a writable stream in
// `eas new`; patched tar 8 instead accepts an input stream and returns a
// promise. Adapt only that exact call shape, without changing tar's file APIs.
const { createRequire } = require('node:module');
const { realpathSync } = require('node:fs');
const { dirname, join } = require('node:path');
const { PassThrough, Writable } = require('node:stream');
const cliRoot = dirname(require.resolve('./verified-eas.cjs'));

// This Windows runtime has matching path and handle file identity semantics.
if (process.platform === 'win32' && process.versions.node !== '22.23.5') {
  throw new Error('Verified EAS on Windows requires Node 22.23.5');
}

function requireInstalled(name) {
  const expected = realpathSync(join(cliRoot, 'node_modules', name));
  const manifest = require.resolve(`${name}/package.json`);
  if (realpathSync(dirname(manifest)) !== expected) {
    throw new Error(`Unexpected ${name} resolution`);
  }
  return require(manifest);
}

const eas = requireInstalled('eas-cli');
const tarPackage = requireInstalled('tar');
if (eas.version !== '27.4.1' || tarPackage.version !== '8.1.0') {
  throw new Error('Unreviewed EAS CLI or tar version');
}

const easRequire = createRequire(require.resolve('eas-cli/package.json'));
const tarModule = require.resolve('tar');
if (easRequire.resolve('tar') !== tarModule) {
  throw new Error('EAS CLI resolved an unexpected tar graph');
}
const tar = require('tar');
const originalExtract = tar.extract;

function extract(options, files) {
  if (options?.input || options?.file) return originalExtract(options, files);
  if (!options || typeof options !== 'object' || options.strip !== 1 ||
      typeof options.cwd !== 'string' || files !== undefined ||
      Object.keys(options).sort().join(',') !== 'cwd,strip') {
    throw new Error('Unsupported EAS tar stream extraction');
  }

  const input = new PassThrough();
  // A template warning must not silently publish a partial or escaping tree.
  const extraction = originalExtract({ ...options, input, strict: true });
  const writable = new Writable({
    write(chunk, _encoding, callback) {
      try {
        if (input.write(chunk)) callback();
        else input.once('drain', callback);
      } catch (error) { callback(error); }
    },
    final(callback) {
      input.end();
      extraction.then(() => callback(), callback);
    },
    destroy(error, callback) {
      input.destroy(error);
      callback(error);
    },
  });
  extraction.catch((error) => writable.destroy(error));
  return writable;
}

require.cache[tarModule].exports = { ...tar, extract };

if (require.main === module) {
  require('./node_modules/eas-cli/bin/run');
} else {
  module.exports = { easVersion: eas.version, tarVersion: tarPackage.version };
}
