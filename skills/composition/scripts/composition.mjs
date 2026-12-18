#!/usr/bin/env node
// SPDX-License-Identifier: Apache-2.0
// The composition of an architecture artefact at any level, pinned for sign-off and audit.
//
//   composition.mjs tree <ID>                    the parts, level by level, with versions and digests
//   composition.mjs lock <ID> [--write]          the lock; --write saves it beside the artefact
//   composition.mjs check [<ID>...] [--strict]   every committed lock (or those named) against now
//   composition.mjs bill <ID> [--out <file>]     a Markdown bill of architecture
//   composition.mjs pack <ID> [--out <dir>] [--file <name>] [--link-base <url>] [--archive]
//                                                a decision pack PDF printed from the Markdown, no site build
//                                                (--archive also writes a git-independent snapshot.zip and .sha256 sidecar)
//   composition.mjs doctor                       the map, its roots and the catalogue it finds
//
//   --map <file>        the composition map (default: [suite.composition] map in the bindings)
//   --workspace <dir>   the workspace (default: nearest directory with .agents/skill-bindings.toml)
//   --json              machine-readable output

import fs from 'node:fs';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {readMap, workspaceOf} from './lib/bindings.mjs';
import {catalogue, compose, diff, lockOf} from './lib/compose.mjs';
import {billMarkdown, tree} from './lib/report.mjs';

