// SPDX-FileCopyrightText: 2026 Dermot O'Brien
// SPDX-License-Identifier: Apache-2.0
'use strict';

/**
 * Remark plugin: turn cross-catalogue references into links.
 *
 *   [Identity Provider](ops:ABB-024)    a link whose target is a reference
 *   see ops:ABB-024                      bare text, linked as written
 *
 * In the catalogue's own namespace a reference links to the page inside this build, so the
 * build's link check covers it. In another namespace it links to that identifier's row in
 * the identifier register, or to the namespace's url_template ({base_url}id/{id}/ by
 * default), with a tooltip. Nothing is fetched while building. A code that isn't
 * registered is left alone, so ordinary text with a colon is never touched. A reference
 * that can't resolve stays as plain text, with a warning.
 *
 * Options, in docusaurus.config.js:
 *
 *   remarkPlugins: [[require('<skills>/cross-reference/scripts/docusaurus/remark-xref.cjs'), {
 *     namespaces: 'registers/identifier-namespaces.csv',   // required
 *     external: 'registers/external-identifiers.csv',      // optional
 *     schemes: 'registers/identifier-schemes.csv',         // optional, CSV with a prefix column
 *     localUrlFor: (id) => '/abbs/abb-024',                // or localMap: () => Map of id -> path
 *   }]]
 *
 * bare: true also links an identifier written without a code, AP-004, when localUrlFor or
 * localMap knows it. One it does not know is left alone without a warning, since text is
 * full of things shaped like identifiers (ISO-9001). Never inside a heading, so a page's
 * own title is not a link.
 *
 * localUrlFor(id, file) is also given the vfile being built, so it can return a Markdown
 * file path relative to that page, which Docusaurus then resolves and checks like any other
 * file link. It may return {url, title} to set the link's tooltip.
 *
 * A local proxy's own identifier (proxies: one or more proxy registers) links to the block
 * the proxy stands in for, or stays plain text while that block has no URL: no link lands on
 * a proxy page, which only records what this catalogue assumes of the block. Set
 * proxyLinks: 'proxy' to link to the proxy page instead until the proxy redirects.
 *
 * Paths are relative to `root`, by default the working directory. Put it before any
 * plugin that links bare identifiers, which then leaves the new links alone.
 */

const path = require('path');
const {loadRegisters, findReferences, ID_RE} = require('../lib/registers.cjs');
const {toMap} = require('../lib/config.cjs');

// A namespaced link target; the identifier is checked against its catalogue's id_pattern.
const LINK_RE = /^([a-z][a-z0-9]*):(\S+)$/;
const SKIP_TYPES = new Set(['link', 'linkReference', 'code', 'inlineCode', 'html']);

