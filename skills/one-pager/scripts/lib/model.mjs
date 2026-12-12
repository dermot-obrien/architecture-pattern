// SPDX-License-Identifier: Apache-2.0
// What goes on a one-pager, picked from one document and its components diagram. Every item
// records the section it came from, so `plan` can show exactly what was taken and what was not.

import fs from 'node:fs';
import path from 'node:path';
import {blocks, deckTag, firstTable, headings, idsIn, section, sentences, stripComments, titleAndLead} from './document.mjs';

const get = (obj, dotted) => dotted.split('.').reduce((o, k) => (o == null ? undefined : o[k]), obj);
const list = (v) => (v == null ? [] : Array.isArray(v) ? v : [v]);

// Default profiles merged with a bound file: kinds by name, other keys replaced.
export function loadProfiles(defaultsFile, boundFile) {
  const base = JSON.parse(fs.readFileSync(defaultsFile, 'utf8'));
  if (!boundFile) return base;
  const over = JSON.parse(fs.readFileSync(boundFile, 'utf8'));
  return {...base, ...over, kinds: {...base.kinds, ...(over.kinds || {})}};
}

function idOf(title, dir) {
  const m = /^((?:[A-Z][A-Za-z0-9]{1,5}:)?[A-Z]{2,4}-\d{3,4}(?:\.\d+)?)\b/.exec(title || '') || /^([A-Z]{2,4}-\d{3,4})/.exec(path.basename(dir));
  return m ? m[1] : path.basename(dir);
}

export function kindOf(data, id, profiles) {
  for (const [name, kind] of Object.entries(profiles.kinds)) {
    const fm = kind.match?.frontmatter || {};
    if (Object.keys(fm).length && Object.entries(fm).every(([k, v]) => String(get(data, k) ?? '').toUpperCase() === String(v).toUpperCase())) return name;
  }
  for (const [name, kind] of Object.entries(profiles.kinds)) {
    if (kind.match?.id && new RegExp(kind.match.id).test(id)) return name;
  }
  return null;
}

function column(header, spec) {
  if (typeof spec.header === 'number') return spec.header;
  const lower = header.map((h) => h.toLowerCase());
  for (const name of list(spec.header)) {
    const i = lower.indexOf(name.toLowerCase());
    if (i >= 0) return i;
  }
  return -1;
}

// A cell cut to its first clause (`until`: one delimiter or several, the earliest wins) and to at
// most `words` words. Cutting only ever shortens what the document says.
export function cut(cell, until, words) {
  let out = cell;
  const cuts = list(until).map((d) => out.indexOf(d)).filter((i) => i > 0);
  if (cuts.length) out = out.slice(0, Math.min(...cuts)).trim();
  if (words) {
    const w = out.split(/\s+/);
    if (w.length > words) out = `${w.slice(0, words).join(' ').replace(/[,;:.]$/, '')}…`;
  }
  return out;
}

// One panel: rows of cells from a section's table, a section's sub-headings, or a front matter list.
function panel(spec, body, data, source) {
  const where = spec.frontmatter ? `front matter ${spec.frontmatter}` : `## ${list(spec.section)[0]}`;
  if (spec.frontmatter) {
    const items = list(get(data, spec.frontmatter));
    if (!items.length) return {missing: where};
    const fields = spec.fields || [];
    const rows = items.map((it) => (typeof it === 'object' ? fields.map((f) => String(it[f] ?? '')) : [String(it)]));
    return {title: spec.title, headers: spec.headers || fields, rows, max: spec.max, layout: spec.layout, from: where};
  }
  const sec = section(body, spec.section);
  if (!sec) return {missing: where};
  if (spec.headings) {
    const level = sec.heading.level + 1;
    const rows = headings(sec.text).filter((h) => h.level === level).map((h) => [h.text]);
    if (!rows.length) return {missing: `${where} sub-headings`};
    return {title: spec.title, headers: null, rows, max: spec.max, layout: spec.layout, from: `${source.file} ${where}`};
  }
  const table = firstTable(sec.text);
  if (!table) return {missing: `${where} table`};
  const cols = (spec.columns || [{header: 0}]).map((c) => ({...c, index: column(table.header, c)})).filter((c) => c.index >= 0);
  if (!cols.length) return {missing: `${where} columns ${(spec.columns || []).map((c) => list(c.header)[0]).join(', ')}`};
  return {
    title: spec.title,
    headers: cols.map((c) => c.label || table.header[c.index]),
    rows: table.rows.map((r) => cols.map((c) => cut(r[c.index] ?? '', c.until, c.words))),
    max: spec.max,
    layout: spec.layout,
    from: `${source.file} ${where}`,
  };
}

