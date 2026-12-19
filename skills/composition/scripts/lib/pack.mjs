// SPDX-License-Identifier: Apache-2.0
// A decision pack for any artefact the composition map knows, printed from its Markdown with no
// site build: a contents page with the readiness verdict and the composition digest, the
// artefact's own documents, each part the map prints in full, the bill of architecture, then a
// summary of every other part. The composition lock is embedded in the PDF, so the pack and the
// committed lock can be compared byte for byte.
//
// Needs from the workspace: marked, playwright (with Edge or Chrome) and pdf-lib. Diagrams print
// from their exported images; a diagram whose image is not exported yet is named in its place.

import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import {createRequire} from 'node:module';
import {pathToFileURL} from 'node:url';
import {lockOf} from './compose.mjs';
import {billMarkdown} from './report.mjs';
import {section} from './markdown.mjs';

function need(root, name) {
  for (const base of [root, process.cwd()]) {
    try { return createRequire(path.join(base, 'package.json'))(name); } catch { /* next */ }
  }
  throw new Error(`a decision pack needs ${name} in the workspace: npm install ${name}`);
}

// An ESM-only package (marked), imported from wherever the workspace resolves it.
async function importFrom(root, name) {
  for (const base of [root, process.cwd()]) {
    let resolved;
    try { resolved = createRequire(path.join(base, 'package.json')).resolve(name); } catch { continue; }
    return import(pathToFileURL(resolved).href);
  }
  throw new Error(`a decision pack needs ${name} in the workspace: npm install ${name}`);
}

