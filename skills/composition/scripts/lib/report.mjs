// SPDX-License-Identifier: Apache-2.0
// A composition as text: an indented tree for the terminal, and a Markdown bill of architecture
// that a decision pack or a page can carry.

const short = (h) => (h ? h.slice(0, 12) : '');
const esc = (s) => String(s ?? '').replace(/\|/g, '\\|');

export function tree(composition) {
  const {root, nodes} = composition;
  const lines = [];
  const seen = new Set();
  const label = (n) => {
    if (n.mode === 'external') return `${n.id} (another catalogue)`;
    if (n.mode === 'unresolved') return `${n.id} (NO PAGE)`;
    const mode = n.mode === 'expanded' ? '' : ` [${n.mode}]`;
    return `${n.id} v${n.version ?? '?'} ${n.status ?? 'no status'}${n.review_state ? `/${n.review_state}` : ''}${mode}  ${n.title}  #${short(n.digest)}`;
  };
  const walk = (n, depth, rel) => {
    const pad = '  '.repeat(depth);
    const again = seen.has(n.id) && n.pins.length;
    lines.push(`${pad}${rel ? `${rel} ` : ''}${label(n)}${again ? '  (parts listed above)' : ''}`);
    if (again) return;
    seen.add(n.id);
    for (const p of n.pins) walk(nodes.get(p.id), depth + 1, p.rel);
  };
  walk(root, 0, '');
  return lines.join('\n');
}

// Who pins each node, so the bill can say why each part is there.
function parentsOf(nodes) {
  const out = new Map();
  for (const n of nodes.values()) {
    for (const p of n.pins) {
      if (!out.has(p.id)) out.set(p.id, []);
      out.get(p.id).push(`${n.id} ${p.rel}`);
    }
  }
  return out;
}

export function billMarkdown(composition, map, {lock} = {}) {
  const {root, nodes, readiness: r, warnings} = composition;
  const parents = parentsOf(nodes);
  const kinds = Object.keys(map.kinds);
  const out = [];
  out.push(`# ${root.id} composition: ${root.title}`, '');
  out.push(`**${r.verdict.label}.** Every part below is pinned by the git blob of each of its documents and by a digest of everything beneath it.`, '');
  out.push('| Field | Value |', '|---|---|');
  out.push(`| Artefact | ${root.id} v${root.version ?? '?'} (${root.kind}) |`);
  out.push(`| Forum | ${r.forum ?? 'not named'} |`);
  out.push(`| Composition digest | \`${root.digest}\` |`);
  out.push(`| Source commit | \`${composition.commit ?? 'unknown'}\`${composition.uncommitted.length ? ' (with uncommitted changes)' : ''} |`);
  if (lock) out.push(`| Locked | ${lock.locked_at} |`);
  out.push(`| Parts | ${nodes.size - 1} |`, '');
  const groups = [...nodes.values()].filter((n) => n !== root)
    .sort((a, b) => (kinds.indexOf(a.kind) - kinds.indexOf(b.kind)) || (a.id < b.id ? -1 : 1));
  let current = null;
  for (const n of groups) {
    const kind = n.kind || (n.mode === 'external' ? 'another catalogue' : 'unresolved');
    if (kind !== current) {
      current = kind;
      out.push('', `## ${map.kinds[kind]?.label || kind}`, '');
      out.push('| Id | Title | Version | Status | AI review | Pinned as | Blob | Digest | Part of |', '|---|---|---|---|---|---|---|---|---|');
    }
    const blob = n.documents?.length ? n.documents.map((d) => `\`${d.blob.slice(0, 10)}\``).join(' ') : '';
    out.push(`| ${n.id} | ${esc(n.title ?? '')} | ${n.version ?? ''} | ${n.status ?? ''} | ${n.review_state ?? ''} | ${n.mode} | ${blob} | \`${short(n.digest)}\` | ${esc((parents.get(n.id) || []).join('; '))} |`);
  }
  if (r.issues.length) out.push('', '## Readiness issues', '', ...r.issues.map((i) => `- ${i.text}`));
  if (warnings.length) out.push('', '## Warnings', '', ...warnings.map((w) => `- ${w}`));
  out.push('', '## Auditing this composition', '',
    'Recover any pinned document exactly as it was with `git cat-file -p <blob>`, and the commits that held it with `git log --all --find-object=<blob>`. ' +
    'A part pinned as `boundary` was already approved with a composition lock of its own; its digest is that lock\'s, and its parts are listed there. ' +
    'A part pinned as `reference` is relied on through an interface; it is pinned by its own documents, not by its parts.', '');
  return out.join('\n');
}
