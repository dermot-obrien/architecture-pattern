#!/usr/bin/env node
// SPDX-License-Identifier: Apache-2.0
// One-pager: a single slide and PDF for one ABB, SBB or pattern, centred on its components
// diagram, with the key facts picked from its index.md. See ../SKILL.md.
//
//   node scripts/one-pager.mjs plan  <ID|path> [--json]
//   node scripts/one-pager.mjs build <ID|path>... [--out <dir>] [--beside] [--page slide|a4]
//                                    [--no-pdf] [--no-png] [--versioned]
//   node scripts/one-pager.mjs doctor
//
// Run from the workspace root. Needs marked, gray-matter and playwright (with Edge or Chrome)
// from the workspace.

import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import {createRequire} from 'node:module';
import {fileURLToPath, pathToFileURL} from 'node:url';
import {buildModel, loadProfiles} from './lib/model.mjs';
import {renderHtml, svgDataUri} from './lib/render.mjs';

const SKILL = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const BINDINGS = path.join('.agents', 'skill-bindings.toml');
const SKIP_DIRS = new Set(['node_modules', '.git', 'build', 'dist', '.docusaurus', 'site', '.agents', '.skills', '.venv', '.cache']);

function workspaceOf(from = process.cwd()) {
  for (let dir = path.resolve(from); ; dir = path.dirname(dir)) {
    if (fs.existsSync(path.join(dir, BINDINGS))) return dir;
    if (path.dirname(dir) === dir) return path.resolve(from);
  }
}

