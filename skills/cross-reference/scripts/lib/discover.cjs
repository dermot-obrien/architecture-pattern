// SPDX-FileCopyrightText: 2026 Dermot O'Brien
// SPDX-License-Identifier: Apache-2.0
'use strict';

/**
 * Declarative local identifier discovery from Markdown YAML front matter, plus a combinator
 * for merging multiple local identifier sources (for example a register CSV and front matter).
 *
 * Lets any catalogue repository resolve its own identifiers from front matter fields such as
 * `id_code` (and retired aliases in `former_ids` or `aliases`) without writing custom glue.
 *
 * Zero dependencies.
 */

const fs = require('fs');
const path = require('path');
const {readCsv, ID_RE} = require('./registers.cjs');

const DEFAULT_SKIP = ['node_modules', 'build', 'dist', '.docusaurus'];

function toPosix(p) {
  return p.split(path.sep).join('/');
}

function unquote(v) {
  const s = v.trim();
  if ((s.startsWith('"') && s.endsWith('"')) || (s.startsWith("'") && s.endsWith("'"))) {
    return s.slice(1, -1);
  }
  return s;
}

/**
 * Parse flat scalar keys and simple string lists (inline `[a, b]` or block `- a`) from a
 * Markdown document's leading YAML front matter block. Ignores nested maps.
 */
function parseFrontMatter(text) {
  const norm = String(text || '').replace(/^\uFEFF/, '');
  if (!norm.startsWith('---\n') && !norm.startsWith('---\r\n')) return {};
  const lines = norm.split(/\r?\n/);
  let end = -1;
  for (let i = 1; i < lines.length; i++) {
    if (lines[i].trim() === '---' || lines[i].trim() === '...') { end = i; break; }
  }
  if (end === -1) return {};
  const out = {};
  let currentListKey = null;
  for (let i = 1; i < end; i++) {
    const raw = lines[i];
    if (!raw.trim() || raw.trim().startsWith('#')) continue;
    if (currentListKey && /^\s+-\s+(.+)$/.test(raw)) {
      const m = /^\s+-\s+(.+)$/.exec(raw);
      out[currentListKey].push(unquote(m[1]));
      continue;
    }
    currentListKey = null;
    if (/^\s/.test(raw)) continue;
    const kv = /^([A-Za-z0-9_-]+)\s*:\s*(.*)$/.exec(raw);
    if (!kv) continue;
    const key = kv[1];
    const val = kv[2].trim();
    if (val === '') {
      out[key] = [];
      currentListKey = key;
    } else if (val.startsWith('[') && val.endsWith(']')) {
      const inner = val.slice(1, -1).trim();
      out[key] = inner ? inner.split(',').map((item) => unquote(item)).filter(Boolean) : [];
    } else {
      out[key] = unquote(val);
    }
  }
  return out;
}

function walkMarkdown(dir, skip, out = []) {
  if (!fs.existsSync(dir)) return out;
  for (const e of fs.readdirSync(dir, {withFileTypes: true})) {
    if (e.name.startsWith('.') || skip.has(e.name)) continue;
    const p = path.join(dir, e.name);
    if (e.isDirectory()) walkMarkdown(p, skip, out);
    else if (/\.mdx?$/.test(e.name)) out.push(p);
  }
  return out;
}

function toList(value) {
  if (!value) return [];
  return Array.isArray(value) ? value.map((v) => String(v).trim()).filter(Boolean) : [String(value).trim()].filter(Boolean);
}

/**
 * Scan Markdown files under `scan` (relative to `root`) and collect identifiers declared in
 * front matter fields `fields` (default ['id_code']), plus legacy aliases in `formerFields`
 * (default ['former_ids', 'aliases']).
 *
 * Returns {entries, localUrlFor, localMap, toMap}, matching fromRegister()'s interface.
 */
