// SPDX-License-Identifier: Apache-2.0
// node --test .skills/one-pager/scripts/one-pager.test.mjs
import {test} from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import {createRequire} from 'node:module';
import {fileURLToPath} from 'node:url';
import {blocks, firstTable, section, sentences} from './lib/document.mjs';
import {buildModel, cut, loadProfiles} from './lib/model.mjs';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const require = createRequire(path.join(process.cwd(), 'package.json'));
const matter = require('gray-matter');
const profiles = loadProfiles(path.join(HERE, '..', 'assets', 'profiles.json'));

test('a numbered heading is found by its name, and a level-2 heading wins', () => {
  const body = '### Summary\nnested\n## 1  Summary\nTop.\n## 2  Features\n';
  assert.equal(section(body, 'Summary').text.trim(), 'Top.');
});

test('a table cell keeps an escaped pipe and a pipe inside code', () => {
  const t = firstTable('| A | B |\n|---|---|\n| x \\| y | `a|b` |\n');
  assert.deepEqual(t.rows[0], ['x | y', '`a|b`']);
});

test('blocks drop deck:skip regions and join bullet continuations', () => {
  const {paragraphs, bullets} = blocks('Lead.\n<!-- deck:skip -->\nHidden.\n<!-- /deck:skip -->\n\n- one\n  more\n- two\n');
  assert.deepEqual(paragraphs, ['Lead.']);
  assert.deepEqual(bullets, ['one more', 'two']);
});

test('sentences do not split inside code or a link', () => {
  const s = 'Uses `a.b. C` here. See [RFC. 1](http://x.y). Third one.';
  assert.equal(sentences(s, 2), 'Uses `a.b. C` here. See [RFC. 1](http://x.y).');
});

test('cut takes the earliest delimiter, then caps the words', () => {
  assert.equal(cut('Directive: hold the persona', ':'), 'Directive');
  assert.equal(cut('Expose one endpoint, with OAuth; never stdio', [';', ',']), 'Expose one endpoint');
  assert.equal(cut('one two three four', null, 2), 'one two…');
});

test('a document picks its points, hides a panel and names a missing diagram', () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'one-pager-'));
  const file = path.join(dir, 'index.md');
  fs.writeFileSync(file, `---
title: "ABB-901 Example"
building_block: { type: ABB, category: Test }
one_pager: { points: [2], hide: [Ports] }
---
# ABB-901 Example

## Summary

First. Second. Third. Fourth.

- alpha
- beta (ADR-0001)

## Features

| Feature | Description |
|---|---|
| F1 | Short: long detail |

## Ports

| Port | Name | Direction |
|---|---|---|
| P01 | In | provided |

## Revisions

Mentions ADR-0099.
`);
  const m = buildModel(file, {matter, profiles, root: dir});
  assert.equal(m.kind, 'abb');
  const tiered = buildModel(file, {matter, profiles: {...profiles, meta: [{label: 'Tier', frontmatter: 'tier', default: 3}]}, root: dir});
  assert.deepEqual(tiered.meta[1], ['Tier', '3'], 'a profile meta fact follows Status, from front matter or its default');
  assert.equal(m.overview, 'First. Second. Third.');
  assert.deepEqual(m.points, ['beta (ADR-0001)']);
  assert.deepEqual(m.panels.map((p) => p.title), ['Features']);
  assert.deepEqual(m.panels[0].rows, [['F1', 'Short']]);
  assert.deepEqual(m.chips.find((c) => c.label === 'Decisions').ids, ['ADR-0001']);
  assert.ok(m.diagram.missing);
  fs.rmSync(dir, {recursive: true, force: true});
});
