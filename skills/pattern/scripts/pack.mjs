// SPDX-License-Identifier: Apache-2.0
// Decision-pack pieces that hold for any pattern repository, with no site behind them.
//
// A decision pack is the pattern in full, then what it rests on: the patterns its scenarios run
// (its participating patterns, a pattern used as a building block of this one), and its
// building blocks. A building block is printed as its one-page Summary, the `## Summary`
// section of its own document, followed by what this pattern does with it: its role, the
// connections and ports the pattern uses, the scenario steps that touch it and the controls
// enforced at it. The full document is a link away.
//
// This module reads documents and returns data and HTML. Printing, the site, the register of
// patterns and the readiness rules are the repository's.
//
//   import {packPlan, blockSummary, usageOf, summaryPageHtml, patternSummaryHtml} from
//     '<skills>/pattern/scripts/pack.mjs';

import {marked} from 'marked';
import matter from 'gray-matter';

export const BLOCK_ID = /^\s*\[?((?:ABB-\d{3})|(?:SBB-\d{3}(?:\.\d+){0,2}))\b/;
export const PATTERN_ID = /\b([A-Z]{2,5}-\d{3})\b/;
const LOCAL_ID = /^\s*\[?(\d{1,3})\b/;

const strip = (s) => String(s || '').replace(/<!--[\s\S]*?-->/g, '');
const cellText = (s) => String(s || '').replace(/\[([^\]]*)\]\([^)]*\)/g, '$1').replace(/[*`]/g, '').trim();

function cells(line) {
  const t = line.trim().replace(/^\|/, '').replace(/\|$/, '');
  return t.split(/(?<!\\)\|/).map((c) => c.trim());
}

// [{level, title, body}] for every heading, the body running to the next heading at any level.
export function sections(markdown) {
  const body = strip(matter(markdown).content);
  const out = [];
  let cur = null;
  let fence = false;
  for (const line of body.split(/\r?\n/)) {
    if (/^\s*```/.test(line)) fence = !fence;
    const h = !fence && line.match(/^(#{1,6})\s+(.*?)\s*#*\s*$/);
    if (h) {
      cur = {level: h[1].length, title: h[2].trim(), lines: []};
      out.push(cur);
    } else if (cur) cur.lines.push(line);
  }
  return out.map((s) => ({level: s.level, title: s.title, body: s.lines.join('\n')}));
}

// A section and everything under it, to the next heading at its level or above.
export function sectionWithin(markdown, title) {
  const secs = sections(markdown);
  const want = (Array.isArray(title) ? title : [title]).map((t) => t.toLowerCase());
  const i = secs.findIndex((s) => want.includes(s.title.toLowerCase()));
  if (i < 0) return null;
  const parts = [secs[i].body];
  for (const s of secs.slice(i + 1)) {
    if (s.level <= secs[i].level) break;
    parts.push(`${'#'.repeat(s.level)} ${s.title}\n${s.body}`);
  }
  return {title: secs[i].title, level: secs[i].level, body: parts.join('\n')};
}

// Every table in a block of Markdown, as rows keyed by header.
export function tables(text) {
  const out = [];
  let header = null;
  let rows = [];
  for (const line of String(text || '').split(/\r?\n/)) {
    if (line.trim().startsWith('|')) {
      const c = cells(line);
      if (c.every((x) => /^:?-{2,}:?$/.test(x))) continue;
      if (!header) header = c;
      else rows.push(Object.fromEntries(header.map((h, i) => [h, c[i] ?? ''])));
    } else if (header) {
      out.push(rows);
      header = null;
      rows = [];
    }
  }
  if (header) out.push(rows);
  return out;
}

const get = (row, ...names) => {
  const keys = Object.keys(row);
  for (const n of names) {
    const k = keys.find((x) => x.toLowerCase() === n.toLowerCase());
    if (k !== undefined) return row[k];
  }
  return '';
};

const ABB_ID = /^\s*\[?(ABB-\d{3})\b/;

// Needs is optional and found by its header. A table without the column, and an empty
// cell, name no block.
function needsOf(cell) {
  const m = cellText(cell).match(ABB_ID);
  return m ? m[1] : '';
}

// The context that owns a step is the part_of of the block in Needs. It is not a column.
// An empty Needs has no context to show, and a block this reading was not given has none
// either: nothing is invented. blocks maps an id to {part_of}, to a part_of id, or to
// the block's own markdown.
function contextOf(needs, blocks) {
  if (!needs || !blocks) return '';
  const block = blocks[needs];
  if (!block) return '';
  if (typeof block === 'string') {
    if (block.trimStart().startsWith('---')) {
      const part = matter(block).data?.part_of;
      return part ? String(part).trim() : '';
    }
    return block.includes('\n') ? '' : block.trim();
  }
  return block.part_of ? String(block.part_of).trim() : '';
}

function followsOf(body) {
  const m = String(body || '').match(/^\s*Follows:\s*(\S+)\s*$/im);
  return m ? m[1] : '';
}

const leadingId = (text, re = BLOCK_ID) => {
  const m = cellText(text).match(re) || cellText(text).match(LOCAL_ID);
  return m ? m[1] : '';
};

// The pattern's tables, read the way the model skill reads them.
export function readPattern(markdown, {blockId = BLOCK_ID, blocks: knownBlocks = {}} = {}) {
  const fm = matter(markdown).data || {};
  const rowsOf = (title) => {
    const s = sectionWithin(markdown, title);
    return s ? tables(s.body).flat() : [];
  };
  const blocks = rowsOf(['Building Blocks', 'Required Building Blocks']).map((row) => {
    const first = Object.values(row)[0] || '';
    return {id: leadingId(first, blockId), text: cellText(first), row};
  }).filter((b) => b.id);
  const connections = rowsOf(['Connections', 'Interfaces']).map((row) => ({
    id: cellText(get(row, 'Connection', 'Interface')),
    consumer: leadingId(get(row, 'Consumer'), blockId), consumerText: cellText(get(row, 'Consumer')),
    consumerPort: cellText(get(row, 'Consumer integration point', 'Consumer Port')).split(/\s+/)[0] || '',
    provider: leadingId(get(row, 'Provider'), blockId), providerText: cellText(get(row, 'Provider')),
    providerPort: cellText(get(row, 'Provider integration point', 'Provider Port')).split(/\s+/)[0] || '',
    purpose: cellText(get(row, 'Purpose')),
  })).filter((c) => c.id);
  const scen = sectionWithin(markdown, 'Scenarios');
  const scenarios = [];
  if (scen) {
    for (const s of sections(`## Scenarios\n${scen.body}`).slice(1)) {
      const m = s.title.match(/^(S\d+)\b[\s:.-]*(.*)$/);
      if (!m) continue;
      const follows = followsOf(s.body);
      const steps = tables(s.body).flat().map((row) => {
        const step = {
          step: cellText(get(row, 'Step')),
          actor: leadingId(get(row, 'Actor'), blockId), actorText: cellText(get(row, 'Actor')),
          target: leadingId(get(row, 'Target'), blockId), targetText: cellText(get(row, 'Target')),
          action: cellText(get(row, 'Action')),
          connection: cellText(get(row, 'Connection', 'Interface')),
          uses: cellText(get(row, 'Uses')),
        };
        // Context is derived, and only when Needs names a block. An empty cell adds neither.
        const needs = needsOf(get(row, 'Needs'));
        if (needs) {
          step.needs = needs;
          const context = contextOf(needs, knownBlocks);
          if (context) step.context = context;
        }
        return step;
      }).filter((st) => st.step);
      const scenario = {key: m[1], name: m[2], steps};
      if (follows) scenario.follows = follows;
      scenarios.push(scenario);
    }
  }
  const controls = rowsOf(['Controls and Guardrails', 'Controls']).map((row) => ({
    id: cellText(Object.values(row)[0] || '').split(/\s+/)[0],
    description: cellText(get(row, 'Description', 'Control')),
    where: cellText(get(row, 'Enforcement point', 'Enforcement Point', 'Applies To')),
  })).filter((c) => c.id);
  const applied = rowsOf('Patterns Applied').map((row) => {
    const first = cellText(Object.values(row)[0] || '');
    const m = first.match(PATTERN_ID);
    return m ? {id: m[1], text: first, aggregation: cellText(get(row, 'Aggregation')).toLowerCase(),
      role: cellText(get(row, 'Role in this reference architecture', 'Role in this pattern', 'Role'))} : null;
  }).filter(Boolean);
  return {frontmatter: fm, blocks, connections, scenarios, controls, applied};
}

// The patterns this one's scenarios run, from its Uses cells, with the scenarios run and how
// Patterns Applied says it is held: `shared` (owned and approved elsewhere) or `composite`.
export function participatingPatterns(markdown, opts = {}) {
  const p = readPattern(markdown, opts);
  const found = new Map();
  for (const sc of p.scenarios) {
    for (const st of sc.steps) {
      const m = st.uses.match(/^([A-Z]{2,5}-\d{3})\s+(S\d+)/);
      if (!m) continue;
      const entry = found.get(m[1]) || {id: m[1], scenarios: [], steps: []};
      if (!entry.scenarios.includes(m[2])) entry.scenarios.push(m[2]);
      entry.steps.push({scenario: sc.key, step: st.step, uses: st.uses});
      found.set(m[1], entry);
    }
  }
  for (const entry of found.values()) {
    const row = p.applied.find((a) => a.id === entry.id);
    entry.aggregation = row?.aggregation || 'shared';
    entry.role = row?.role || '';
  }
  return [...found.values()];
}

// The `## Summary` of a building block's document, as Markdown, or null when it has none.
export function blockSummary(markdown) {
  const s = sectionWithin(String(markdown || '').replace(SKIP_BLOCK, ''), 'Summary');
  const body = s ? pullOut(s.body) : '';
  return body || null;
}

const SKIP_BLOCK = /<!--\s*deck:skip\s*-->[\s\S]*?<!--\s*\/deck:skip\s*-->/g;

// The Summary as it is pulled out: its prose and points only. A deck:skip block (the components
// view a building block shows straight after its Summary) and every comment are left out.
export function pullOut(text) {
  return String(text || '')
    .replace(SKIP_BLOCK, '')
    .replace(/<!--[\s\S]*?-->/g, '')
    .replace(/\n{3,}/g, '\n\n')
    .trim();
}

// What a pattern does with one building block.
export function usageOf(pattern, id) {
  const p = typeof pattern === 'string' ? readPattern(pattern) : pattern;
  const row = p.blocks.find((b) => b.id === id);
  const role = row ? Object.entries(row.row).slice(1).map(([k, v]) => [k, cellText(v)]).filter(([, v]) => v) : [];
  const connections = p.connections.filter((c) => c.consumer === id || c.provider === id).map((c) => {
    const asProvider = c.provider === id;
    return {
      id: c.id, purpose: c.purpose,
      side: asProvider ? 'provides' : 'consumes',
      port: asProvider ? c.providerPort : c.consumerPort,
      other: asProvider ? c.consumerText : c.providerText,
      otherPort: asProvider ? c.consumerPort : c.providerPort,
    };
  });
  const steps = p.scenarios.flatMap((sc) => sc.steps
    .filter((st) => st.actor === id || st.target === id)
    .map((st) => ({scenario: sc.key, name: sc.name, step: st.step, action: st.action, uses: st.uses,
      acts: st.actor === id})));
  const controls = p.controls.filter((c) => new RegExp(`(^|[^\\w.-])${id.replace(/\./g, '\\.')}(?![\\w.])`).test(c.where));
  return {id, title: row?.text || id, role, connections, steps, controls};
}

// Which documents a pack holds and in what form. `resolvePattern(id)` returns
// `{markdown, approved}` for a participating pattern, or null. A building block the pattern
// shares with an approved, shared participating pattern is decided there, so it is left out
// and the reason recorded.
export function packPlan(markdown, {resolvePattern = () => null, blockId = BLOCK_ID} = {}) {
  const p = readPattern(markdown, {blockId});
  const participating = participatingPatterns(markdown, {blockId}).map((entry) => {
    const doc = resolvePattern(entry.id);
    const blocks = doc ? readPattern(doc.markdown, {blockId}).blocks.map((b) => b.id) : [];
    return {...entry, found: !!doc, approved: !!doc?.approved, blocks};
  });
  const blocks = [];
  const omitted = [];
  for (const b of p.blocks) {
    if (blocks.includes(b.id) || !blockId.test(b.id)) continue;
    const decided = participating.find((pp) => pp.approved && pp.aggregation === 'shared' && pp.blocks.includes(b.id));
    if (decided) omitted.push({id: b.id, by: decided.id});
    else blocks.push(b.id);
  }
  return {participating, blocks, omitted};
}

const esc = (s) => String(s ?? '').replace(/[&<>"]/g, (c) => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));

export const SUMMARY_CSS = `
  @page { size: A4; }
  body { font-family: 'Segoe UI', Arial, sans-serif; font-size: 10.5px; color: #1f2328; line-height: 1.38; margin: 0; }
  header { border-bottom: 2px solid #1A1A2E; padding-bottom: 6px; margin-bottom: 10px; }
  header .kind { font-size: 9px; text-transform: uppercase; letter-spacing: .06em; color: #5E6B7F; }
  header h1 { font-size: 17px; margin: 2px 0 0; }
  header .meta { color: #5E6B7F; font-size: 9.5px; margin-top: 2px; }
  h2 { font-size: 12px; margin: 12px 0 4px; color: #1A1A2E; }
  h3 { font-size: 11px; margin: 10px 0 3px; }
  p { margin: 4px 0; } ul { margin: 3px 0 3px 16px; padding: 0; } li { margin: 1px 0; }
  table { border-collapse: collapse; width: 100%; margin: 4px 0; font-size: 9.8px; }
  th, td { border: 1px solid #D1D1D5; padding: 3px 5px; text-align: left; vertical-align: top; }
  th { background: #F0F2F5; }
  code { font-family: Consolas, monospace; font-size: 9.5px; background: #F0F2F5; padding: 0 2px; }
  .usage { border: 1px solid #A5C8EC; background: #F5F9FD; padding: 4px 10px 8px; margin-top: 12px; }
  .usage h2 { margin-top: 6px; }
  .more { margin-top: 10px; color: #5E6B7F; font-size: 9.5px; }
  a { color: #2F5DA8; }
`;

function page({kind, id, title, meta, body, link}) {
  return `<!doctype html><html><head><meta charset="utf-8"><title>${esc(id)} ${esc(title)}</title>
<style>${SUMMARY_CSS}</style></head><body>
<header><div class="kind">${esc(kind)}</div><h1>${esc(title.startsWith(id) ? title : `${id} ${title}`)}</h1>
<div class="meta">${esc(meta)}</div></header>
${body}
${link ? `<p class="more">The full document: <a href="${esc(link)}">${esc(link)}</a></p>` : ''}
</body></html>`;
}

function usageHtml(usage, patternId) {
  const parts = [];
  if (usage.role.length) {
    parts.push(`<table>${usage.role.map(([k, v]) => `<tr><th>${esc(k)}</th><td>${esc(v)}</td></tr>`).join('')}</table>`);
  }
  if (usage.connections.length) {
    parts.push(`<h3>Connections</h3><table><tr><th>Connection</th><th>This block</th><th>Integration point</th><th>With</th><th>Their integration point</th><th>Purpose</th></tr>${
      usage.connections.map((c) => `<tr><td>${esc(c.id)}</td><td>${esc(c.side)}</td><td>${esc(c.port)}</td><td>${esc(c.other)}</td><td>${esc(c.otherPort)}</td><td>${esc(c.purpose)}</td></tr>`).join('')}</table>`);
  }
  if (usage.steps.length) {
    parts.push(`<h3>Scenario steps</h3><ul>${usage.steps.map((s) => `<li><b>${esc(s.scenario)}.${esc(s.step)}</b> ${s.acts ? '' : '(target) '}${esc(s.action)}${s.uses ? ` <i>runs ${esc(s.uses)}</i>` : ''}</li>`).join('')}</ul>`);
  }
  if (usage.controls.length) {
    parts.push(`<h3>Controls enforced here</h3><ul>${usage.controls.map((c) => `<li><b>${esc(c.id)}</b> ${esc(c.description)}</li>`).join('')}</ul>`);
  }
  if (!parts.length) parts.push('<p>Named in the Building Blocks table; no connection, step or control touches it.</p>');
  return `<section class="usage"><h2>In ${esc(patternId)}</h2>${parts.join('\n')}</section>`;
}

// One page for a building block: its Summary, then its use in the pattern being decided.
export function summaryPageHtml({id, title, version, status, kind = 'Building block summary', summary, usage, patternId, link}) {
  const meta = [version && `v${version}`, status].filter(Boolean).join(' | ');
  const body = `${summary ? marked.parse(summary) : '<p><i>This building block has no Summary section yet.</i></p>'}
${usage ? usageHtml(usage, patternId) : ''}`;
  return page({kind, id, title, meta, body, link});
}

// One page for a participating pattern that is already approved: what it is, its boundary,
// what it holds, and what the composing pattern runs of it.
export function patternSummaryHtml({id, markdown, version, status, entry, patternId, link}) {
  const p = readPattern(markdown);
  const fm = p.frontmatter;
  const context = sectionWithin(markdown, ['Summary', 'Context', 'Intent']);
  const first = context ? (context.body.split(/\n\s*\n/).map((x) => x.trim()).find((x) => x && !x.startsWith('|') && !x.startsWith('#')) || '') : '';
  const used = (entry?.scenarios || []).map((key) => p.scenarios.find((s) => s.key === key)).filter(Boolean);
  const body = `${marked.parse(String(fm.description || first))}
<h2>Building blocks</h2><ul>${p.blocks.map((b) => `<li>${esc(b.text)}</li>`).join('')}</ul>
${used.length ? `<h2>Scenarios run by ${esc(patternId)}</h2><ul>${used.map((s) => `<li><b>${esc(s.key)}</b> ${esc(s.name)} (${s.steps.length} steps)</li>`).join('')}</ul>` : ''}
${p.controls.length ? `<h2>Controls it supplies</h2><ul>${p.controls.map((c) => `<li><b>${esc(c.id)}</b> ${esc(c.description)}</li>`).join('')}</ul>` : ''}
${entry ? `<section class="usage"><h2>In ${esc(patternId)}</h2><p>${esc(entry.aggregation === 'composite' ? 'Deployed by' : 'Shared with')} ${esc(patternId)}${entry.role ? `: ${esc(entry.role)}` : ''}. Run at ${entry.steps.map((s) => `${esc(s.scenario)}.${esc(s.step)}`).join(', ')}.</p></section>` : ''}`;
  const meta = [version && `v${version}`, status, 'approved: its building blocks are not repeated'].filter(Boolean).join(' | ');
  return page({kind: 'Participating pattern summary', id, title: fm.title || id, meta, body, link});
}

// Every building block's Summary in one flowing section, for a pack or report: each block
// under its id and name, with its version and status, its role in the pattern on one line,
// its Summary as written, and a link to its full document. `entries` is
// [{id, title, version, status, summary, role, link}]; a block with no Summary says so.
export function summariesHtml({patternId, entries}) {
  const blocks = entries.map((e) => {
    const meta = [e.version && `v${e.version}`, e.status].filter(Boolean).join(' | ');
    const name = String(e.title || e.id).startsWith(e.id) ? e.title : `${e.id} ${e.title || ''}`;
    return `<section class="bb">
<h2>${esc(name)}</h2>
<div class="meta">${esc(meta)}</div>
${e.role ? `<p class="role"><b>In ${esc(patternId)}.</b> ${esc(e.role)}</p>` : ''}
${e.summary ? marked.parse(e.summary) : '<p><i>This building block has no Summary yet.</i></p>'}
${e.link ? `<p class="more">Full document: <a href="${esc(e.link)}">${esc(e.link)}</a></p>` : ''}
</section>`;
  }).join('\n');
  return `<!doctype html><html><head><meta charset="utf-8"><title>${esc(patternId)} building block summaries</title>
<style>${SUMMARY_CSS}
  .bb { break-inside: avoid; border-top: 1px solid #D1D1D5; padding-top: 8px; margin-top: 10px; }
  .bb h2 { margin: 0; font-size: 13px; } .bb .meta { color: #5E6B7F; font-size: 9px; }
  .role { color: #33404F; } .more { margin-top: 4px; }
</style></head><body>
<header><div class="kind">Building block summaries</div><h1>${esc(patternId)}: what each building block is</h1>
<div class="meta">From each building block's own Summary</div></header>
${blocks}
</body></html>`;
}

// A building block's role in a pattern, from its Building Blocks row: the role column alone.
export function roleOf(pattern, id) {
  const p = typeof pattern === 'string' ? readPattern(pattern) : pattern;
  const row = p.blocks.find((b) => b.id === id);
  if (!row) return '';
  const key = Object.keys(row.row).find((k) => /^role\b/i.test(k));
  return key ? cellText(row.row[key]) : '';
}