const esc = (s) => String(s ?? '').replace(/[&<>"]/g, (c) => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));

const CSS = `
  @page { size: A4 landscape; }
  body { font-family: "Segoe UI", Arial, sans-serif; font-size: 10.5px; line-height: 1.45; color: #222; margin: 0; }
  h1 { font-size: 18px; margin: 0 0 6px; } h2 { font-size: 14px; margin: 16px 0 6px; } h3 { font-size: 12px; margin: 12px 0 4px; }
  h4, h5, h6 { font-size: 11px; margin: 10px 0 4px; }
  table { border-collapse: collapse; width: 100%; margin: 6px 0; page-break-inside: auto; }
  tr { page-break-inside: avoid; }
  th, td { border: 1px solid #ccc; padding: 3px 5px; text-align: left; vertical-align: top; }
  th { background: #f0f0f0; } code { font-size: 9.5px; background: #f5f5f5; padding: 0 2px; }
  pre { background: #f7f7f7; padding: 6px; white-space: pre-wrap; font-size: 9px; }
  img { max-width: 100%; } a { color: #0b5cad; text-decoration: none; }
  .note { color: #666; font-style: italic; }
  .admonition { border-left: 4px solid #0b5cad; background: #f3f7fc; padding: 4px 10px; margin: 8px 0; }
  .admonition-title { font-weight: 700; margin: 4px 0; }
  .part { border-top: 1px solid #ddd; padding-top: 6px; margin-top: 10px; page-break-inside: avoid; }
  .part h3 { margin-top: 0; } .meta { color: #555; font-size: 9.5px; margin-bottom: 4px; }
  .verdict { border: 2px solid var(--c); color: var(--c); padding: 8px 12px; font-size: 14px; font-weight: 700; margin: 10px 0; }
  .verdict small { display: block; font-size: 10px; font-weight: 400; color: #333; margin-top: 3px; }
  dl { display: grid; grid-template-columns: max-content 1fr; gap: 2px 12px; margin: 8px 0; } dt { font-weight: 600; }
  dd { margin: 0; word-break: break-all; }
`;

const VERDICT = {
  'not-ready': {css: '#b3261e', rgb: [0.70, 0.15, 0.12]},
  ready: {css: '#b26a00', rgb: [0.70, 0.42, 0.0]},
  endorsed: {css: '#1e7d32', rgb: [0.12, 0.49, 0.2]},
  approved: {css: '#1e7d32', rgb: [0.12, 0.49, 0.2]},
};

// A document's Markdown as it should print: no front matter, no MDX imports or components, and
// every link pointing at the published site rather than at the repository. An image whose file
// is missing (a draw.io diagram whose SVG has not been exported yet) is named, not drawn; a
// Mermaid block, which is drawn in draw.io in this catalogue, is named likewise.
function printable(markdown, matter, docDir, linkBase, root) {
  let body = matter(markdown).content
    .replace(/^\s*(import|export)\s.+$/gm, '')
    .replace(/^\s*<[A-Z][A-Za-z]*[^>]*\/>\s*$/gm, '')
    // A Docusaurus admonition (:::note Title ... :::) prints as a boxed note with its title.
    .replace(/^:::(note|tip|info|caution|warning|danger)[ \t]*(.*)$/gm, (m, kind, title) =>
      `<div class="admonition"><p class="admonition-title">${esc(title || kind[0].toUpperCase() + kind.slice(1))}</p>\n`)
    .replace(/^:::[ \t]*$/gm, '\n</div>')
    .replace(/^```mermaid[\s\S]*?^```\s*$/gm, '*Diagram not yet drawn in draw.io: it is a Mermaid block in the source.*')
    .replace(/!\[([^\]]*)\]\(([^)\s]+)\)/g, (m, alt, href) => {
      if (/^(https?:|data:|\/)/.test(href)) return m;
      const file = path.resolve(docDir, decodeURIComponent(href));
      if (fs.existsSync(file)) return `![${alt}](${pathToFileURL(file).href})`;
      const source = /\.svg$/i.test(href) && fs.existsSync(file.replace(/\.svg$/i, '.drawio')) ? `, from ${path.basename(file).replace(/\.svg$/i, '.drawio')}` : '';
      return `*Diagram not yet exported: ${path.basename(file)}${source}.*`;
    });
  if (!linkBase) return body;
  const site = (p) => linkBase + p.replace(/^\/+/, '').replace(/(\/index|\/README)?\.mdx?(?=#|$)/i, '/').replace(/\/?(#|$)/, '/$1');
  return body.replace(/(?<!!)\[([^\]]*)\]\(([^)\s]+)\)/g, (m, text, href) => {
    if (/^(https?:|mailto:|#|file:)/.test(href)) return m;
    if (href.startsWith('/')) return `[${text}](${site(href)})`;
    return `[${text}](${site(path.posix.normalize(path.posix.join(path.relative(root, docDir).split(path.sep).join('/'), href)))})`;
  });
}

// What to say about a part that is not printed in full: its ## Summary, else the first paragraph
// after its title, else its front matter description.
function summaryOf(markdown, matter) {
  const parsed = matter(markdown);
  // Its prose and points only: a deck:skip block (the components view a building block shows
  // straight after its Summary) and every comment are left out.
  const s = section(parsed.content, 'Summary');
  const pulled = String(s || '').replace(/<!--\s*deck:skip\s*-->[\s\S]*?<!--\s*\/deck:skip\s*-->/g, '')
    .replace(/<!--[\s\S]*?-->/g, '').replace(/\n{3,}/g, '\n\n').trim();
  if (pulled) return pulled;
  const para = parsed.content.replace(/<!--[\s\S]*?-->/g, '').split(/\r?\n\s*\r?\n/)
    .map((p) => p.trim()).find((p) => p && !/^(#|\||!|<|```|import\s)/.test(p));
  return para || parsed.data.description || null;
}

function page(title, inner) {
  return `<!doctype html><html><head><meta charset="utf-8"><title>${esc(title)}</title><style>${CSS}</style></head><body>${inner}</body></html>`;
}

// The sections a pack prints, in order, each one HTML document. The root and any kind whose map
// entry says "pack": "full" print in full; every other part is a summary in one flowing section.
export function packSections(root, map, composition, {linkBase, linkFor, marked} = {}) {
  const matter = need(root, 'gray-matter');
  const kinds = Object.keys(map.kinds);
  const link = linkFor || ((n) => (linkBase && n.dir ? `${linkBase}${n.dir}/` : null));
  const nodes = [...composition.nodes.values()];
  const parents = new Map();
  for (const n of nodes) for (const p of n.pins) {
    if (!parents.has(p.id)) parents.set(p.id, []);
    parents.get(p.id).push(`${n.id} ${p.rel}`);
  }
  const order = (a, b) => (kinds.indexOf(a.kind) - kinds.indexOf(b.kind)) || (a.id < b.id ? -1 : 1);
  const full = (n) => n === composition.root || (n.mode === 'expanded' && map.kinds[n.kind]?.pack === 'full');
  const sections = [];
  for (const n of [composition.root, ...nodes.filter((x) => x !== composition.root && full(x)).sort(order)]) {
    const kind = map.kinds[n.kind] || {};
    // Only Markdown documents print; a diagram source or image a kind pins (components.drawio,
    // components.svg) is fixed in the digest and drawn where the Markdown shows it.
    const docs = n.documents.filter((d) => /\.mdx?$/i.test(d.path)).map((d) => {
      const file = path.join(root, d.path);
      return marked.parse(printable(fs.readFileSync(file, 'utf8'), matter, path.dirname(file), linkBase, root));
    });
    const figures = (kind.figures || []).map((f) => path.join(root, n.dir, f)).filter((f) => fs.existsSync(f))
      .map((f) => `<p><img src="${pathToFileURL(f).href}" alt="${esc(path.basename(f))}"></p>`);
    sections.push({
      id: n.id, title: n.title, version: n.version, status: n.status, review_state: n.review_state,
      part: n === composition.root ? (kind.label_singular || n.kind) : (kind.label_singular || n.kind), mode: 'full',
      html: page(n.title, [...figures, ...docs].join('\n<hr>\n')),
    });
  }
  sections.push({
    id: `${composition.root.id}-bill`, title: `${composition.root.id} bill of architecture`, version: composition.root.version,
    part: 'Bill of architecture', mode: 'bill',
    html: page('Bill of architecture', marked.parse(billMarkdown(composition, map))),
  });
  const rest = nodes.filter((n) => n !== composition.root && !full(n)).sort(order);
  if (rest.length) {
    let current = null;
    const parts = rest.map((n) => {
      const heading = n.kind !== current ? `<h2>${esc(map.kinds[n.kind]?.label || n.kind || n.mode)}</h2>` : '';
      current = n.kind;
      const href = link(n);
      const meta = n.mode === 'external' ? 'Another catalogue; decided there'
        : n.mode === 'unresolved' ? 'No page found'
          : `v${esc(n.version ?? '?')} | ${esc(n.status ?? 'no status')}${n.review_state ? ` | ${esc(n.review_state)}` : ''} | pinned as ${n.mode} | #${n.digest.slice(0, 12)}`;
      let body = '';
      if (n.mode === 'boundary') body = `<p>Approved with its own composition lock (${esc(n.lock)}); its parts are fixed there.${n.decision_pack ? ` Decision pack: ${esc(n.decision_pack)}` : ''}</p>`;
      else if (n.documents?.length) {
        const s = summaryOf(fs.readFileSync(path.join(root, n.documents[0].path), 'utf8'), matter);
        body = s ? marked.parse(printable(s, matter, path.join(root, n.dir), linkBase, root)) : '<p class="note">No summary.</p>';
      }
      return `${heading}<div class="part"><h3>${href ? `<a href="${esc(href)}">${esc(n.title || n.id)}</a>` : esc(n.title || n.id)}</h3>
        <div class="meta">${meta}<br>Part of: ${esc((parents.get(n.id) || []).join('; '))}</div>${body}</div>`;
    }).join('\n');
    sections.push({
      id: `${composition.root.id}-summaries`, title: `${composition.root.id} part summaries`, version: composition.root.version,
      part: 'Part summaries', mode: 'summaries', html: page('Part summaries', `<h1>Part summaries</h1>${parts}`),
    });
  }
  return sections;
}

function contentsHtml(manifest) {
  const {verdict, issues} = manifest.readiness;
  const c = VERDICT[verdict.level].css;
  const rows = manifest.sections.map((s) => `<tr><td>${esc(s.part)}</td><td>${esc(s.title)}</td><td>${esc(s.version ?? '')}</td>
    <td>${esc(s.status ?? '')}</td><td>${esc(s.review_state ?? '')}</td><td>${s.pages ? `${s.pages[0]}&ndash;${s.pages[1]}` : ''}</td></tr>`).join('');
  const list = (title, entries, max = 40) => entries.length
    ? `<h2>${title} (${entries.length})</h2><ul>${entries.slice(0, max).map((w) => `<li>${esc(w)}</li>`).join('')}${entries.length > max ? `<li>and ${entries.length - max} more: see the bill of architecture</li>` : ''}</ul>` : '';
  const counts = {};
  for (const n of Object.values(manifest.lock.nodes)) counts[n.kind || n.mode] = (counts[n.kind || n.mode] || 0) + 1;
  return page('Contents', `<h1>${esc(manifest.artefact)} decision pack</h1><div>${esc(manifest.title)}</div>
    <div class="verdict" style="--c:${c}">${esc(verdict.label)}<small>${verdict.level === 'not-ready'
      ? `Resolve the readiness issues below before an enterprise architect endorses this for ${esc(manifest.forum)}.`
      : verdict.level === 'ready' ? `Every part is Final and validated. Endorsement is the entry criterion for the ${esc(manifest.forum)} agenda.`
        : verdict.level === 'endorsed' ? `Endorsed. This pack can be attached to the ${esc(manifest.forum)} decision record.`
          : `Approved by ${esc(manifest.forum)}.`}</small></div>
    <dl><dt>Version</dt><dd>${esc(manifest.version)}</dd><dt>Forum</dt><dd>${esc(manifest.forum)}</dd>
      ${manifest.readiness.endorsements?.length ? `<dt>Endorsements</dt><dd>${manifest.readiness.endorsements.map((e) => `${esc(e.role)}: ${esc(e.by || 'TBD')}${e.outcome ? ` (${esc(e.outcome)}${e.date ? `, ${esc(e.date)}` : ''})` : ''}`).join('<br>')}</dd>` : ''}
      <dt>Composition digest</dt><dd><code>${esc(manifest.lock.root.digest)}</code></dd>
      <dt>Source commit</dt><dd><code>${esc(manifest.lock.commit || 'unknown')}</code>${manifest.lock.uncommitted?.length ? ' (with uncommitted changes)' : ''}</dd>
      <dt>Committed lock</dt><dd>${manifest.committed_lock ? (manifest.committed_lock.matches ? `${esc(manifest.committed_lock.path)}, matches` : `${esc(manifest.committed_lock.path)}, <b>does not match</b>: the repository has drifted from it`) : 'none committed'}</dd>
      <dt>Parts</dt><dd>${Object.entries(counts).filter(([k]) => k !== manifest.lock.root.kind || counts[k] > 1).map(([k, v]) => `${v} ${esc(k)}`).join(', ')}</dd>
      <dt>Generated</dt><dd>${esc(manifest.generated)}</dd></dl>
    <h2>Contents</h2><table><tr><th>Part</th><th>Item</th><th>Version</th><th>Status</th><th>AI review</th><th>Pages</th></tr>${rows}</table>
    ${list('Readiness issues', issues.map((i) => i.text))}${list('Warnings', manifest.lock.warnings || [])}
    <p style="color:#555;margin-top:14px">The pack fixes the composition above: every document by its git blob, every part by a digest
    of everything beneath it. It does not approve the parts; each keeps its own governance stage. The composition lock is embedded in
    this PDF as composition.lock.json, and the pack's own manifest as manifest.json.</p>`);
}

export async function launchBrowser(root) {
  const {chromium} = need(root, 'playwright');
  const attempts = process.env.DECISION_PACK_BROWSER ? [{executablePath: process.env.DECISION_PACK_BROWSER}]
    : process.env.DECISION_PACK_CHANNEL ? [{channel: process.env.DECISION_PACK_CHANNEL}]
      : [{channel: 'msedge'}, {channel: 'chrome'}, {}];
  const failures = [];
  for (const opts of attempts) {
    try { return await chromium.launch(opts); } catch (e) { failures.push(e.message.split('\n')[0]); }
  }
  throw new Error(`no usable browser: ${failures.join('; ')}`);
}

// One section to PDF, on an A4 landscape page like every page of the pack. It is loaded from a
// file so its images, which are file URLs, can load.
async function printSection(browser, root, s, tmp) {
  const file = path.join(tmp, `${s.id}.html`);
  fs.writeFileSync(file, s.html);
  const pg = await browser.newPage();
  try {
    await pg.goto(pathToFileURL(file).href, {waitUntil: 'load'});
    await pg.evaluate(async () => {
      await Promise.all([...document.images].filter((i) => !i.complete).map((i) => new Promise((r) => { i.onload = i.onerror = r; })));
    });
    const label = `${s.id} v${s.version ?? '?'} | ${s.status ?? s.part}`;
    return await pg.pdf({
      format: 'A4', landscape: true, printBackground: true, displayHeaderFooter: true,
      margin: {top: '18mm', bottom: '18mm', left: '14mm', right: '14mm'},
      headerTemplate: `<div style="font-size:8px;width:100%;padding:0 14mm;color:#555">${esc(s.title)}</div>`,
      footerTemplate: `<div style="font-size:8px;width:100%;padding:0 14mm;color:#555;display:flex;justify-content:space-between"><span>${esc(label)}</span><span><span class="pageNumber"></span> / <span class="totalPages"></span></span></div>`,
    });
  } finally {
    await pg.close();
  }
}

// The pack as PDF bytes, and the manifest it embeds.
export async function buildPack(root, map, composition, {linkBase = null, linkFor, committedLock = null, generator, fileName} = {}) {
  const {PDFDocument, StandardFonts, rgb} = need(root, 'pdf-lib');
  const lock = lockOf(composition, {generator});
  const {marked} = await importFrom(root, 'marked');
  const sections = packSections(root, map, composition, {linkBase, linkFor, marked});
  const manifest = {
    pack: fileName || null, artefact: composition.root.id, title: composition.root.title,
    version: composition.root.version || 'unversioned', forum: composition.readiness.forum || 'TAF',
    generated: new Date().toISOString(), generator, readiness: composition.readiness,
    committed_lock: committedLock ? {path: committedLock.path, matches: committedLock.digest === lock.root.digest} : null,
    sections: sections.map(({id, title, version, status, review_state, part, mode}) => ({id, title, version, status, review_state, part, mode})),
    lock,
  };
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'composition-pack-'));
  const browser = await launchBrowser(root);
  try {
    const printed = [];
    for (const s of sections) printed.push(await printSection(browser, root, s, tmp));
    const docs = await Promise.all(printed.map((b) => PDFDocument.load(b)));
    // Page ranges depend on how many pages the contents takes: assume one, re-render if more.
    let contentsPages = 1;
    let contents;
    for (let pass = 0; pass < 3; pass += 1) {
      let next = contentsPages + 1;
      manifest.sections.forEach((s, i) => { const n = docs[i].getPageCount(); s.pages = [next, next + n - 1]; next += n; });
      contents = await printSection(browser, root, {id: 'contents', title: `${manifest.artefact} decision pack`, html: contentsHtml(manifest), part: 'Contents', version: manifest.version}, tmp);
      const actual = (await PDFDocument.load(contents)).getPageCount();
      if (actual === contentsPages) break;
      contentsPages = actual;
    }
    const out = await PDFDocument.create();
    for (const doc of [await PDFDocument.load(contents), ...docs]) {
      (await out.copyPages(doc, doc.getPageIndices())).forEach((p) => out.addPage(p));
    }
    const font = await out.embedFont(StandardFonts.Helvetica);
    const bold = await out.embedFont(StandardFonts.HelveticaBold);
    const total = out.getPageCount();
    const {verdict} = manifest.readiness;
    const colour = rgb(...VERDICT[verdict.level].rgb);
    const stamp = `${manifest.artefact} decision pack: ${verdict.label} | #${lock.root.digest.slice(0, 12)}`;
    out.getPages().forEach((p, i) => {
      const {width, height} = p.getSize();
      const text = `Pack page ${i + 1} of ${total}`;
      p.drawText(text, {x: width - 34 - font.widthOfTextAtSize(text, 7), y: height - 24, size: 7, font, color: rgb(0.35, 0.35, 0.35)});
      p.drawText(stamp, {x: width - 34 - bold.widthOfTextAtSize(stamp, 7), y: height - 33, size: 7, font: bold, color: colour});
    });
    out.setTitle(`${manifest.artefact} v${manifest.version} ${manifest.forum} decision pack (${verdict.label})`);
    out.setSubject(`Composition ${lock.root.digest}`);
    out.setKeywords(['decision pack', manifest.forum, verdict.label, manifest.artefact, lock.root.digest]);
    out.setCreator(`composition skill ${generator?.version || ''}`.trim());
    out.setCreationDate(new Date(manifest.generated));
    await out.attach(Buffer.from(JSON.stringify(lock, null, 2) + '\n'), 'composition.lock.json', {
      mimeType: 'application/json', description: 'The composition this pack fixes',
    });
    const {lock: _omit, ...summary} = manifest;
    await out.attach(Buffer.from(JSON.stringify({...summary, composition_digest: lock.root.digest}, null, 2) + '\n'), 'manifest.json', {
      mimeType: 'application/json', description: 'What this decision pack holds, and its page ranges',
    });
    return {pdf: Buffer.from(await out.save()), manifest, pages: total};
  } finally {
    await browser.close();
    fs.rmSync(tmp, {recursive: true, force: true});
  }
}
