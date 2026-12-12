// SPDX-License-Identifier: Apache-2.0
// The one-pager as one self-contained HTML page on a 1920x1080 canvas: the components diagram in
// the middle, the document's Summary beside it, its key tables below, and its controls,
// decisions and relations along the foot. Brand-free; colours come from the bound deck theme's
// custom properties, so a one-pager matches the repository's decks.

import fs from 'node:fs';

export const esc = (s) => String(s ?? '').replace(/[&<>"]/g, (c) => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));

const ID = /\b(?:[A-Z][A-Za-z0-9]{1,5}:)?(?:ABB|SBB|RA|AP|SA|ADR|CDN|CAP|CA|LC|PRN|C)-\d{2,4}(?:\.\d+)?\b/g;

// Inline Markdown as HTML: links into the repository become plain text (they would not resolve
// from a printed page), web links stay, and identifiers are set as identifiers.
export function inline(md, marked) {
  const text = String(md ?? '').replace(/(?<!!)\[([^\]]+)\]\((?!https?:)[^)]*\)/g, '$1');
  const html = marked.parseInline(text);
  return html.split(/(<[^>]+>)/).map((part, i) => (i % 2 ? part : part.replace(ID, (m) => `<span class="id">${m}</span>`))).join('');
}

const BASE_CSS = `
:root { --font-body: "Segoe UI", Arial, sans-serif; --font-mono: Consolas, monospace; --slide-bg: #F7F8FA; --slide-fg: #1F2A3D;
  --body: #33404F; --heading: #1F2A3D; --rule: #D5DAE1; --row-alt: #F2F4F7; --accent: #4A90D9; --accent-deep: #2B5C8F;
  --accent-wash: #E6EEF8; --cover-bg: #1F2A3D; --cover-fg: #fff; --cover-accent: #9CC3EE; --cover-muted: rgba(255,255,255,.7); }
`;

const LAYOUT_CSS = `
@page { size: 1920px 1080px; margin: 0; }
* { box-sizing: border-box; }
html, body { margin: 0; padding: 0; }
body { width: 1920px; height: 1080px; overflow: hidden; background: var(--slide-bg); color: var(--body); font-family: var(--font-body);
  -webkit-print-color-adjust: exact; print-color-adjust: exact; }
.page { width: 1920px; height: 1080px; display: grid; grid-template-rows: 156px 1fr auto 40px; }
header { background: var(--cover-bg); color: var(--cover-fg); display: grid; grid-template-columns: 1fr auto; gap: 40px; align-items: center; padding: 0 48px; border-bottom: 6px solid var(--kind); }
.ident { display: flex; align-items: center; gap: 16px; font-size: 22px; color: var(--cover-muted); }
.badge { background: var(--kind); color: #fff; font-weight: 700; font-size: 18px; letter-spacing: .08em; border-radius: 6px; padding: 3px 12px; }
.ident .code { font-family: var(--font-mono); color: var(--cover-fg); font-size: 22px; }
h1 { margin: 4px 0 0; font-size: 50px; line-height: 1.05; color: var(--cover-fg); font-weight: 700; }
.tagline { margin-top: 6px; font-size: 23px; color: var(--cover-accent); }
.meta { display: grid; grid-template-columns: repeat(4, auto); gap: 8px 26px; font-size: 16px; text-align: left; }
.meta dt { color: var(--cover-muted); font-size: 13px; text-transform: uppercase; letter-spacing: .06em; }
.meta dd { margin: 0; color: var(--cover-fg); font-weight: 600; white-space: nowrap; }
.meta div { display: flex; flex-direction: column; }
.prov { grid-column: 1 / -1; font-size: 14px; color: #FFD9A8; }
main { display: grid; grid-template-columns: 1.72fr 1fr; gap: 26px; padding: 22px 48px 14px; min-height: 0; }
.left, .right { display: flex; flex-direction: column; gap: 16px; min-height: 0; }
.card { background: #fff; border: 1px solid var(--rule); border-radius: 8px; padding: 14px 18px; min-height: 0; overflow: hidden; }
.card h2 { margin: 0 0 8px; font-size: 15px; text-transform: uppercase; letter-spacing: .08em; color: var(--kind); }
.diagram { flex: 1 1 0; display: flex; flex-direction: column; padding: 10px 14px; }
.diagram .frame { flex: 1 1 0; min-height: 0; display: flex; align-items: center; justify-content: center; }
.diagram img { max-width: 100%; max-height: 100%; object-fit: contain; }
.diagram .missing { color: var(--body); font-style: italic; font-size: 20px; }
.diagram .caption { font-size: 13px; color: #6B7280; margin-top: 4px; }
.panels { flex: 0 0 var(--panels-h, 300px); display: grid; grid-template-columns: var(--panel-cols); gap: 16px; min-height: 0; }
.panels .card { display: flex; flex-direction: column; }
.fit { flex: 1 1 0; min-height: 0; overflow: hidden; font-size: 15px; }
table { border-collapse: collapse; width: 100%; font-size: 1em; }
th { text-align: left; font-size: .82em; color: #6B7280; font-weight: 600; border-bottom: 1px solid var(--rule); padding: 2px 6px 3px; }
td { padding: 3px 6px; vertical-align: top; border-bottom: 1px solid var(--row-alt); line-height: 1.3; }
td:first-child { white-space: nowrap; }
.more { display: none; font-size: .85em; color: #6B7280; font-style: italic; margin-top: 4px; }
.overview { flex: 0 1 auto; max-height: 330px; }
.overview .fit { font-size: 20px; line-height: 1.42; color: var(--slide-fg); max-height: 270px; }
.overview p { margin: 0; }
.points { flex: 1 1 0; display: flex; flex-direction: column; }
.points .fit { font-size: 18px; line-height: 1.38; }
.points ul { margin: 0; padding-left: 1.1em; }
.points li { margin: 0 0 .45em; }
.points li::marker { color: var(--kind); }
.stats { flex: 0 0 auto; display: grid; grid-template-columns: repeat(var(--stat-n), 1fr); gap: 12px; }
.stat { background: #fff; border: 1px solid var(--rule); border-top: 4px solid var(--kind); border-radius: 8px; padding: 8px 12px; text-align: center; }
.stat b { display: block; font-size: 34px; color: var(--slide-fg); line-height: 1.1; }
.stat span { font-size: 13px; text-transform: uppercase; letter-spacing: .06em; color: #6B7280; }
.foot { padding: 0 48px 10px; display: flex; gap: 14px; }
.foot .group { background: #fff; border: 1px solid var(--rule); border-radius: 8px; padding: 8px 12px; min-width: 0; flex: 1 1 auto; max-height: 108px; overflow: hidden; }
.foot .group h3 { margin: 0 0 5px; font-size: 12px; text-transform: uppercase; letter-spacing: .08em; color: #6B7280; }
.foot .group .fit { font-size: 14px; max-height: 76px; }
.chip { display: inline-block; font-family: var(--font-mono); background: var(--accent-wash); color: var(--slide-fg); border-radius: 4px; padding: 1px 7px; margin: 0 4px 4px 0; white-space: nowrap; font-size: .95em; }
.chip.more { display: none; background: none; font-family: var(--font-body); font-style: italic; }
.chip.risk { background: #DC2626; color: #fff; }
.id { font-family: var(--font-mono); font-size: .92em; color: var(--accent-deep, var(--kind)); white-space: nowrap; }
code { font-family: var(--font-mono); font-size: .88em; background: var(--row-alt); padding: 0 3px; border-radius: 3px; }
a { color: inherit; }
.footer { display: flex; justify-content: space-between; align-items: center; padding: 0 48px; font-size: 13px; color: #6B7280; border-top: 1px solid var(--rule); background: #fff; }
`;