function remarkXref(options = {}) {
  const root = options.root || process.cwd();
  const abs = (p) => (p ? path.resolve(root, p) : undefined);
  const warn = options.onWarn || ((m) => console.warn(`[cross-reference] ${m}`));
  const bare = Boolean(options.bare);
  const proxyLinks = options.proxyLinks === 'proxy' ? 'proxy' : 'authoritative';
  const linkInlineCode = Boolean(options.linkInlineCode);
  let regs = options.registers || null;
  let localUrlFor = options.localUrlFor || null;
  let ready = false;

  function setup() {
    if (regs && ready) return;
    if (!regs) {
      regs = loadRegisters({
        namespaces: abs(options.namespaces),
        external: abs(options.external),
        schemes: abs(options.schemes),
        proxies: options.proxies ? [].concat(options.proxies).map(abs) : undefined,
      });
      regs.warnings.forEach(warn);
    }
    if (!localUrlFor && options.localMap) {
      let map = null;
      localUrlFor = (id) => {
        if (!map) map = toMap(typeof options.localMap === 'function' ? options.localMap() : options.localMap);
        return map.get(id) || null;
      };
    }
    ready = true;
  }

  function resolveBare(id, file) {
    if (proxyLinks !== 'proxy' && regs && typeof regs.proxyTarget === 'function') {
      const target = regs.proxyTarget(id);
      if (target) return {url: target.url, title: target.title};
    }
    const redirected = regs && typeof regs.proxyRedirectUrl === 'function' ? regs.proxyRedirectUrl(id) : null;
    if (redirected) return {url: redirected.url, title: redirected.title};
    const found = localUrlFor ? localUrlFor(id, file) : null;
    const url = found && typeof found === 'object' ? found.url : found;
    return {url: url || null, title: (found && found.title) || null};
  }

  function resolve(ns, id, file) {
    const r = regs.resolve(ns, id, localUrlFor && ((i) => localUrlFor(i, file)), {proxyLinks});
    if (r.problem) warn(`${r.problem}${file && file.path ? ` (in ${file.path})` : ''}; left unlinked`);
    return r;
  }

  // Docusaurus parses Markdown directives, so in "ops:ABB-024" the ":ABB-024" arrives as a
  // text directive after a text node ending "ops". Where the text before a plain directive
  // (no label, no attributes) ends in a registered code, put the directive back as text and
  // merge it with its neighbours. Other directives are untouched.
  function rejoinDirectives(parent) {
    const kids = parent.children;
    for (let i = 1; i < kids.length; i++) {
      const d = kids[i];
      const prev = kids[i - 1];
      if (d.type !== 'textDirective' || prev.type !== 'text') continue;
      if ((d.children && d.children.length) || (d.attributes && Object.keys(d.attributes).length)) continue;
      const m = /(?:^|[^\w/:.-])([a-z][a-z0-9]*)$/.exec(prev.value);
      if (!m || !regs.namespaces.has(m[1])) continue;
      let value = `${prev.value}:${d.name}`;
      let remove = 2;
      if (kids[i + 1] && kids[i + 1].type === 'text') {
        value += kids[i + 1].value;
        remove = 3;
      }
      kids.splice(i - 1, remove, {type: 'text', value});
      i -= 1;
    }
  }

  return (tree, file) => {
    setup();
    if (!regs.namespaces.size && !bare) return;
    const inHeading = new WeakSet();
    const queue = [tree];
    while (queue.length) {
      const parent = queue.shift();
      if (!parent || !Array.isArray(parent.children)) continue;
      rejoinDirectives(parent);
      let i = 0;
      while (i < parent.children.length) {
        const child = parent.children[i];

        if (child.type === 'link' && typeof child.url === 'string') {
          const m = LINK_RE.exec(child.url);
          if (m && regs.namespaces.has(m[1]) && regs.namespaces.get(m[1]).idRe.test(m[2])) {
            const r = resolve(m[1], m[2], file);
            if (r.url) {
              child.url = r.url;
              if (!child.title && r.title) child.title = r.title;
            } else {
              // Unresolvable: keep the text, drop the link, so the build has no broken link.
              parent.children.splice(i, 1, ...child.children);
              continue;
            }
          }
        }

        if (linkInlineCode && child.type === 'inlineCode' && typeof child.value === 'string' && !inHeading.has(parent)) {
          const trimmed = child.value.trim();
          const cm = LINK_RE.exec(trimmed);
          let r = null;
          if (cm && regs.namespaces.has(cm[1]) && regs.namespaces.get(cm[1]).idRe.test(cm[2])) r = resolve(cm[1], cm[2], file);
          else if (bare && (regs.self ? regs.self.idRe : ID_RE).test(trimmed)) r = resolveBare(trimmed, file);
          if (r && r.url) {
            const link = {type: 'link', url: r.url, children: [child]};
            if (r.title) link.title = r.title;
            parent.children.splice(i, 1, link);
            i += 1;
            continue;
          }
        }

        if (child.type === 'text') {
          const parts = [];
          let last = 0;
          for (const m of findReferences(child.value, regs, {bare})) {
            if (!m[1] && inHeading.has(parent)) continue;
            const r = m[1] ? resolve(m[1], m[2], file) : resolveBare(m[2], file);
            if (!r.url) continue;
            if (m.index > last) parts.push({type: 'text', value: child.value.slice(last, m.index)});
            const link = {type: 'link', url: r.url, children: [{type: 'text', value: m[0]}]};
            if (r.title) link.title = r.title;
            parts.push(link);
            last = m.index + m[0].length;
          }
          if (parts.length) {
            if (last < child.value.length) parts.push({type: 'text', value: child.value.slice(last)});
            parent.children.splice(i, 1, ...parts);
            i += parts.length;
            continue;
          }
        }

        if (!SKIP_TYPES.has(child.type) && Array.isArray(child.children)) {
          if (child.type === 'heading' || inHeading.has(parent)) inHeading.add(child);
          queue.push(child);
        }
        i++;
      }
    }
  };
}

module.exports = remarkXref;