// key = "string" lines of one [suite.<name>] table, without a TOML parser.
function readBindings(root, suite) {
  const file = path.join(root, BINDINGS);
  const values = {};
  if (fs.existsSync(file)) {
    let on = false;
    for (const raw of fs.readFileSync(file, 'utf8').split(/\r?\n/)) {
      const line = raw.trim();
      const h = /^\[([^\]]+)\]$/.exec(line);
      if (h) { on = h[1].trim() === `suite.${suite}`; continue; }
      const kv = on && /^([A-Za-z0-9_-]+)\s*=\s*(["'])(.*?)\2\s*(#.*)?$/.exec(line);
      if (kv) values[kv[1]] = kv[3];
    }
  }
  const at = (v) => (v ? path.resolve(path.dirname(file), v) : null);
  return {values, at};
}

function need(root, name) {
  for (const base of [root, process.cwd(), SKILL]) {
    try { return createRequire(path.join(base, 'package.json'))(name); } catch { /* next */ }
  }
  throw new Error(`the one-pager needs ${name} in the workspace: npm install ${name}`);
}

async function importFrom(root, name) {
  for (const base of [root, process.cwd(), SKILL]) {
    let resolved;
    try { resolved = createRequire(path.join(base, 'package.json')).resolve(name); } catch { continue; }
    return import(pathToFileURL(resolved).href);
  }
  throw new Error(`the one-pager needs ${name} in the workspace: npm install ${name}`);
}

function config(root) {
  const own = readBindings(root, 'one-pager');
  const deck = readBindings(root, 'markdown-deck');
  const theme = own.at(own.values.theme) || deck.at(deck.values.theme);
  return {
    outDir: own.at(own.values.outputDir) || path.join(root, 'dist', 'one-pagers'),
    theme: theme && fs.existsSync(theme) ? theme : null,
    profilesFile: own.at(own.values.profiles),
    roots: (own.values.roots ? own.values.roots.split(',').map((r) => own.at(r.trim())) : [root]),
    linkBase: own.values.linkBase || null,
  };
}

// An index.md from a path, or the folder named for an identifier (ABB-124, ABB-124-ai-agent).
export function resolveTarget(target, roots) {
  const direct = path.resolve(target);
  if (fs.existsSync(direct)) {
    const file = fs.statSync(direct).isDirectory() ? path.join(direct, 'index.md') : direct;
    if (fs.existsSync(file)) return {file, also: []};
    throw new Error(`${target}: no index.md`);
  }
  const want = target.toLowerCase();
  const hits = [];
  const walk = (dir, depth) => {
    if (depth > 7) return;
    let entries;
    try { entries = fs.readdirSync(dir, {withFileTypes: true}); } catch { return; }
    for (const e of entries) {
      if (!e.isDirectory() || SKIP_DIRS.has(e.name)) continue;
      const full = path.join(dir, e.name);
      const n = e.name.toLowerCase();
      if ((n === want || n.startsWith(`${want}-`)) && fs.existsSync(path.join(full, 'index.md'))) hits.push(path.join(full, 'index.md'));
      else walk(full, depth + 1);
    }
  };
  roots.forEach((r) => walk(r, 0));
  if (!hits.length) throw new Error(`${target}: no folder named for it with an index.md under ${roots.join(', ')}`);
  hits.sort((a, b) => Number(/[\\/]archive[\\/]/i.test(a)) - Number(/[\\/]archive[\\/]/i.test(b)) || a.length - b.length);
  return {file: hits[0], also: hits.slice(1)};
}

async function launchBrowser(root) {
  const {chromium} = need(root, 'playwright');
  const attempts = process.env.ONE_PAGER_BROWSER ? [{executablePath: process.env.ONE_PAGER_BROWSER}]
    : process.env.ONE_PAGER_CHANNEL ? [{channel: process.env.ONE_PAGER_CHANNEL}]
      : [{channel: 'msedge'}, {channel: 'chrome'}, {}];
  const failures = [];
  for (const opts of attempts) {
    try { return await chromium.launch(opts); } catch (e) { failures.push(e.message.split('\n')[0]); }
  }
  throw new Error(`no usable browser: ${failures.join('; ')}`);
}

function parseArgs(argv) {
  const opts = {targets: [], page: 'slide', pdf: true, png: true};
  for (let i = 0; i < argv.length; i += 1) {
    const a = argv[i];
    if (a === '--out') opts.out = argv[++i];
    else if (a === '--page') opts.page = argv[++i];
    else if (a === '--beside') opts.beside = true;
    else if (a === '--no-pdf') opts.pdf = false;
    else if (a === '--no-png') opts.png = false;
    else if (a === '--versioned') opts.versioned = true;
    else if (a === '--json') opts.json = true;
    else if (a.startsWith('--')) throw new Error(`unknown option ${a}`);
    else opts.targets.push(a);
  }
  if (!['slide', 'a4'].includes(opts.page)) throw new Error('--page is slide or a4');
  return opts;
}

const semver = (v) => { const p = String(v).replace(/^v/, '').split('.'); while (p.length < 3) p.push('0'); return `v${p.slice(0, 3).join('.')}`; };

function describe(m) {
  const out = [`${m.id} ${m.name}  [${m.kind}: ${m.label}]`, `  source    ${m.source}`, `  diagram   ${m.diagram.missing ? `MISSING ${m.diagram.name}` : m.diagram.name}`];
  if (m.tagline) out.push(`  tagline   ${m.tagline}`);
  out.push(`  overview  ${m.overview.length > 160 ? `${m.overview.slice(0, 157)}...` : m.overview}`);
  m.points.forEach((p, i) => out.push(`  point ${i + 1}   ${p.length > 150 ? `${p.slice(0, 147)}...` : p}`));
  m.panels.forEach((p) => out.push(`  panel     ${p.title}: ${p.rows.length} rows${p.max && p.rows.length > p.max ? `, first ${p.max} shown` : ''} (${p.from})`));
  if (m.stats.length) out.push(`  stats     ${m.stats.map((s) => `${s.value} ${s.label}`).join(', ')}`);
  m.chips.forEach((c) => out.push(`  ${c.label.padEnd(9)} ${c.ids.join(' ')}`));
  m.warnings.forEach((w) => out.push(`  warning   ${w}`));
  return out.join('\n');
}

async function main() {
  const [command, ...rest] = process.argv.slice(2);
  const root = workspaceOf();
  const cfg = config(root);
  if (!command || command === '--help' || command === 'help') {
    console.log('usage: one-pager.mjs plan <ID|path> [--json] | build <ID|path>... [--out <dir>] [--beside] [--page slide|a4] [--no-pdf] [--no-png] [--versioned] | doctor');
    return 0;
  }
  const profiles = loadProfiles(path.join(SKILL, 'assets', 'profiles.json'), cfg.profilesFile);
  if (command === 'doctor') {
    console.log(`workspace  ${root}`);
    console.log(`theme      ${cfg.theme || '(none bound: built-in colours)'}`);
    console.log(`profiles   ${cfg.profilesFile || '(skill defaults)'}: ${Object.keys(profiles.kinds).join(', ')}`);
    console.log(`output     ${cfg.outDir}`);
    console.log(`roots      ${cfg.roots.join(', ')}`);
    console.log(`linkBase   ${cfg.linkBase || '(none)'}`);
    let ok = true;
    for (const dep of ['marked', 'gray-matter', 'playwright']) {
      try { await importFrom(root, dep); console.log(`${dep.padEnd(10)} ok`); } catch (e) { ok = false; console.log(`${dep.padEnd(10)} MISSING: ${e.message}`); }
    }
    return ok ? 0 : 1;
  }
  const opts = parseArgs(rest);
  if (!opts.targets.length) throw new Error(`${command} needs an identifier or a path`);
  const matter = need(root, 'gray-matter');
  const models = opts.targets.map((t) => {
    const {file, also} = resolveTarget(t, cfg.roots);
    const m = buildModel(file, {matter, profiles, root, linkBase: cfg.linkBase});
    if (also.length) m.warnings.push(`${t} also matches ${also.map((f) => path.relative(root, f)).join(', ')}; pass a path to choose`);
    return m;
  });
  if (command === 'plan') {
    console.log(opts.json ? JSON.stringify(models.length === 1 ? models[0] : models, null, 2) : models.map(describe).join('\n\n'));
    return 0;
  }
  if (command !== 'build') throw new Error(`unknown command ${command}`);

  const {marked} = await importFrom(root, 'marked');
  const themeCss = cfg.theme ? fs.readFileSync(cfg.theme, 'utf8') : '';
  const browser = await launchBrowser(root);
  let failed = 0;
  try {
    for (const m of models) {
      const dir = opts.beside ? path.join(root, m.folder) : path.resolve(opts.out || cfg.outDir, opts.out ? '' : m.slug);
      fs.mkdirSync(dir, {recursive: true});
      const stem = opts.beside ? 'one-pager' : `${m.slug}-one-pager${opts.versioned && m.version ? `-${semver(m.version)}` : ''}`;
      const html = path.join(dir, `${stem}.html`);
      fs.writeFileSync(html, renderHtml(m, {marked, themeCss, svgDataUri: svgDataUri(m.diagram.file)}));
      const page = await browser.newPage({viewport: {width: 1920, height: 1080}});
      try {
        await page.emulateMedia({media: 'screen'});
        await page.goto(pathToFileURL(html).href, {waitUntil: 'load'});
        const fit = await page.waitForFunction(() => window.__onePagerFit, null, {timeout: 15000}).then((h) => h.jsonValue());
        const written = [html];
        if (opts.png) { const f = path.join(dir, `${stem}.png`); await page.screenshot({path: f, fullPage: false}); written.push(f); }
        if (opts.pdf) {
          const f = path.join(dir, `${stem}.pdf`);
          await page.pdf(opts.page === 'a4'
            ? {path: f, format: 'A4', landscape: true, printBackground: true, scale: 0.58, margin: {top: '12mm', bottom: '0', left: '4mm', right: '0'}}
            : {path: f, width: '1920px', height: '1080px', printBackground: true, pageRanges: '1'});
          written.push(f);
        }
        for (const f of written) if (!fs.existsSync(f) || !fs.statSync(f).size) throw new Error(`${f} was not written`);
        console.log(`${m.id} ${m.name}`);
        written.forEach((f) => console.log(`  wrote ${path.relative(root, f)} (${Math.round(fs.statSync(f).size / 1024)} KB)`));
        for (const r of fit) {
          if (r.scale < 1 || r.hidden || r.overflow) {
            console.log(`  fit   ${r.box}: type at ${Math.round(r.scale * 100)}%${r.hidden ? `, ${r.hidden} hidden ("+${r.hidden} more")` : ''}${r.overflow ? ', STILL OVERFLOWS' : ''}`);
          }
        }
        m.warnings.forEach((w) => console.log(`  warning ${w}`));
      } finally {
        await page.close();
      }
    }
  } catch (e) {
    failed += 1;
    console.error(e.message);
  } finally {
    await browser.close();
  }
  return failed ? 1 : 0;
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  main().then((code) => process.exit(code), (e) => { console.error(e.message); process.exit(2); });
}
