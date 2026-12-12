// SPDX-License-Identifier: Apache-2.0
// Reading a building block or pattern document: its sections, tables, Summary and deck tags.
// Nothing here writes prose; every function returns text the document already holds.

// A heading's text without a leading section number ("## 1  Summary" is Summary) or trailing #s.
export function headingText(raw) {
  return raw.replace(/\s+#+\s*$/, '').replace(/^\d+(\.\d+)*\.?\s+/, '').trim();
}

// Every heading outside fenced code: level, text and the line it is on.
export function headings(body) {
  const out = [];
  let fence = null;
  body.split(/\r?\n/).forEach((line, i) => {
    const f = /^\s*(```|~~~)/.exec(line);
    if (f) { fence = fence === f[1] ? null : fence || f[1]; return; }
    if (fence) return;
    const h = /^(#{1,6})\s+(.+?)\s*$/.exec(line);
    if (h) out.push({level: h[1].length, text: headingText(h[2]), line: i});
  });
  return out;
}

const norm = (s) => s.toLowerCase().replace(/[^a-z0-9]+/g, ' ').trim();

// The body of the first section titled by one of `names`, to the next heading of the same or a
// higher level. A level-2 heading wins over a deeper one of the same name.
export function section(body, names) {
  const wanted = (Array.isArray(names) ? names : [names]).map(norm);
  const hs = headings(body);
  const hit = [...hs].sort((a, b) => (a.level === 2 ? 0 : 1) - (b.level === 2 ? 0 : 1) || a.line - b.line)
    .find((h) => wanted.includes(norm(h.text)));
  if (!hit) return null;
  const end = hs.find((h) => h.line > hit.line && h.level <= hit.level);
  const lines = body.split(/\r?\n/);
  return {heading: hit, text: lines.slice(hit.line + 1, end ? end.line : lines.length).join('\n')};
}

export const stripComments = (text) => text.replace(/<!--[\s\S]*?-->/g, '');

// Text with deck:skip regions removed, as a deck would show it.
export const stripSkipped = (text) => text.replace(/<!--\s*deck:skip\s*-->[\s\S]*?<!--\s*\/deck:skip\s*-->/g, '');

function cells(line) {
  const inner = line.trim().replace(/^\|/, '').replace(/\|$/, '');
  const out = [];
  let cur = '';
  let code = false;
  for (let i = 0; i < inner.length; i += 1) {
    const c = inner[i];
    if (c === '\\' && inner[i + 1] === '|') { cur += '|'; i += 1; continue; }
    if (c === '`') code = !code;
    if (c === '|' && !code) { out.push(cur.trim()); cur = ''; continue; }
    cur += c;
  }
  out.push(cur.trim());
  return out;
}

// The first GFM table in `text`, as its header and rows of cells.
export function firstTable(text) {
  const lines = stripComments(text).split(/\r?\n/);
  for (let i = 0; i + 1 < lines.length; i += 1) {
    if (!lines[i].trim().startsWith('|') || !/^\s*\|?\s*:?-{2,}/.test(lines[i + 1])) continue;
    const header = cells(lines[i]);
    const rows = [];
    for (let j = i + 2; j < lines.length && lines[j].trim().startsWith('|'); j += 1) rows.push(cells(lines[j]));
    return {header, rows};
  }
  return null;
}

// Paragraphs and top-level bullets of a section, in document order, as a deck would show them.
// A bullet's continuation lines are joined to it.
export function blocks(text) {
  const paragraphs = [];
  const bullets = [];
  let para = [];
  let bullet = null;
  const flush = () => {
    if (para.length) paragraphs.push(para.join(' ').trim());
    if (bullet !== null) bullets.push(bullet.trim());
    para = [];
    bullet = null;
  };
  for (const raw of stripComments(stripSkipped(text)).split(/\r?\n/)) {
    const line = raw.trimEnd();
    if (!line.trim()) { flush(); continue; }
    const b = /^[-*]\s+(.*)$/.exec(line);
    if (b) { flush(); bullet = b[1]; continue; }
    if (bullet !== null && /^\s+\S/.test(line)) { bullet += ` ${line.trim()}`; continue; }
    if (/^\s*(\||#|!\[|<|```)/.test(line)) { flush(); continue; }
    if (bullet !== null) flush();
    para.push(line.trim());
  }
  flush();
  return {paragraphs, bullets};
}

// The first `n` sentences of a paragraph, cut from the original text. A full stop inside inline
// code or a link does not end a sentence.
export function sentences(text, n) {
  if (!n || n < 1) return text;
  const masked = text.replace(/`[^`]*`|\[[^\]]*\]\([^)]*\)/g, (m) => '_'.repeat(m.length));
  const ends = [...masked.matchAll(/[.!?](?=\s+[A-Z0-9(\[`*_])/g)].map((m) => m.index + 1);
  return ends.length >= n ? text.slice(0, ends[n - 1]) : text;
}

// The value of an attribute on the first deck tag of a kind: deckTag(body, 'cover', 'subtitle').
export function deckTag(body, tag, attr) {
  const m = new RegExp(`<!--\\s*deck:${tag}\\b([^>]*)-->`).exec(body);
  if (!m) return null;
  const a = new RegExp(`\\b${attr}="([^"]*)"`).exec(m[1]);
  return a ? a[1] : null;
}

// The H1 and the first paragraph after it, before any other heading.
export function titleAndLead(body) {
  const hs = headings(body);
  const h1 = hs.find((h) => h.level === 1);
  if (!h1) return {title: null, lead: null};
  const next = hs.find((h) => h.line > h1.line);
  const lines = body.split(/\r?\n/);
  const {paragraphs} = blocks(lines.slice(h1.line + 1, next ? next.line : lines.length).join('\n'));
  return {title: h1.text, lead: paragraphs[0] || null};
}

// Every identifier matching `pattern` in the text, in first-seen order.
export function idsIn(text, pattern) {
  const seen = [];
  for (const m of text.matchAll(new RegExp(pattern, 'g'))) if (!seen.includes(m[0])) seen.push(m[0]);
  return seen;
}
