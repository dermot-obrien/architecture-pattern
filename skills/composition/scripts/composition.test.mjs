// SPDX-License-Identifier: Apache-2.0
// node --test .skills/composition/scripts/composition.test.mjs   (from a workspace with gray-matter)

import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import {compose, diff, lockOf} from './lib/compose.mjs';
import {buildSnapshotZip, checksumSidecar, sha256Hex} from './lib/archive.mjs';

const MAP = {
  roots: ['.'],
  lock_file: 'composition.lock.json',
  kinds: {
    'capability-area': {id: 'CA-[0-9]{2}', documents: ['canvas.md'], forum: 'TAF', edges: [
      {rel: 'comprises', referenced_by: {kind: 'capability', frontmatter: 'capability.parent'}},
      {rel: 'flows-through', table: {document: 'canvas.md', section: 'Flows', column: 'Pattern or gap'}},
    ]},
    capability: {id: 'CP-[0-9]{3}', edges: [
      {rel: 'realised-by', table: {section: 'ABB Realisation', column: 'ABB'}},
      {rel: 'realised-in', referenced_by: {kind: 'domain', frontmatter: 'realises_capabilities'}},
    ]},
    domain: {id: 'BC-[0-9]{3}', id_fields: ['context_id'], edges: [
      {rel: 'contains', frontmatter: 'contains'},
      {rel: 'consumes', frontmatter: 'consumes', expand: false},
    ]},
    'reference-architecture': {id: 'RA-[0-9]{3}', edges: [
      {rel: 'applies', table: {section: 'Patterns Applied', column: 0, optional: true}},
      {rel: 'composes', table: {section: 'Building Blocks', column: 0, optional: true}},
    ]},
    pattern: {id: 'AP-[0-9]{3}', edges: [{rel: 'composes', table: {section: 'Building Blocks', column: 0, optional: true}}]},
    abb: {id: 'ABB-[0-9]{3}'},
  },
};

const FINAL = 'status: Final\nversion: "1.0"\nprovenance:\n  review_state: sme-validated\n';
const APPROVED = `${FINAL}approval:\n  required: true\n  authority: TAF\n  status: "Approved"\ngovernance:\n  stage: Approved\n`;

function workspace({draft = false} = {}) {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'composition-'));
  const write = (rel, text) => {
    fs.mkdirSync(path.dirname(path.join(root, rel)), {recursive: true});
    fs.writeFileSync(path.join(root, rel), text);
  };
  const fm = draft ? 'status: Draft\nversion: "0.1"\nprovenance:\n  review_state: ai-raw\n' : FINAL;
  write('CA-01-ops/README.md', `---\n${fm}approval:\n  required: true\n  authority: TAF\n---\n# Ops\n`);
  write('CA-01-ops/canvas.md', '# Canvas\n\n## 4. Flows\n\n| # | Flow | Pattern or gap |\n|---|---|---|\n| F1 | Model access | RA-001 |\n| F2 | Tracing | GAP, no pattern |\n');
  write('CA-01-ops/CP-001-observe/index.md', `---\n${fm}capability:\n  parent: CA-01\n---\n# CP-001\n\n## 4  ABB Realisation\n\n| ABB | Name |\n|---|---|\n| ABB-001 | Tracing |\n`);
  write('domains/observability/index.md', `---\n${fm}context_id: BC-001\nrealises_capabilities:\n  - CP-001\ncontains:\n  - ABB-001\nconsumes:\n  - ABB-002\n---\n# Observability\n`);
  write('abbs/ABB-001-tracing/index.md', `---\n${fm}---\n# ABB-001\n`);
  write('abbs/ABB-002-broker/index.md', `---\n${fm}---\n# ABB-002\n`);
  write('abbs/ABB-003-gateway/index.md', `---\n${fm}---\n# ABB-003\n`);
  write('patterns/AP-001-access/index.md', `---\n${fm}---\n# AP-001\n\n## Building Blocks\n\n| Building Block | Role |\n|---|---|\n| ABB-003 Gateway | Front door |\n`);
  write('patterns/RA-001-model-access/index.md', `---\n${fm}---\n# RA-001\n\n## Patterns Applied\n\n| Pattern | Aggregation |\n|---|---|\n| AP-001 Access | shared |\n`);
  return {root, write};
}

const touch = (root, rel, extra) => fs.appendFileSync(path.join(root, rel), extra);

test('a capability area is composed level by level, and a consumed part is pinned by its documents alone', () => {
  const {root} = workspace();
  const c = compose(root, MAP, 'CA-01');
  const pins = (id) => c.nodes.get(id).pins.map((p) => `${p.rel} ${p.id}`).sort();
  assert.deepEqual(pins('CA-01'), ['comprises CP-001', 'flows-through RA-001']);
  assert.deepEqual(pins('CP-001'), ['realised-by ABB-001', 'realised-in BC-001']);
  assert.deepEqual(pins('RA-001'), ['applies AP-001']);
  assert.deepEqual(pins('AP-001'), ['composes ABB-003']);
  assert.equal(c.nodes.get('BC-001').mode, 'expanded');
  assert.equal(c.nodes.get('ABB-002').mode, 'reference');
  assert.equal(c.nodes.get('CA-01').documents.length, 2, 'the canvas is pinned with the area');
  assert.equal(c.readiness.verdict.level, 'ready');
});

