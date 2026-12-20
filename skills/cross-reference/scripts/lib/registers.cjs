// SPDX-FileCopyrightText: 2026 Dermot O'Brien
// SPDX-License-Identifier: Apache-2.0
'use strict';

/**
 * Namespace and identifier registers: which catalogue owns an identifier, and its URL.
 *
 * A reference to another catalogue's identifier is a compact URI (W3C CURIE Syntax 1.0):
 *
 *   ops:ABB-024     namespace ops, local identifier ABB-024
 *
 * A bare ABB-024 always means the catalogue the page is in. The namespace register maps
 * each short code to its catalogue's site; the identifier register maps one identifier to
 * its exact page when the site's addresses can't be built from the identifier.
 *
 * Zero dependencies. Every function takes paths and returns data: nothing is read from a
 * fixed location, so the same code serves a Docusaurus plugin, a CLI and a test.
 */

const fs = require('fs');

const DEFAULT_TEMPLATE = '{base_url}id/{id}/';
const NAMESPACE_RE = /^[a-z][a-z0-9]{1,5}$/;
// The identifier pattern assumed for a catalogue whose namespace row leaves id_pattern blank.
// Each catalogue keeps its own identifier scheme: a row's id_pattern (a regular expression,
// unanchored) says what that catalogue's identifiers look like, and wins over this default.
const ID_SOURCE = '[A-Z][A-Z0-9]*-[A-Za-z0-9]+(?:[.-][A-Za-z0-9]+)*';
const ID_RE = new RegExp(`^${ID_SOURCE}$`);

/** The anchored expressions for one identifier pattern: whole id, and id at the start of text. */
function idMatchers(pattern) {
  const source = pattern || ID_SOURCE;
  return {idPattern: source, idRe: new RegExp(`^(?:${source})$`), idHead: new RegExp(`^(?:${source})(?![A-Za-z0-9])`)};
}

function parseCsvRow(line) {
  const fields = [];
  let i = 0;
  while (i <= line.length) {
    if (i === line.length) { fields.push(''); break; }
    if (line[i] === '"') {
      let val = '';
      i++;
      while (i < line.length) {
        if (line[i] === '"' && line[i + 1] === '"') { val += '"'; i += 2; }
        else if (line[i] === '"') { i++; break; }
        else { val += line[i]; i++; }
      }
      fields.push(val);
      if (line[i] === ',') i++;
    } else {
      const next = line.indexOf(',', i);
      if (next === -1) { fields.push(line.slice(i)); break; }
      fields.push(line.slice(i, next));
      i = next + 1;
    }
  }
  return fields;
}

/** Rows of a CSV file as objects keyed by the trimmed header. A missing file is no rows. */
function readCsv(file) {
  if (!file || !fs.existsSync(file)) return [];
  const lines = fs.readFileSync(file, 'utf-8').replace(/^﻿/, '').split(/\r?\n/).filter((l) => l.trim());
  if (!lines.length) return [];
  const header = parseCsvRow(lines[0]).map((h) => h.trim());
  return lines.slice(1).map((line) => {
    const cells = parseCsvRow(line);
    return Object.fromEntries(header.map((h, i) => [h, (cells[i] || '').trim()]));
  });
}

/**
 * Load and validate the registers.
 *
 *   namespaces  path of the namespace register (namespace,name,self,base_url,url_template,manifest,owner,notes)
 *   external    optional path of the identifier register (namespace,id,name,repository,url,notes)
 *   schemes     optional path of a CSV with a `prefix` column: the catalogue's identifier
 *               prefixes, which a namespace code may not equal
 *   prefixes    optional extra prefixes, as an array
 *
 * Rows that break a rule are skipped, with a warning saying why. Returns an object with
 * the namespaces, the registered identifiers, the warnings and the lookups below.
 */