function stat(spec, body) {
  const sec = section(body, spec.section);
  if (!sec) return null;
  if (spec.count === 'headings') {
    const n = headings(sec.text).filter((h) => h.level === sec.heading.level + 1).length;
    return n ? {label: spec.label, value: n} : null;
  }
  const t = firstTable(sec.text);
  return t?.rows.length ? {label: spec.label, value: t.rows.length} : null;
}

// The diagram the one-pager is centred on: the document's own choice, else the exported view of
// its declared model, else components.svg, else the first image in its Internals (or Composition) section.
function diagramOf(dir, data, body) {
  const candidates = [];
  if (data.one_pager?.diagram) candidates.push(data.one_pager.diagram);
  if (data.model?.diagram) candidates.push(String(data.model.diagram).replace(/\.drawio$/i, '.svg'));
  candidates.push('components.svg');
  const comp = section(body, ['Internals', 'Composition', 'Building Blocks', 'Components']);
  const img = comp && /!\[[^\]]*\]\(([^)\s]+)\)/.exec(comp.text);
  if (img && !/^https?:/.test(img[1])) candidates.push(decodeURIComponent(img[1]));
  for (const c of candidates) {
    const file = path.resolve(dir, c);
    if (fs.existsSync(file)) return {file, name: path.relative(dir, file).split(path.sep).join('/')};
  }
  return {file: null, name: candidates[0], missing: true};
}