// Shrink each box's type to at most `MIN` of its size, then drop trailing rows or chips and say
// how many. Leaves the report in window.__onePagerFit for the printer.
const FIT_SCRIPT = `
(function () {
  var MIN = 0.72, report = [];
  function over(el) { return el.scrollHeight > el.clientHeight + 1 || el.scrollWidth > el.clientWidth + 1; }
  document.querySelectorAll('[data-fit]').forEach(function (box) {
    var base = parseFloat(getComputedStyle(box).fontSize), size = base;
    while (over(box) && size > base * MIN) { size -= 0.5; box.style.fontSize = size + 'px'; }
    var items = Array.prototype.slice.call(box.querySelectorAll('[data-drop]')), hidden = 0, more = box.querySelector('[data-more]');
    while (over(box) && items.length) {
      items.pop().remove(); hidden += 1;
      if (more) { more.style.display = more.tagName === 'SPAN' ? 'inline-block' : 'block'; more.textContent = '+' + hidden + ' more in the document'; }
    }
    report.push({box: box.getAttribute('data-fit'), scale: Math.round(size / base * 100) / 100, hidden: hidden, overflow: over(box)});
  });
  window.__onePagerFit = report;
})();
`;

// A long table of short cells reads better as two tables side by side than shrunk to fit.
const twoUp = (p, rows) => p.layout === 'columns' || (p.layout !== 'single' && rows.length > 7
  && (p.headers?.length || 1) <= 2 && rows.every((r) => r.every((c) => c.length <= 40)));

const weight = (p) => {
  const cols = p.headers ? p.headers.length : 1;
  return (cols + (cols > 1 ? 0.5 : 0)) * (twoUp(p, p.rows.slice(0, p.max || p.rows.length)) ? 1.6 : 1);
};