test('a change deep down moves every digest above it, and the diff says it was not versioned', () => {
  const {root} = workspace();
  const before = compose(root, MAP, 'CA-01');
  const lock = lockOf(before, {lockedAt: 'then'});
  touch(root, 'patterns/AP-001-access/index.md', '\nAn edit.\n');
  const after = compose(root, MAP, 'CA-01');
  for (const id of ['AP-001', 'RA-001', 'CA-01']) assert.notEqual(after.nodes.get(id).digest, before.nodes.get(id).digest, id);
  assert.equal(after.nodes.get('CP-001').digest, before.nodes.get('CP-001').digest);
  const d = diff(lock, after);
  assert.equal(d.current, false);
  assert.deepEqual(d.changes.map((x) => [x.id, x.change, x.unversioned]), [['AP-001', 'changed', true]]);
});

test('an approved part with its own lock is a boundary: pinned by its lock and not walked again', () => {
  const {root, write} = workspace();
  write('patterns/RA-001-model-access/index.md', `---\n${APPROVED}---\n# RA-001\n\n## Patterns Applied\n\n| Pattern |\n|---|\n| AP-001 |\n`);
  const ra = compose(root, MAP, 'RA-001');
  fs.writeFileSync(path.join(root, 'patterns/RA-001-model-access/composition.lock.json'), JSON.stringify(lockOf(ra)));
  const area = compose(root, MAP, 'CA-01');
  const node = area.nodes.get('RA-001');
  assert.equal(node.mode, 'boundary');
  assert.equal(node.digest, ra.root.digest);
  assert.equal(area.nodes.has('AP-001'), false, 'the approved RA\'s parts are in its own lock');
  touch(root, 'abbs/ABB-003-gateway/index.md', '\nAn edit.\n');
  const later = compose(root, MAP, 'CA-01');
  assert.equal(later.root.digest, area.root.digest, 'the area still pins what the RA was signed off with');
  assert.match(later.warnings.join('\n'), /RA-001 has changed since its sign-off/);
});

test('readiness names every part that is not Final and validated, and an unresolved part', () => {
  const {root} = workspace({draft: true});
  fs.appendFileSync(path.join(root, 'CA-01-ops/CP-001-observe/index.md'), '| ABB-009 | Missing |\n');
  const c = compose(root, MAP, 'CA-01');
  assert.equal(c.readiness.verdict.level, 'not-ready');
  const text = c.readiness.issues.map((i) => i.text).join('\n');
  assert.match(text, /ABB-002 is Draft; it must be Final/);
  assert.match(text, /BC-001 AI review is ai-raw/);
  assert.match(text, /ABB-009 is named but has no page/);
});

test('primary and secondary endorsements are captured and archive snapshots are deterministic', () => {
  const {root, write} = workspace();
  write('CA-01-ops/README.md', `---\n${FINAL}approval:\n  required: true\n  authority: TAF\ngovernance:\n  stage: Endorsed\n  endorsements:\n    - { role: "Primary Enterprise Architect", by: "Alex Smith", date: "2026-12-19", outcome: "EA Endorsed" }\n    - { role: "Secondary Enterprise Architect", by: "Sam Lee", date: "2026-12-19", outcome: "Co-Endorsed" }\n---\n# Ops\n`);
  const c = compose(root, MAP, 'CA-01');
  assert.equal(c.readiness.verdict.level, 'endorsed');
  assert.equal(c.readiness.endorsements.length, 2);
  assert.equal(c.readiness.endorsements[0].role, 'Primary Enterprise Architect');
  assert.equal(c.readiness.endorsements[1].by, 'Sam Lee');

  const lock = lockOf(c, {lockedAt: '2026-12-19T00:00:00Z'});
  const snap1 = buildSnapshotZip(root, lock);
  const snap2 = buildSnapshotZip(root, lock);
  assert.equal(snap1.sha256, snap2.sha256, 'snapshot zip bytes are deterministic');
  assert.equal(snap1.zip.subarray(0, 4).toString('binary'), 'PK\x03\x04');
  assert.ok(snap1.fileCount >= 9, `expected archived sources + lock + VERIFY.txt, got ${snap1.fileCount}`);
  const sidecar = checksumSidecar([
    {sha256: sha256Hex(Buffer.from('pdf-bytes')), name: 'CA-01-v1.0-decision-pack.pdf'},
    {sha256: snap1.sha256, name: 'CA-01-v1.0-snapshot.zip'},
  ]);
  assert.match(sidecar, /^[0-9a-f]{64}  CA-01-v1\.0-decision-pack\.pdf\n[0-9a-f]{64}  CA-01-v1\.0-snapshot\.zip\n$/);
});