const SKILL_DIR = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const VERSION = (/^\s*version:\s*["']?([^"'\s]+)/m.exec(fs.readFileSync(path.join(SKILL_DIR, 'SKILL.md'), 'utf8')) || [])[1] || '0.0.0';
const GENERATOR = {skill: 'composition', version: VERSION};

function parseArgs(argv) {
  const args = {_: []};
  for (let i = 0; i < argv.length; i += 1) {
    const a = argv[i];
    if (!a.startsWith('--')) { args._.push(a); continue; }
    const [k, inline] = a.slice(2).split(/=(.*)/s);
    if (['write', 'strict', 'json', 'archive', 'help'].includes(k)) args[k] = true;
    else args[k] = inline ?? argv[++i];
  }
  return args;
}

const lockPath = (root, map, composition) => path.join(root, composition.root.dir, map.lock_file);

function findLocks(root, map) {
  const out = [];
  const walk = (dir) => {
    for (const d of fs.readdirSync(dir, {withFileTypes: true})) {
      if (d.isDirectory() && !d.name.startsWith('.') && d.name !== 'node_modules') walk(path.join(dir, d.name));
      else if (d.isFile() && d.name === map.lock_file) out.push(path.join(dir, d.name));
    }
  };
  for (const r of map.roots || ['.']) if (fs.existsSync(path.resolve(root, r))) walk(path.resolve(root, r));
  return out;
}

async function main() {
  const args = parseArgs(process.argv.slice(2));
  const [cmd, ...ids] = args._;
  if (!cmd || args.help) {
    console.log(fs.readFileSync(fileURLToPath(import.meta.url), 'utf8').split('\n').slice(2, 15).map((l) => l.replace(/^\/\/ ?/, '')).join('\n'));
    return;
  }
  const root = workspaceOf(args.workspace);
  const map = readMap(root, args.map);
  const rel = (p) => path.relative(root, p).split(path.sep).join('/');

  if (cmd === 'doctor') {
    const cat = catalogue(root, map);
    const counts = {};
    for (const e of cat.entries.values()) counts[e.kind] = (counts[e.kind] || 0) + 1;
    console.log(`map      ${rel(map.file)}`);
    console.log(`roots    ${(map.roots || ['.']).join(', ')}`);
    for (const k of Object.keys(map.kinds)) console.log(`  ${k.padEnd(24)} ${counts[k] || 0}`);
    cat.warnings.forEach((w) => console.log(`warning: ${w}`));
    console.log(`locks    ${findLocks(root, map).map(rel).join(', ') || 'none'}`);
    return;
  }

  if (cmd === 'check') {
    const files = ids.length ? null : findLocks(root, map);
    const targets = ids.length ? ids : files.map((f) => JSON.parse(fs.readFileSync(f, 'utf8')).root.id);
    if (!targets.length) { console.log('no composition locks to check'); return; }
    const cat = catalogue(root, map);
    let failed = 0;
    const report = [];
    for (const id of targets) {
      const composition = compose(root, map, id, {cat});
      const file = lockPath(root, map, composition);
      if (!fs.existsSync(file)) { report.push({id, error: `no ${map.lock_file}`}); failed += 1; continue; }
      const lock = JSON.parse(fs.readFileSync(file, 'utf8'));
      const result = diff(lock, composition);
      const approved = lock.readiness?.stage === 'Approved';
      // Drift under an approved lock means what is published is no longer what was signed off.
      if (!result.current && (approved || args.strict)) failed += 1;
      report.push({id, lock: rel(file), approved, ...result});
    }
    if (args.json) console.log(JSON.stringify(report, null, 2));
    else {
      for (const r of report) {
        if (r.error) { console.log(`✗ ${r.id}: ${r.error}`); continue; }
        console.log(`${r.current ? '✓' : r.approved ? '✗' : '!'} ${r.id} ${r.current ? 'matches' : 'has drifted from'} ${r.lock}${r.approved ? ' (approved)' : ''}`);
        r.changes.forEach((c) => console.log(`    ${c.text}`));
      }
    }
    process.exitCode = failed ? 1 : 0;
    return;
  }

  const id = ids[0];
  if (!id) throw new Error(`${cmd} needs an artefact id`);
  const composition = compose(root, map, id);
  if (cmd === 'tree') {
    if (args.json) console.log(JSON.stringify(lockOf(composition, {generator: GENERATOR}), null, 2));
    else {
      console.log(tree(composition));
      console.log(`\n${composition.readiness.verdict.label}: ${composition.readiness.issues.length} issue(s), ${composition.warnings.length} warning(s)`);
    }
    return;
  }
  if (cmd === 'lock') {
    const file = lockPath(root, map, composition);
    const lock = lockOf(composition, {generator: GENERATOR});
    if (!args.write) { console.log(JSON.stringify(lock, null, 2)); return; }
    if (composition.uncommitted.length) console.warn(`warning: locking uncommitted sources: ${composition.uncommitted.join('; ')}`);
    fs.writeFileSync(file, JSON.stringify(lock, null, 2) + '\n');
    console.log(`wrote ${rel(file)}  ${composition.root.id} #${composition.root.digest.slice(0, 12)}  ${composition.nodes.size - 1} parts  ${composition.readiness.verdict.label}`);
    return;
  }
  if (cmd === 'bill') {
    const file = lockPath(root, map, composition);
    const lock = fs.existsSync(file) ? JSON.parse(fs.readFileSync(file, 'utf8')) : null;
    const md = billMarkdown(composition, map, {lock});
    if (args.out) {
      fs.mkdirSync(path.dirname(path.resolve(args.out)), {recursive: true});
      fs.writeFileSync(path.resolve(args.out), md);
      console.log(`wrote ${args.out}`);
    } else console.log(md);
    return;
  }
  if (cmd === 'pack') {
    const file = lockPath(root, map, composition);
    const committed = fs.existsSync(file) ? {path: rel(file), digest: JSON.parse(fs.readFileSync(file, 'utf8')).root?.digest} : null;
    const name = args.file || `${composition.root.id}-v${composition.root.version || '0'}-decision-pack.pdf`;
    const linkBase = args['link-base'] && args['link-base'] !== 'none' ? args['link-base'].replace(/\/?$/, '/') : null;
    const {buildPack} = await import('./lib/pack.mjs');
    const {pdf, manifest, pages} = await buildPack(root, map, composition, {linkBase, committedLock: committed, generator: GENERATOR, fileName: name});
    const outDir = path.resolve(root, args.out || path.join('dist', 'decision-packs'));
    fs.mkdirSync(outDir, {recursive: true});
    const pdfPath = path.join(outDir, name);
    fs.writeFileSync(pdfPath, pdf);
    console.log(`wrote ${rel(pdfPath)}  ${pages} pages  #${manifest.lock.root.digest.slice(0, 12)}  ${manifest.readiness.verdict.label}`);
    if (args.archive) {
      const {buildSnapshotZip, checksumSidecar, sha256Hex} = await import('./lib/archive.mjs');
      const stem = name.replace(/-decision-pack\.pdf$|\.pdf$/i, '');
      const zipName = `${stem}-snapshot.zip`;
      const shaName = `${stem}.sha256`;
      const snap = buildSnapshotZip(root, manifest.lock);
      fs.writeFileSync(path.join(outDir, zipName), snap.zip);
      fs.writeFileSync(path.join(outDir, shaName), checksumSidecar([
        {sha256: sha256Hex(pdf), name},
        {sha256: snap.sha256, name: zipName},
      ]));
      console.log(`wrote ${rel(path.join(outDir, zipName))}  (${snap.fileCount} files, #${snap.sha256.slice(0, 12)})`);
      console.log(`wrote ${rel(path.join(outDir, shaName))}`);
    }
    return;
  }
  throw new Error(`unknown command "${cmd}"; try --help`);
}

main().catch((e) => { console.error(e.message); process.exit(2); });
