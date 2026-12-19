// SPDX-FileCopyrightText: 2026 Dermot O'Brien
// SPDX-License-Identifier: Apache-2.0
'use strict';

/**
 * Docusaurus plugin: rebuild pages whose links depend on the registers when the registers change.
 *
 * Docusaurus keeps compiled pages in a persistent build cache keyed on its own version, its
 * theme and the site config. remark-xref writes links into a page while compiling it, so a
 * page whose own text has not changed keeps the links it was first compiled with after a
 * register changes: a namespace gains a base_url, an external identifier moves, a proxy is
 * set to redirect, or a page moves and the local map with it. This plugin folds a digest of
 * the registers, and of the local map if given, into the cache version, so any such change
 * starts a fresh cache and every link is resolved again.
 *
 * Options, in docusaurus.config.js, the same paths remark-xref is given:
 *
 *   plugins: [[require.resolve('<skills>/cross-reference/scripts/docusaurus/cache-key.cjs'), {
 *     namespaces: 'registers/identifier-namespaces.csv',
 *     external: 'registers/external-identifiers.csv',   // optional
 *     schemes: 'registers/identifier-schemes.csv',      // optional
 *     proxies: ['registers/abb-proxies.csv'],           // optional, one or several
 *     localMap: () => new Map([['ABB-024', '/abbs/abb-024']]),   // optional
 *     files: ['registers/catalogue.csv'],               // optional, anything else the links read
 *   }]]
 *
 * Paths are relative to `root`, by default the site directory. A file that does not exist
 * counts as empty, so adding it later also refreshes the cache. With the cache turned off
 * there is nothing to key, and the config is left alone.
 */

const crypto = require('crypto');
const fs = require('fs');
const path = require('path');
const {toMap} = require('../lib/config.cjs');

/** The register paths the options name, in a stable order. */
function registerFiles(options = {}) {
  return [
    options.namespaces,
    options.external,
    options.schemes,
    ...[].concat(options.proxies || []),
    ...[].concat(options.files || []),
  ].filter(Boolean);
}

/** A short digest of the registers' contents and the local map: changes when a link could. */
function cacheKey(options = {}, root = process.cwd()) {
  const h = crypto.createHash('sha256');
  for (const rel of registerFiles(options)) {
    const file = path.resolve(root, rel);
    h.update(`${rel}\0`);
    h.update(fs.existsSync(file) ? fs.readFileSync(file) : Buffer.alloc(0));
    h.update('\0');
  }
  if (options.localMap) {
    const map = toMap(typeof options.localMap === 'function' ? options.localMap({routes: new Map()}) : options.localMap);
    h.update(JSON.stringify([...map.entries()].map(([k, v]) => [k, typeof v === 'string' ? v : JSON.stringify(v)]).sort()));
  }
  return h.digest('hex').slice(0, 16);
}

/** Append the key to the webpack (and Rspack) persistent cache version, where a cache is on. */
function foldCacheKey(config, key, label = 'xref') {
  const tag = `${label}-${key}`;
  if (config.cache && typeof config.cache === 'object') {
    config.cache.version = `${config.cache.version || ''}-${tag}`;
  }
  const rspack = config.experiments && config.experiments.cache;
  if (rspack && typeof rspack === 'object') {
    rspack.version = `${rspack.version || ''}-${tag}`;
  }
  return config;
}

module.exports = function cacheKeyPlugin(context, options = {}) {
  const root = options.root || context.siteDir;
  return {
    name: 'cross-reference-cache-key',
    configureWebpack(config) {
      foldCacheKey(config, cacheKey(options, root));
      return {};
    },
  };
};
module.exports.cacheKey = cacheKey;
module.exports.foldCacheKey = foldCacheKey;
module.exports.registerFiles = registerFiles;
