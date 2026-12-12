// SPDX-License-Identifier: Apache-2.0
// The skill's table in .agents/skill-bindings.toml, and the composition map it points at.
// Read without a TOML parser: a bindings table needs only key = "string" lines.

import fs from 'node:fs';
import path from 'node:path';

export const BINDINGS = path.join('.agents', 'skill-bindings.toml');

// The workspace: the nearest directory at or above `from` holding .agents/skill-bindings.toml.
export function workspaceOf(from = process.cwd()) {
  let dir = path.resolve(from);
  for (;;) {
    if (fs.existsSync(path.join(dir, BINDINGS))) return dir;
    const up = path.dirname(dir);
    if (up === dir) return path.resolve(from);
    dir = up;
  }
}

export function readBindings(root, suite = 'composition') {
  const file = path.join(root, BINDINGS);
  const out = {};
  if (!fs.existsSync(file)) return {values: out, base: path.dirname(file), file};
  let inTable = false;
  for (const raw of fs.readFileSync(file, 'utf8').split(/\r?\n/)) {
    const line = raw.trim();
    if (!line || line.startsWith('#')) continue;
    const header = /^\[([^\]]+)\]$/.exec(line);
    if (header) { inTable = header[1].trim() === `suite.${suite}`; continue; }
    if (!inTable) continue;
    const kv = /^([A-Za-z0-9_-]+)\s*=\s*(["'])(.*)\2\s*(#.*)?$/.exec(line);
    if (kv) out[kv[1]] = kv[3];
  }
  return {values: out, base: path.dirname(file), file};
}

// The composition map: what kinds of artefact the workspace has, how each is identified and
// which of its documents' fields, tables or registers name what it is composed of
// (references/composition-map.md). Paths inside the map are relative to the workspace root.
export function readMap(root, explicit) {
  const bindings = readBindings(root);
  const file = explicit ? path.resolve(explicit) : bindings.values.map ? path.resolve(bindings.base, bindings.values.map) : null;
  if (!file) throw new Error(`no composition map: bind map = "<path>" in [suite.composition] of ${BINDINGS}, or pass --map`);
  if (!fs.existsSync(file)) throw new Error(`composition map not found: ${file}`);
  const map = JSON.parse(fs.readFileSync(file, 'utf8'));
  if (!map.kinds || !Object.keys(map.kinds).length) throw new Error(`${file}: declares no kinds`);
  for (const [name, kind] of Object.entries(map.kinds)) {
    if (!kind.id) throw new Error(`${file}: kind ${name} has no id pattern`);
  }
  return {...map, file, lock_file: map.lock_file || 'composition.lock.json'};
}
