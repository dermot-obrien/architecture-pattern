// SPDX-License-Identifier: Apache-2.0
// The composition of one artefact: every artefact it is built from, at every level, each pinned
// by the git blob of each of its documents and by a digest of everything beneath it.
//
//   catalogue(root, map)        every artefact the map's kinds identify, by id
//   compose(root, map, id)      the artefact's composition graph, digested, with its readiness
//   diff(lock, composition)     what changed since a lock was written

import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import {execFileSync} from 'node:child_process';
import {createRequire} from 'node:module';
import {columnCells, section} from './markdown.mjs';

export const LOCKFILE_VERSION = 1;
const INDEX_FILES = ['index.md', 'index.mdx', 'README.mdx', 'README.md'];
const SKIP_DIRS = new Set(['node_modules', 'dist', 'build', '__pycache__']);

const posix = (p) => p.split(path.sep).join('/');
export const sha256 = (...parts) => crypto.createHash('sha256').update(parts.join('\0')).digest('hex');

// gray-matter and csv-parse come from the workspace, as they do for the pattern skill: the skill
// carries no node_modules of its own. The working directory is tried after the workspace.
function workspaceRequire(root, name) {
  for (const base of [root, process.cwd()]) {
    try { return createRequire(path.join(base, 'package.json'))(name); } catch { /* next */ }
  }
  return null;
}

function frontMatterParser(root) {
  const matter = workspaceRequire(root, 'gray-matter');
  if (!matter) throw new Error('the composition skill needs gray-matter in the workspace: npm install gray-matter');
  return (text) => matter(text);
}

function csvParser(root) {
  const mod = workspaceRequire(root, 'csv-parse/sync');
  return mod ? (text) => mod.parse(text, {columns: true, skip_empty_lines: true, bom: true, relax_column_count: true}) : null;
}

const get = (obj, dotted) => String(dotted).split('.').reduce((o, k) => (o == null ? undefined : o[k]), obj);
const listOf = (value) => (value == null ? [] : Array.isArray(value) ? value : String(value).split(/[|;,]/))
  .map((v) => String(v).trim()).filter(Boolean);

export function kindsOf(map) {
  return Object.entries(map.kinds).map(([name, k], order) => ({
    name, order, ...k,
    folder: new RegExp(`^(${k.id})(?=-|$)`),
    exact: new RegExp(`^(?:${k.id})$`),
  }));
}