// Everything a one-pager shows, from `file` (an index.md) and the workspace's profiles.
export function buildModel(file, {matter, profiles, root, linkBase = null}) {
  const raw = fs.readFileSync(file, 'utf8');
  const {data, content: body} = matter(raw);
  const dir = path.dirname(file);
  const rel = path.relative(root, file).split(path.sep).join('/');
  const source = {file: path.basename(file)};
  const op = data.one_pager || {};
  const warnings = [];

  const {title: h1, lead} = titleAndLead(body);
  const fullTitle = data.title || h1 || path.basename(dir);
  const id = idOf(fullTitle, dir);
  const name = fullTitle.startsWith(id) ? fullTitle.slice(id.length).replace(/^[\s:–-]+/, '') : fullTitle;
  const kindName = op.kind || kindOf(data, id, profiles);
  if (!kindName) throw new Error(`${rel}: not a kind the one-pager profiles know (${Object.keys(profiles.kinds).join(', ')}); set one_pager.kind`);
  const kind = profiles.kinds[kindName];
  const series = /^(?:[A-Z][A-Za-z0-9]{1,5}:)?([A-Z]{2,4})-/.exec(id)?.[1];
  const label = kind.labels?.[series] || kind.label;

  const summary = section(body, ['Summary']);
  const {paragraphs, bullets} = summary ? blocks(summary.text) : {paragraphs: [], bullets: []};
  if (!summary) warnings.push('no ## Summary: the overview falls back to the lead paragraph and there are no points of note');
  const overviewSource = paragraphs[0] || lead || data.description || '';
  const overview = sentences(overviewSource, op.overview_sentences ?? profiles.overviewSentences);
  const pick = list(op.points);
  const points = pick.length
    ? pick.map((n) => { if (!bullets[n - 1]) warnings.push(`one_pager.points: Summary has no point ${n}`); return bullets[n - 1]; }).filter(Boolean)
    : bullets.slice(0, profiles.points);
  if (!pick.length && bullets.length > profiles.points) warnings.push(`Summary has ${bullets.length} points; the first ${profiles.points} are shown (one_pager.points picks others)`);

  const tagline = op.tagline || deckTag(body, 'cover', 'subtitle') || data.description || null;

  const skip = new Set((profiles.skipSections || []).map((s) => s.toLowerCase()));
  const searchable = stripComments(body).split(/^(?=##\s)/m)
    .filter((chunk) => { const h = /^##\s+(.+)/.exec(chunk); return !h || !skip.has(h[1].replace(/^\d+(\.\d+)*\.?\s+/, '').trim().toLowerCase()); }).join('');

  const hide = new Set(list(op.hide).map((h) => h.toLowerCase()));
  const panelSpecs = op.panels ? op.panels : kind.panels;
  const panels = [];
  for (const spec of panelSpecs) {
    if (hide.has(spec.title.toLowerCase()) || list(spec.section).some((s) => hide.has(String(s).toLowerCase()))) continue;
    const p = panel(spec, body, data, source);
    if (p.missing) warnings.push(`${spec.title} panel skipped: no ${p.missing}`);
    else panels.push(p);
  }

  const stats = (kind.stats || []).map((s) => stat(s, body)).filter(Boolean);

  const chips = [];
  for (const spec of profiles.chips || []) {
    if (hide.has(spec.label.toLowerCase())) continue;
    let ids = [];
    if (spec.section) {
      const t = section(body, spec.section);
      const table = t && firstTable(t.text);
      ids = table ? table.rows.map((r) => r[spec.column ?? 0]).filter(Boolean) : [];
    } else if (spec.pattern) {
      ids = idsIn(searchable, spec.pattern).sort();
    }
    if (ids.length) chips.push({label: spec.label, ids, class: spec.class || null});
  }
  const related = [];
  for (const key of kind.related || []) {
    for (const v of list(get(data, key))) {
      const ref = typeof v === 'object' && v ? v.abb || v.id || v.ra || null : v;
      if (ref && !related.includes(String(ref)) && String(ref) !== id) related.push(String(ref));
    }
  }
  if (related.length && !hide.has('related')) chips.push({label: 'Related', ids: related});

  const diagram = diagramOf(dir, data, body);
  if (diagram.missing) warnings.push(`no diagram: ${diagram.name} is not exported (model render, or export it from draw.io and model stamp)`);

  const bb = data.building_block || {};
  const ra = data.reference_architecture || {};
  const maturity = [bb.current_maturity || ra.current_maturity, bb.target_maturity || ra.target_maturity].filter(Boolean);
  const meta = [
    ['Status', data.status],
    ['Version', data.version],
    bb.category ? ['Category', bb.category] : data.pattern_scope ? ['Scope', data.pattern_scope] : ['Category', path.basename(path.dirname(dir))],
    ['Lifecycle', bb.lifecycle_stage || ra.lifecycle_stage],
    ['Maturity', maturity.length === 2 ? `${maturity[0]} → ${maturity[1]}` : maturity[0]],
    ['Updated', data.last_modified instanceof Date ? data.last_modified.toISOString().slice(0, 10) : data.last_modified],
    ['Author', data.author],
  ].filter(([, v]) => v);
  // Extra facts a workspace adds from front matter (profiles.meta), placed after Status.
  for (const [i, extra] of (profiles.meta || []).entries()) {
    const value = get(data, extra.frontmatter) ?? extra.default;
    if (value === undefined || value === null || value === '') continue;
    meta.splice(Math.min(1 + i, meta.length), 0, [extra.label, String(extra.format || '{value}').replace('{value}', String(value))]);
  }

  const dirRel = path.relative(root, dir).split(path.sep).join('/');
  return {
    id, name, kind: kindName, label, badge: series || kind.badge, colour: kind.colour,
    tagline, lead, overview, points, panels, stats, chips, diagram, meta,
    provenance: data.provenance || null,
    source: rel, folder: dirRel, link: linkBase ? `${linkBase.replace(/\/?$/, '/')}${dirRel}/` : null,
    slug: path.basename(dir).toLowerCase(), version: data.version ? String(data.version) : null,
    warnings,
  };
}