function panelHtml(p, marked) {
  const head = p.headers ? `<tr>${p.headers.map((h) => `<th>${esc(h)}</th>`).join('')}</tr>` : '';
  const rows = p.rows.slice(0, p.max || p.rows.length);
  const cut = p.rows.length - rows.length;
  const tr = (r) => `<tr data-drop>${r.map((c) => `<td>${inline(c, marked)}</td>`).join('')}</tr>`;
  const half = Math.ceil(rows.length / 2);
  const tables = twoUp(p, rows)
    ? `<div style="display:grid;grid-template-columns:1fr 1fr;gap:18px"><table>${head}${rows.slice(0, half).map(tr).join('')}</table><table>${head}${rows.slice(half).map(tr).join('')}</table></div>`
    : `<table>${head}${rows.map(tr).join('')}</table>`;
  const more = `<div class="more" data-more${cut ? ' style="display:block"' : ''}>${cut ? `+${cut} more in the document` : ''}</div>`;
  return `<section class="card"><h2>${esc(p.title)} <span style="color:#9CA3AF;font-weight:400">(${p.rows.length})</span></h2>
    <div class="fit" data-fit="${esc(p.title)}">${tables}${more}</div></section>`;
}

const today = () => {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`;
};

export function renderHtml(m, {marked, themeCss = '', svgDataUri = null, generated = today()}) {
  const ai = m.provenance && ['ai-raw', 'curated-ai', 'curated_ai'].includes(m.provenance.review_state);
  const meta = m.meta.map(([k, v]) => `<div><dt>${esc(k)}</dt><dd>${esc(v)}</dd></div>`).join('')
    + (ai ? `<div class="prov">${esc(m.provenance.origin || 'AI')} · review state ${esc(m.provenance.review_state)} · not yet SME-validated</div>` : '');
  const diagram = svgDataUri
    ? `<section class="card diagram"><div class="frame"><img src="${svgDataUri}" alt="${esc(m.id)} components"></div><div class="caption">${esc(m.diagram.name)}</div></section>`
    : `<section class="card"><div class="missing">Diagram not yet exported: ${esc(m.diagram.name)}. The key tables take its place.</div></section>`;
  const n = m.panels.length;
  const panelsH = svgDataUri ? '' : '--panels-h:1 1 0;';
  const cols = n === 0 ? '1fr' : m.panels.map((p) => `${weight(p)}fr`).join(' ');
  const points = m.points.length
    ? `<section class="card points"><h2>Points of note</h2><div class="fit" data-fit="Points of note"><ul>${m.points.map((p) => `<li data-drop>${inline(p, marked)}</li>`).join('')}</ul><div class="more" data-more></div></div></section>`
    : '';
  const stats = m.stats.length
    ? `<div class="stats" style="--stat-n:${m.stats.length}">${m.stats.map((s) => `<div class="stat"><b>${s.value}</b><span>${esc(s.label)}</span></div>`).join('')}</div>` : '';
  const foot = m.chips.length
    ? `<div class="foot">${m.chips.map((c) => `<div class="group" style="flex-grow:${Math.min(c.ids.length, 12)}"><h3>${esc(c.label)} (${c.ids.length})</h3><div class="fit" data-fit="${esc(c.label)}">${c.ids.map((id) => `<span class="chip${c.class ? ` ${esc(c.class)}` : ''}" data-drop>${esc(id)}</span>`).join('')}<span class="chip more" data-more></span></div></div>`).join('')}</div>`
    : '<div></div>';
  const source = m.link ? `<a href="${esc(m.link)}">${esc(m.source)}</a>` : esc(m.source);
  return `<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=1920">
<title>${esc(m.id)} ${esc(m.name)}: one-pager</title>
<meta name="generator" content="one-pager skill"><meta name="source" content="${esc(m.source)}">
<style>${BASE_CSS}${themeCss}${LAYOUT_CSS}</style></head>
<body style="--kind:${esc(m.colour)}"><div class="page">
<header><div><div class="ident"><span class="badge">${esc(m.badge)}</span><span class="code">${esc(m.id)}</span><span>${esc(m.label)}</span></div>
<h1>${esc(m.name)}</h1>${m.tagline ? `<div class="tagline">${inline(m.tagline, marked)}</div>` : ''}</div>
<dl class="meta">${meta}</dl></header>
<main><div class="left">${diagram}
${n ? `<div class="panels" style="${panelsH}--panel-cols:${cols}${svgDataUri ? '' : ';flex:1 1 0'}">${m.panels.map((p) => panelHtml(p, marked)).join('')}</div>` : ''}</div>
<div class="right"><section class="card overview"><h2>What it is</h2><div class="fit" data-fit="What it is"><p>${inline(m.overview, marked)}</p></div></section>
${points}${stats}</div></main>
${foot}
<div class="footer"><span>Source: ${source}${m.version ? ` · v${esc(m.version)}` : ''}</span><span>Picked from the document and its components diagram; the document is the source · ${esc(generated)}</span></div>
</div><script>${FIT_SCRIPT}</script></body></html>`;
}

export function svgDataUri(file) {
  if (!file || !fs.existsSync(file)) return null;
  return `data:image/svg+xml;base64,${fs.readFileSync(file).toString('base64')}`;
}