/* proxies may be one register or a list of them, such as one per kind of building block. */
function loadRegisters({namespaces, external, schemes, proxies, prefixes = []} = {}) {
  const warnings = [];
  const reserved = new Set(prefixes.map((p) => String(p).toLowerCase()));
  for (const r of readCsv(schemes)) if (r.prefix) reserved.add(r.prefix.toLowerCase());

  const nsMap = new Map();
  for (const row of readCsv(namespaces)) {
    const code = row.namespace;
    const skip = (why) => warnings.push(`namespace register: skipped "${code}": ${why}`);
    if (!NAMESPACE_RE.test(code)) { skip('a code is 2 to 6 lower case letters or digits, starting with a letter'); continue; }
    if (reserved.has(code)) { skip('it is an identifier prefix, so it would read as a type'); continue; }
    if (nsMap.has(code)) { skip('duplicate'); continue; }
    const baseUrl = row.base_url && !row.base_url.endsWith('/') ? `${row.base_url}/` : (row.base_url || '');
    let matchers;
    try { matchers = idMatchers(row.id_pattern); } catch (e) { skip(`id_pattern is not a valid regular expression: ${e.message}`); continue; }
    nsMap.set(code, {
      ...matchers,
      namespace: code,
      name: row.name || code,
      self: (row.self || '').toLowerCase() === 'yes',
      baseUrl,
      template: row.url_template || DEFAULT_TEMPLATE,
      manifest: row.manifest || '',
      owner: row.owner || '',
    });
  }
  const selves = [...nsMap.values()].filter((n) => n.self);
  if (selves.length > 1) warnings.push(`namespace register: ${selves.length} rows say self = yes; only ${selves[0].namespace} is used`);

  const ids = new Map();
  for (const row of readCsv(external)) {
    const key = `${row.namespace}:${row.id}`;
    const skip = (why) => warnings.push(`identifier register: skipped ${key}: ${why}`);
    const ns = nsMap.get(row.namespace);
    if (!ns) { skip(`${row.namespace} is not in the namespace register`); continue; }
    if (ns.self) { skip(`${row.namespace} is this catalogue, whose identifiers live in its own registers`); continue; }
    if (!ns.idRe.test(row.id)) { skip(`not an identifier of ${row.namespace} (id_pattern ${ns.idPattern})`); continue; }
    if (!/^https?:\/\//.test(row.url)) { skip('url must be absolute (http or https)'); continue; }
    if (ids.has(key)) { skip('duplicate'); continue; }
    ids.set(key, {namespace: row.namespace, id: row.id, name: row.name, repository: row.repository, url: row.url});
  }

  const self = selves[0] || null;
  const selfIdRe = self ? self.idRe : ID_RE;

  const proxyMap = new Map();
  for (const row of [].concat(proxies || []).flatMap((f) => readCsv(f))) {
    const localId = row.local_id || row.id || '';
    const rawAuth = row.authoritative_ref || row.authoritative || '';
    const role = (row.federation_role || row.role || 'proxy').toLowerCase();
    const skip = (why) => warnings.push(`proxy register: skipped ${localId || '(blank)'}: ${why}`);
    if (!selfIdRe.test(localId)) { skip('local_id must be one of this catalogue\'s identifiers'); continue; }
    if (proxyMap.has(localId)) { skip('duplicate local_id'); continue; }
    const m = /^([a-z][a-z0-9]{1,5}):(.+)$/.exec(rawAuth); // a namespace code as NAMESPACE_RE
    if (!m) { skip(`authoritative "${rawAuth}" must be of the form ns:ID`); continue; }
    const targetNs = nsMap.get(m[1]);
    if (!targetNs) { skip(`namespace "${m[1]}" is not in the namespace register`); continue; }
    if (!targetNs.idRe.test(m[2])) { skip(`"${m[2]}" is not an identifier of ${m[1]} (id_pattern ${targetNs.idPattern})`); continue; }
    if (targetNs.self) { skip(`"${rawAuth}" points to this catalogue itself`); continue; }
    const redirectOnPublish = /^(true|yes|1)$/i.test(row.redirect_on_publish || '');
    proxyMap.set(localId, {
      localId,
      localName: row.local_name || '',
      localPath: row.local_path || '',
      role,
      authoritative: rawAuth,
      namespace: m[1],
      targetId: m[2],
      authoritativeName: row.authoritative_name || '',
      owningDomain: row.owning_domain || row.enterprise_domain || '',
      owningArchitect: row.owning_architect || row.enterprise_ea || '',
      redirectOnPublish,
      rationale: row.rationale || '',
    });
  }

  /** The registered row for an identifier in another catalogue, or null. */
  function entry(namespace, id) {
    return ids.get(`${namespace}:${id}`) || null;
  }

  /** Parse an identifier into its scheme prefix and optional area segment (e.g. ABB-INT-001 -> abb, INT). */
  function parseIdentifierParts(id) {
    const str = String(id || '').trim();
    const dash = str.indexOf('-');
    const schemeUpper = dash > 0 ? str.slice(0, dash).toUpperCase() : '';
    const scheme = schemeUpper.toLowerCase();
    const rest = dash > 0 ? str.slice(dash + 1) : '';
    const areaMatch = /^([A-Za-z][A-Za-z0-9]*)-[0-9]/.exec(rest);
    const area = areaMatch ? areaMatch[1] : '';
    return {scheme, schemeUpper, area, areaLower: area.toLowerCase()};
  }

  /** Expand a namespace url_template with {base_url}, {id}, {id_lower}, {scheme}, {scheme_upper}, {area}, {area_lower}. */
  function expandUrlTemplate(template, baseUrl, id) {
    const parts = parseIdentifierParts(id);
    return (template || DEFAULT_TEMPLATE)
      .replace(/\{base_url\}/g, baseUrl)
      .replace(/\{id\}/g, encodeURIComponent(id))
      .replace(/\{id_lower\}/g, encodeURIComponent(String(id).toLowerCase()))
      .replace(/\{scheme\}/g, encodeURIComponent(parts.scheme))
      .replace(/\{scheme_upper\}/g, encodeURIComponent(parts.schemeUpper))
      .replace(/\{area\}/g, encodeURIComponent(parts.area))
      .replace(/\{area_lower\}/g, encodeURIComponent(parts.areaLower));
  }

  /** URL of an identifier in another catalogue: its row, else the namespace template. Null when neither gives one. */
  function externalUrl(namespace, id) {
    const e = entry(namespace, id);
    if (e) return e.url;
    const ns = nsMap.get(namespace);
    if (!ns || ns.self || !ns.baseUrl) return null;
    return expandUrlTemplate(ns.template, ns.baseUrl, id);
  }

  /** Tooltip for a link into another catalogue. */
  function titleFor(namespace, id) {
    const e = entry(namespace, id);
    if (e && e.name) return `${e.name} (${e.repository || namespace})`;
    const ns = nsMap.get(namespace);
    return ns && !ns.self ? `${id} in ${ns.name}` : null;
  }

  /**
   * When a local identifier is a registered proxy with redirect_on_publish = true AND its
   * authoritative foreign reference resolves to a URL, return {url, title, authoritative}.
   * Otherwise return null so the site keeps serving the local proxy page (e.g. assumed ports).
   */
  function proxyRedirectUrl(localId) {
    const p = proxyMap.get(localId);
    if (!p || !p.redirectOnPublish) return null;
    const url = externalUrl(p.namespace, p.targetId);
    if (!url) return null;
    const ns = nsMap.get(p.namespace);
    const title = p.authoritativeName
      ? `${p.authoritativeName} (${p.authoritative} in ${ns ? ns.name : p.namespace})`
      : titleFor(p.namespace, p.targetId);
    return {url, title, authoritative: p.authoritative};
  }

  /**
   * Where a link to a local proxy's own identifier goes: the block it stands in for, whatever
   * redirect_on_publish says. Returns null when the identifier is not a proxy, and
   * {url: null, ...} when it is one but the owning catalogue has no URL for the block yet.
   */
  function proxyTarget(localId) {
    const p = proxyMap.get(localId);
    if (!p) return null;
    const url = externalUrl(p.namespace, p.targetId);
    const ns = nsMap.get(p.namespace);
    const title = p.authoritativeName
      ? `${p.authoritativeName} (${p.authoritative} in ${ns ? ns.name : p.namespace})`
      : titleFor(p.namespace, p.targetId);
    return {url: url || null, title, authoritative: p.authoritative};
  }

  /**
   * Resolve a reference. localUrlFor(id) gives this catalogue's own page for an identifier:
   * a URL, or {url, title}, or null. Returns {url, title, problem}: url null and problem set
   * when it can't resolve.
   *
   * proxyLinks says where a reference to a local proxy's own identifier goes:
   * 'authoritative' (the default) links to the block the proxy stands in for, or leaves the
   * reference unlinked while that block has no URL, so no link ever lands on the proxy;
   * 'proxy' links to the proxy page unless the proxy redirects and the block has a URL.
   */
  function resolve(namespace, id, localUrlFor, {proxyLinks = 'authoritative'} = {}) {
    const ns = nsMap.get(namespace);
    if (!ns) return {url: null, title: null, problem: `${namespace} is not a registered namespace`};
    if (ns.self) {
      if (proxyLinks !== 'proxy') {
        const target = proxyTarget(id);
        if (target) return target.url ? {url: target.url, title: target.title, problem: null}
          : {url: null, title: null, problem: null};
      }
      const redirected = proxyRedirectUrl(id);
      if (redirected) return {url: redirected.url, title: redirected.title, problem: null};
      const found = localUrlFor ? localUrlFor(id) : null;
      const url = found && typeof found === 'object' ? found.url : found;
      return url ? {url, title: (found && found.title) || null, problem: null}
        : {url: null, title: null, problem: `${namespace}:${id} is not an identifier this catalogue publishes`};
    }
    const url = externalUrl(namespace, id);
    return url ? {url, title: titleFor(namespace, id), problem: null}
      : {url: null, title: null, problem: `${namespace}:${id} has no URL: register it in the identifier register or give ${namespace} a base_url`};
  }

  return {namespaces: nsMap, ids, proxies: proxyMap, warnings, self, entry, externalUrl, titleFor, proxyRedirectUrl, proxyTarget, resolve};
}

/**
 * A regular expression matching a reference in text in any of the given codes, or null:
 * group 1 the code, group 2 the identifier. With `bare`, it also matches an identifier
 * written without a code, with group 1 undefined or empty.
 */
function referenceRegex(codes, {bare = false} = {}) {
  // Kept for callers that predate id_pattern: it assumes the default pattern for every
  // catalogue. findReferences honours each catalogue's own id_pattern.
  const names = [...codes].sort((a, b) => b.length - a.length);
  if (!bare) return names.length ? new RegExp(`(?<![\\w/:.-])(${names.join('|')}):(${ID_SOURCE})`, 'g') : null;
  const ns = names.length ? `(?:(${names.join('|')}):)?` : '()';
  return new RegExp(`(?<![\\w/:.-])${ns}(${ID_SOURCE})(?![\\w])`, 'g');
}

/**
 * Every reference in a text, each identifier matched by its own catalogue's id_pattern. Each
 * result is like a RegExp match: [text, code, identifier] with index. With `bare`, it also
 * finds this catalogue's identifiers written without a code (code '').
 */
function findReferences(text, regs, {bare = false} = {}) {
  const out = [];
  const esc = (s) => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  const codes = [...regs.namespaces.keys()].sort((a, b) => b.length - a.length);
  if (codes.length) {
    const re = new RegExp(`(?<![\\w/:.-])(${codes.map(esc).join('|')}):`, 'g');
    let m;
    while ((m = re.exec(text)) !== null) {
      const id = regs.namespaces.get(m[1]).idHead.exec(text.slice(m.index + m[0].length));
      if (!id) continue;
      const hit = [m[0] + id[0], m[1], id[0]];
      hit.index = m.index;
      out.push(hit);
      re.lastIndex = m.index + hit[0].length;
    }
  }
  if (bare) {
    const source = regs.self ? regs.self.idPattern : ID_SOURCE;
    const re = new RegExp(`(?<![\\w/:.-])(${source})(?![\\w])`, 'g');
    let m;
    while ((m = re.exec(text)) !== null) {
      if (out.some((h) => m.index >= h.index && m.index < h.index + h[0].length)) continue;
      const hit = [m[0], '', m[1]];
      hit.index = m.index;
      out.push(hit);
    }
    out.sort((a, b) => a.index - b.index);
  }
  return out;
}

module.exports = {
  loadRegisters, readCsv, parseCsvRow, referenceRegex, findReferences, idMatchers,
  DEFAULT_TEMPLATE, NAMESPACE_RE, ID_RE, ID_SOURCE,
};