// A reference to a catalogued artefact at the start of a cell or value, with an optional
// namespace (OPS:ABB-123), once Markdown links, emphasis and code ticks are stripped.
export function referenceMatcher(map) {
  const ids = Object.values(map.kinds).map((k) => `(?:${k.id})`).join('|');
  const re = new RegExp(`^(?:([A-Za-z][A-Za-z0-9]{1,5}):)?(${ids})(?![0-9])`);
  return (text) => {
    const clean = String(text ?? '').replace(/^[\s[*_`(]+/, '');
    const m = re.exec(clean);
    if (!m) return null;
    const ns = m[1] && m[1].toUpperCase() !== String(map.namespace || '').toUpperCase() ? m[1].toUpperCase() : null;
    return {id: m[2], ns};
  };
}

// Every artefact under the map's roots: a folder holding an index document, identified by the
// id its folder name starts with, or by an id field in its front matter (a kind's id_fields).
export function catalogue(root, map) {
  const kinds = kindsOf(map);
  const parse = frontMatterParser(root);
  const exclude = (map.exclude || []).map((r) => new RegExp(r));
  const byFields = kinds.filter((k) => k.id_fields?.length);
  const entries = new Map();
  const warnings = [];
  const add = (entry) => {
    const prior = entries.get(entry.id);
    if (prior) { warnings.push(`${entry.id} has two pages, ${prior.source} and ${entry.source}; the first is used`); return; }
    entries.set(entry.id, entry);
  };
  const walk = (dir) => {
    let listing;
    try { listing = fs.readdirSync(dir, {withFileTypes: true}); } catch { return; }
    const rel = posix(path.relative(root, dir));
    if (exclude.some((r) => r.test(`${rel}/`))) return;
    const index = INDEX_FILES.find((f) => listing.some((d) => d.isFile() && d.name === f));
    if (index) {
      const source = `${rel}/${index}`;
      const name = path.basename(dir);
      const kind = kinds.find((k) => k.folder.test(name));
      if (kind) add({id: kind.folder.exec(name)[1], kind: kind.name, dir: rel, source});
      else if (byFields.length) {
        const fm = parse(fs.readFileSync(path.join(dir, index), 'utf8')).data || {};
        for (const k of byFields) {
          const value = k.id_fields.map((f) => get(fm, f)).find((v) => typeof v === 'string' && k.exact.test(v));
          if (value) { add({id: value, kind: k.name, dir: rel, source}); break; }
        }
      }
    }
    for (const d of listing) {
      if (d.isDirectory() && !d.name.startsWith('.') && !SKIP_DIRS.has(d.name)) walk(path.join(dir, d.name));
    }
  };
  for (const r of map.roots || ['.']) walk(path.resolve(root, r));
  return {entries, warnings, parse, kinds};
}

function git(root, args, input) {
  try {
    return execFileSync('git', args, {cwd: root, encoding: 'utf8', input, stdio: ['pipe', 'pipe', 'ignore'], maxBuffer: 64 * 1024 * 1024}).trim();
  } catch { return null; }
}

// The git blob id of each file, as git would store it (line-ending filters applied), so an
// auditor can recover exactly what was pinned with `git cat-file -p <blob>`. Without git, the
// blob id of the bytes on disk.
export function blobIds(root, files) {
  if (!files.length) return new Map();
  const out = git(root, ['hash-object', '--stdin-paths'], files.join('\n') + '\n');
  const ids = out ? out.split(/\r?\n/) : [];
  return new Map(files.map((f, i) => {
    if (ids[i] && /^[0-9a-f]{40,64}$/.test(ids[i])) return [f, ids[i]];
    const bytes = fs.readFileSync(path.join(root, f));
    return [f, crypto.createHash('sha1').update(`blob ${bytes.length}\0`).update(bytes).digest('hex')];
  }));
}

export function uncommitted(root, roots) {
  if (!headOf(root)) return new Set();
  const out = git(root, ['status', '--porcelain', '--untracked-files=all', '--', ...roots]);
  return new Set((out || '').split(/\r?\n/).filter(Boolean).map((l) => l.slice(3).replace(/^"|"$/g, '').split(' -> ').pop()));
}

// HEAD, once per workspace per run; null outside a repository.
const heads = new Map();
function headOf(root) {
  if (!heads.has(root)) heads.set(root, git(root, ['rev-parse', 'HEAD']));
  return heads.get(root);
}

const isApproved = (fm) => get(fm, 'governance.stage') === 'Approved' || get(fm, 'approval.status') === 'Approved';
const stageOf = (fm) => get(fm, 'governance.stage') || (isApproved(fm) ? 'Approved' : null);

// What one artefact names as its parts: each edge of its kind, read from its front matter, a
// table in one of its documents, the front matter of artefacts that name it, or a register.
function edgesOf(ctx, entry, fm, body) {
  const kind = ctx.map.kinds[entry.kind];
  const pins = [];
  const push = (spec, text) => {
    const ref = ctx.ref(text);
    if (!ref) return;
    const childKind = ctx.cat.kinds.find((k) => k.exact.test(ref.id));
    if (spec.kinds && !spec.kinds.includes(childKind?.name)) return;
    const id = ref.ns ? `${ref.ns}:${ref.id}` : ref.id;
    if (id === entry.id || pins.some((p) => p.id === id && p.rel === spec.rel)) return;
    pins.push({rel: spec.rel, id, expand: spec.expand !== false, external: !!ref.ns});
  };
  for (const spec of kind.edges || []) {
    if (spec.frontmatter) {
      for (const v of listOf(get(fm, spec.frontmatter))) push(spec, v);
    } else if (spec.table) {
      const t = spec.table;
      const text = t.document ? ctx.document(entry, t.document) : body;
      const sec = text == null ? null : section(text, t.section);
      if (sec == null) {
        if (!t.optional) ctx.warnings.push(`${entry.id}: no "${[].concat(t.section).join('" or "')}" section${t.document ? ` in ${t.document}` : ''}`);
        continue;
      }
      for (const cell of columnCells(sec, t.column)) push(spec, cell);
    } else if (spec.referenced_by) {
      const {kind: by, frontmatter: field} = spec.referenced_by;
      for (const other of ctx.cat.entries.values()) {
        if (other.kind !== by) continue;
        if (listOf(get(ctx.frontMatter(other), field)).some((v) => ctx.ref(v)?.id === entry.id)) push(spec, other.id);
      }
    } else if (spec.registry) {
      const rows = ctx.register(spec.registry.file);
      const fill = (v) => String(v).replace('{id}', entry.id).replace('{folder}', path.posix.basename(entry.dir));
      for (const row of rows) {
        const matches = Object.entries(spec.registry.match || {}).every(([col, v]) => String(row[col] ?? '').trim() === fill(v));
        const contains = Object.entries(spec.registry.contains || {}).every(([col, v]) => listOf(row[col]).includes(fill(v)));
        if (matches && contains) push(spec, row[spec.registry.column]);
      }
    }
  }
  return pins;
}

// The composition of `id`: a graph of nodes, each one artefact. An artefact is `expanded` (its
// parts are walked), a `reference` (named only through an edge with expand: false, so pinned by
// its own documents alone), a `boundary` (approved with a lock of its own, so pinned by that
// lock's digest and not walked again), `external` (another catalogue's), or `unresolved`.
export function compose(root, map, id, {cat} = {}) {
  cat = cat || catalogue(root, map);
  const fmCache = new Map();
  const docCache = new Map();
  const regCache = new Map();
  const csv = csvParser(root);
  const ctx = {
    map, cat, warnings: [...cat.warnings], ref: referenceMatcher(map),
    frontMatter(entry) {
      if (!fmCache.has(entry.id)) {
        const parsed = cat.parse(fs.readFileSync(path.join(root, entry.source), 'utf8'));
        fmCache.set(entry.id, {data: parsed.data || {}, body: parsed.content});
      }
      return fmCache.get(entry.id).data;
    },
    document(entry, name) {
      const file = posix(path.join(entry.dir, name));
      if (!docCache.has(file)) docCache.set(file, fs.existsSync(path.join(root, file)) ? fs.readFileSync(path.join(root, file), 'utf8') : null);
      return docCache.get(file);
    },
    register(file) {
      if (!regCache.has(file)) {
        if (!csv) throw new Error('a registry edge needs csv-parse in the workspace');
        regCache.set(file, csv(fs.readFileSync(path.join(root, file), 'utf8')));
      }
      return regCache.get(file);
    },
  };
  const rootEntry = cat.entries.get(id);
  if (!rootEntry) throw new Error(`${id}: no page found under ${(map.roots || ['.']).join(', ')}`);

  const nodes = new Map();
  const queue = [{id, expand: true}];
  while (queue.length) {
    const {id: nid, expand} = queue.shift();
    let node = nodes.get(nid);
    if (node && (node.mode !== 'reference' || !expand)) continue;
    const entry = cat.entries.get(nid);
    if (!node) {
      if (/^[A-Z][A-Z0-9]{1,5}:/.test(nid)) { nodes.set(nid, {id: nid, mode: 'external', pins: []}); continue; }
      if (!entry) { nodes.set(nid, {id: nid, mode: 'unresolved', pins: []}); continue; }
      ctx.frontMatter(entry);
      const fm = fmCache.get(nid).data;
      const kind = map.kinds[entry.kind];
      const documents = [entry.source, ...(kind.documents || []).map((d) => posix(path.join(entry.dir, d)))]
        .filter((f, i, all) => all.indexOf(f) === i && fs.existsSync(path.join(root, f)));
      node = {
        id: nid, kind: entry.kind, title: String(fm.title || fm.sidebar_label || nid),
        version: fm.version == null ? null : String(fm.version), status: fm.status || null,
        review_state: get(fm, 'provenance.review_state') || null, stage: stageOf(fm),
        decision_pack: get(fm, 'approval.decision_pack') || null, documents, dir: entry.dir, pins: [], mode: 'reference',
      };
      nodes.set(nid, node);
      // An approved part that carries its own lock is pinned by that lock: its sign-off already
      // fixed everything beneath it, so it is not walked again.
      const lockPath = path.join(root, entry.dir, map.lock_file);
      if (nid !== id && isApproved(fm) && fs.existsSync(lockPath)) {
        const lock = JSON.parse(fs.readFileSync(lockPath, 'utf8'));
        Object.assign(node, {mode: 'boundary', lock: posix(path.relative(root, lockPath)), locked_digest: lock.root?.digest || null});
        continue;
      }
      if (nid !== id && isApproved(fm)) ctx.warnings.push(`${nid} is approved but has no ${map.lock_file}; it is pinned by its content`);
    }
    if (!expand) continue;
    node.mode = 'expanded';
    node.pins = edgesOf(ctx, entry, fmCache.get(nid).data, fmCache.get(nid).body);
    for (const p of node.pins) queue.push({id: p.id, expand: p.expand});
  }

  const docs = [...nodes.values()].flatMap((n) => n.documents || []);
  const blobs = blobIds(root, [...new Set(docs)]);
  const dirty = uncommitted(root, map.roots || ['.']);
  for (const n of nodes.values()) {
    if (!n.documents) continue;
    n.documents = n.documents.map((p) => ({path: p, blob: blobs.get(p), ...(dirty.has(p) ? {uncommitted: true} : {})}));
    n.content = sha256('content', n.id, ...n.documents.map((d) => d.blob));
  }
  // A node's digest covers its documents and, through its pins, every part beneath it, so a
  // change anywhere below changes every digest above it (a Merkle tree over the graph).
  const done = new Map();
  const active = new Set();
  const digest = (n) => {
    if (done.has(n.id)) return done.get(n.id);
    if (n.mode === 'external') return sha256('external', n.id);
    if (n.mode === 'unresolved') return sha256('unresolved', n.id);
    if (n.mode === 'boundary') return n.locked_digest || n.content;
    if (n.mode === 'reference') return n.content;
    if (active.has(n.id)) { ctx.warnings.push(`${n.id} is part of itself through a cycle; the cycle is pinned by content`); return n.content; }
    active.add(n.id);
    for (const p of n.pins) {
      const child = nodes.get(p.id);
      p.digest = p.expand ? digest(child) : (child.content || digest(child));
    }
    active.delete(n.id);
    const d = sha256('node', n.id, n.content, ...[...n.pins].sort(byPin).map((p) => `${p.rel}:${p.id}:${p.digest}`));
    done.set(n.id, d);
    return d;
  };
  for (const n of nodes.values()) n.digest = digest(n);
  for (const n of nodes.values()) {
    if (n.mode === 'boundary' && n.locked_digest) {
      const now = compose(root, map, n.id, {cat}).root.digest;
      if (now !== n.locked_digest) ctx.warnings.push(`${n.id} has changed since its sign-off (${n.lock}); its own check will say how`);
    }
  }
  const rootNode = nodes.get(id);
  const rootFm = fmCache.get(id).data;
  return {
    root: rootNode, nodes, warnings: ctx.warnings,
    readiness: readiness(map, rootNode, rootFm, nodes),
    uncommitted: docs.filter((d, i) => docs.indexOf(d) === i && dirty.has(d)),
    commit: headOf(root),
  };
}

const byPin = (a, b) => (a.rel + a.id < b.rel + b.id ? -1 : a.rel + a.id > b.rel + b.id ? 1 : 0);

// Whether the artefact can be signed off. Every part in this catalogue must be at the map's
// readiness status and, where AI was involved, review state; an approved part with its own lock
// is already signed off; another catalogue's part is decided there. The root must name its forum.
export function readiness(map, root, fm, nodes) {
  const rules = {status: 'Final', review_state: 'sme-validated', ...(map.readiness || {})};
  const issues = [];
  for (const n of nodes.values()) {
    if (n.mode === 'external' || n.mode === 'boundary') continue;
    if (n.mode === 'unresolved') { issues.push({id: n.id, text: `${n.id} is named but has no page`}); continue; }
    if (n.status === 'Retired') issues.push({id: n.id, text: `${n.id} is Retired`});
    else if (n.status !== rules.status) issues.push({id: n.id, text: `${n.id} is ${n.status || 'without a status'}; it must be ${rules.status}`});
    if (n.review_state && n.review_state !== rules.review_state) issues.push({id: n.id, text: `${n.id} AI review is ${n.review_state}; it must be ${rules.review_state}`});
  }
  const forum = get(fm, 'approval.authority') || map.kinds[root.kind]?.forum || null;
  if (get(fm, 'approval.required') !== true) issues.push({id: root.id, text: `${root.id} has no approval block requiring ${forum || 'forum'} approval`});
  const stage = root.stage;
  const endorsements = Array.isArray(get(fm, 'governance.endorsements'))
    ? get(fm, 'governance.endorsements').map((e) => ({
      role: e?.role || 'Enterprise Architect',
      by: e?.by || '',
      date: e?.date || '',
      outcome: e?.outcome || '',
    }))
    : [];
  const verdict = stage === 'Approved' ? {level: 'approved', label: `Approved by ${forum}`}
    : issues.length ? {level: 'not-ready', label: 'Not ready for sign-off'}
      : stage === 'Endorsed' ? {level: 'endorsed', label: `Endorsed: ready for ${forum}`}
        : {level: 'ready', label: 'Ready for endorsement'};
  return {forum, stage, endorsements, verdict, issues};
}

// What a lock records of each node: enough to audit (versions, states, blobs, digests) and to
// say later what changed, and nothing that varies between machines.
export function lockOf(composition, {generator, lockedAt = new Date().toISOString()} = {}) {
  const {root, nodes} = composition;
  const ordered = [...nodes.values()].sort((a, b) => (a.id < b.id ? -1 : 1));
  return {
    lockfile: LOCKFILE_VERSION,
    generator,
    root: {id: root.id, kind: root.kind, title: root.title, version: root.version, digest: root.digest},
    locked_at: lockedAt,
    commit: composition.commit,
    uncommitted: composition.uncommitted,
    readiness: composition.readiness,
    warnings: composition.warnings,
    nodes: Object.fromEntries(ordered.map((n) => [n.id, Object.fromEntries(Object.entries({
      kind: n.kind, title: n.title, version: n.version, status: n.status, review_state: n.review_state,
      stage: n.stage, decision_pack: n.decision_pack, mode: n.mode,
      documents: n.documents?.map(({path: p, blob}) => ({path: p, blob})),
      content: n.content, digest: n.digest, lock: n.lock,
      pins: n.pins.length ? [...n.pins].sort(byPin).map(({rel, id, digest, expand}) => ({rel, id, digest, ...(expand ? {} : {expand: false})})) : undefined,
    }).filter(([, v]) => v !== undefined && v !== null))])),
  };
}

// What changed between a lock and the composition now, node by node.
export function diff(lock, composition) {
  const now = lockOf(composition, {lockedAt: lock.locked_at}).nodes;
  const then = lock.nodes || {};
  const changes = [];
  for (const id of [...new Set([...Object.keys(then), ...Object.keys(now)])].sort()) {
    const a = then[id];
    const b = now[id];
    if (!b) { changes.push({id, change: 'removed', text: `${id} is no longer part of ${lock.root.id}`}); continue; }
    if (!a) { changes.push({id, change: 'added', text: `${id} is now part of ${lock.root.id}`}); continue; }
    if (a.content !== b.content) {
      const unversioned = a.version === b.version;
      changes.push({id, change: 'changed', unversioned,
        text: `${id} changed${unversioned ? ` without a version change (still ${a.version ?? 'unversioned'})` : ` from ${a.version} to ${b.version}`}`});
    }
    for (const field of ['status', 'review_state', 'stage', 'mode']) {
      if ((a[field] ?? null) !== (b[field] ?? null)) changes.push({id, change: field, text: `${id} ${field} ${a[field] ?? 'none'} -> ${b[field] ?? 'none'}`});
    }
    const pins = (n) => new Set((n.pins || []).map((p) => `${p.rel} ${p.id}`));
    const [pa, pb] = [pins(a), pins(b)];
    const gone = [...pa].filter((p) => !pb.has(p));
    const added = [...pb].filter((p) => !pa.has(p));
    if (gone.length || added.length) {
      changes.push({id, change: 'repinned', text: `${id} pins ${[...added.map((p) => `+${p}`), ...gone.map((p) => `-${p}`)].join(', ')}`});
    }
  }
  return {current: lock.root.digest === composition.root.digest, changes};
}
