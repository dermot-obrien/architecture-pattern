// SPDX-FileCopyrightText: 2026 Dermot O'Brien
// SPDX-License-Identifier: Apache-2.0
'use strict';

/**
 * Shared registry sync: keep a catalogue's local copy of the federation registers
 * (identifier-namespaces.csv and optionally external-identifiers.csv) in step with a
 * central source folder or https URL, while preserving this catalogue's own self = yes row.
 *
 * Zero dependencies.
 */

const fs = require('fs');
const path = require('path');
const {parseCsvRow} = require('./registers.cjs');

function csvCell(val) {
  const s = String(val == null ? '' : val);
  return /[",\r\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
}

function parseTable(text) {
  const lines = String(text || '').replace(/^\uFEFF/, '').split(/\r?\n/).filter((l) => l.trim());
  if (!lines.length) return {header: [], rows: []};
  const header = parseCsvRow(lines[0]).map((h) => h.trim());
  const rows = lines.slice(1).map((line) => {
    const cells = parseCsvRow(line);
    return Object.fromEntries(header.map((h, i) => [h, (cells[i] || '').trim()]));
  });
  return {header, rows};
}

function formatTable(header, rows) {
  const out = [header.map(csvCell).join(',')];
  for (const row of rows) {
    out.push(header.map((h) => csvCell(row[h] || '')).join(','));
  }
  return `${out.join('\n')}\n`;
}

function detectSelfNamespace(localNamespacesFile) {
  if (!localNamespacesFile || !fs.existsSync(localNamespacesFile)) return null;
  const {rows} = parseTable(fs.readFileSync(localNamespacesFile, 'utf-8'));
  const hit = rows.find((r) => (r.self || '').toLowerCase() === 'yes');
  return hit ? hit.namespace : null;
}

async function readSourceText(source, filename) {
  if (/^https?:\/\//i.test(source)) {
    const base = source.endsWith('/') ? source : `${source}/`;
    const url = new URL(filename, base).href;
    const res = await fetch(url, {signal: AbortSignal.timeout(15000)});
    if (res.status === 404) return null;
    if (!res.ok) throw new Error(`${res.status} fetching ${url}`);
    return await res.text();
  }
  const file = path.resolve(source, filename);
  if (!fs.existsSync(file)) return null;
  return fs.readFileSync(file, 'utf-8');
}

function normalizeNamespaces(text, selfNamespace) {
  const {header, rows} = parseTable(text);
  if (!header.length) return '';
  const hasSelf = header.includes('self');
  const outHeader = hasSelf ? header : [...header, 'self'];
  const outRows = rows.map((r) => ({
    ...r,
    self: selfNamespace ? (r.namespace === selfNamespace ? 'yes' : 'no') : (r.self || ''),
  }));
  return formatTable(outHeader, outRows);
}

function normalizeExternal(text, selfNamespace) {
  const {header, rows} = parseTable(text);
  if (!header.length) return '';
  const filtered = selfNamespace ? rows.filter((r) => r.namespace !== selfNamespace) : rows;
  return formatTable(header, filtered);
}

function normalizeEol(text) {
  return String(text || '').replace(/^\uFEFF/, '').replace(/\r\n/g, '\n');
}

/**
 * Sync (or check drift of) local namespace and external-identifier registers against a
 * central registry source directory or https URL.
 */
async function syncRegistry({
  namespacesFile,
  externalFile,
  source,
  selfNamespace,
  check = false,
} = {}) {
  if (!source) {
    return {skipped: true, reason: 'no registrySource configured; registry is maintained locally', changed: false, files: []};
  }
  const selfCode = selfNamespace || detectSelfNamespace(namespacesFile);
  const results = [];
  let changed = false;

  const nsSrc = await readSourceText(source, 'identifier-namespaces.csv');
  if (nsSrc === null) {
    throw new Error(`identifier-namespaces.csv not found at registry source ${source}`);
  }
  const expectedNs = normalizeNamespaces(nsSrc, selfCode);
  const currentNs = namespacesFile && fs.existsSync(namespacesFile) ? normalizeEol(fs.readFileSync(namespacesFile, 'utf-8')) : null;
  if (currentNs === expectedNs) {
    results.push({name: 'identifier-namespaces.csv', file: namespacesFile, status: 'in-sync'});
  } else {
    changed = true;
    if (!check && namespacesFile) {
      fs.mkdirSync(path.dirname(namespacesFile), {recursive: true});
      fs.writeFileSync(namespacesFile, expectedNs, 'utf-8');
    }
    results.push({
      name: 'identifier-namespaces.csv',
      file: namespacesFile,
      status: currentNs === null ? 'missing' : (check ? 'drifted' : 'updated'),
    });
  }

  if (externalFile) {
    const extSrc = await readSourceText(source, 'external-identifiers.csv');
    if (extSrc !== null) {
      const expectedExt = normalizeExternal(extSrc, selfCode);
      const currentExt = fs.existsSync(externalFile) ? normalizeEol(fs.readFileSync(externalFile, 'utf-8')) : null;
      if (currentExt === expectedExt) {
        results.push({name: 'external-identifiers.csv', file: externalFile, status: 'in-sync'});
      } else {
        changed = true;
        if (!check) {
          fs.mkdirSync(path.dirname(externalFile), {recursive: true});
          fs.writeFileSync(externalFile, expectedExt, 'utf-8');
        }
        results.push({
          name: 'external-identifiers.csv',
          file: externalFile,
          status: currentExt === null ? 'missing' : (check ? 'drifted' : 'updated'),
        });
      }
    }
  }

  return {skipped: false, selfNamespace: selfCode, changed, files: results};
}

module.exports = {
  syncRegistry,
  detectSelfNamespace,
  normalizeNamespaces,
  normalizeExternal,
  parseTable,
  formatTable,
};