function fromFrontmatter({
  root = process.cwd(),
  scan = null,
  skip = [],
  fields = ['id_code'],
  formerFields = ['former_ids', 'aliases'],
  titleFields = ['title', 'sidebar_label'],
  schemes = null,
} = {}) {
  const absRoot = path.resolve(root);
  const idFields = toList(fields);
  const aliasFields = toList(formerFields);
  const nameFields = toList(titleFields);
  const skipSet = new Set([...DEFAULT_SKIP, ...skip]);
  let allowedPrefixes = null;
  if (schemes) {
    const rows = readCsv(path.resolve(absRoot, schemes));
    const prefixes = rows.map((r) => (r.prefix || '').trim().toUpperCase()).filter(Boolean);
    if (prefixes.length) allowedPrefixes = new Set(prefixes);
  }

  let cache = null;
  function load() {
    if (cache) return cache;
    const map = new Map();
    const dirs = scan && scan.length ? scan.map((d) => path.resolve(absRoot, d)) : [absRoot];
    const seenFiles = new Set();
    for (const dir of dirs) {
      for (const file of walkMarkdown(dir, skipSet)) {
        const absFile = path.resolve(file);
        if (seenFiles.has(absFile)) continue;
        seenFiles.add(absFile);
        let text;
        try { text = fs.readFileSync(absFile, 'utf-8'); } catch { continue; }
        const fm = parseFrontMatter(text);
        if (!fm || !Object.keys(fm).length) continue;
        const ids = [];
        for (const f of idFields) ids.push(...toList(fm[f]));
        if (!ids.length) continue;
        const name = nameFields.map((f) => (typeof fm[f] === 'string' ? fm[f] : '')).find(Boolean) || '';
        const aliases = [];
        for (const f of aliasFields) aliases.push(...toList(fm[f]));
        const allIds = [...ids, ...aliases];
        for (const id of allIds) {
          if (!ID_RE.test(id)) continue;
          if (allowedPrefixes) {
            const dash = id.indexOf('-');
            const prefix = dash > 0 ? id.slice(0, dash).toUpperCase() : '';
            if (!allowedPrefixes.has(prefix)) continue;
          }
          if (!map.has(id)) {
            map.set(id, {id, name, file: absFile, alias: !ids.includes(id)});
          }
        }
      }
    }
    cache = map;
    return cache;
  }

  function title(entry) {
    return entry.name ? `${entry.id} ${entry.name}` : entry.id;
  }

  function localUrlFor(id, vfile) {
    const entry = load().get(id);
    if (!entry || !vfile || !vfile.path) return null;
    if (path.resolve(absRoot, vfile.path) === entry.file) return null;
    let rel = toPosix(path.relative(path.dirname(vfile.path), entry.file));
    if (!rel.startsWith('.')) rel = `./${rel}`;
    return {url: rel, title: title(entry)};
  }

  function localMap({routes} = {}) {
    const out = new Map();
    for (const entry of load().values()) {
      const rel = toPosix(path.relative(absRoot, entry.file));
      if (routes && routes.size) {
        const permalink = routes.get(rel);
        if (permalink) out.set(entry.id, permalink);
      } else {
        out.set(entry.id, rel);
      }
    }
    return out;
  }

  function toMap() {
    const out = new Map();
    for (const entry of load().values()) {
      out.set(entry.id, toPosix(path.relative(absRoot, entry.file)));
    }
    return out;
  }

  return {entries: load, localUrlFor, localMap, toMap};
}

/**
 * Combine several local identifier sources (for example fromRegister() and fromFrontmatter()).
 * Earlier sources win when two sources name the same identifier.
 */
function combineLocal(...sources) {
  const list = sources.filter(Boolean);
  function localUrlFor(id, vfile) {
    for (const src of list) {
      if (typeof src.localUrlFor !== 'function') continue;
      const hit = src.localUrlFor(id, vfile);
      if (hit) return hit;
    }
    return null;
  }
  function localMap(ctx) {
    const out = new Map();
    for (const src of list) {
      if (typeof src.localMap !== 'function') continue;
      const m = src.localMap(ctx);
      if (!m) continue;
      for (const [k, v] of m instanceof Map ? m.entries() : Object.entries(m)) {
        if (!out.has(k)) out.set(k, v);
      }
    }
    return out;
  }
  return {localUrlFor, localMap};
}

module.exports = {parseFrontMatter, fromFrontmatter, combineLocal};
