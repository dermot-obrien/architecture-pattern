// SPDX-License-Identifier: Apache-2.0
// node --test tests/pack.test.mjs   (marked and gray-matter from the workspace)
import assert from 'node:assert/strict';
import test from 'node:test';
import {blockSummary, packPlan, participatingPatterns, readPattern, summaryPageHtml, usageOf} from '../scripts/pack.mjs';

const RA = `---
title: RA-901 Example
---
# RA-901 Example

## Patterns Applied

| Pattern | Role in this reference architecture | Aggregation |
|---|---|---|
| RA-902 Shared ingress | The governed way in | shared |

## Building Blocks

| Building Block | Role in this reference architecture | Relationship |
|---|---|---|
| SBB-018.2 Gateway | Routes calls | Required |
| ABB-024 Identity Provider | Issues tokens | Required |
| SBB-126.1 Server | Publishes tools | Required |
| 01 User | Asks | Context |

## Connections

| Connection | Consumer | Consumer Port | Provider | Provider Port | Purpose |
|---|---|---|---|---|---|
| IF-01 | SBB-018.2 Gateway | I5 | ABB-024 Identity Provider | I3 | exchange |
| IF-02 | SBB-018.2 Gateway | | SBB-126.1 Server | I1 | routed call |

## Scenarios

### S1 Call

| Step | Actor | Target | Action | Connection | Uses |
|---:|---|---|---|---|---|
| 1 | 01 User | SBB-126.1 Server | governed call | | RA-902 S1 (02=SBB-126.1) |
| 2 | SBB-126.1 Server | ABB-024 Identity Provider | exchange again | IF-01 | |

## Controls and Guardrails

| Control | Description | Enforcement point |
|---|---|---|
| LC-01 | Only through the gateway | SBB-018.2 and SBB-126.1 |
`;

const SHARED = `---
title: RA-902 Shared ingress
---
# RA-902 Shared ingress

## Building Blocks

| Building Block | Role | Relationship |
|---|---|---|
| SBB-018.2 Gateway | Routes | Required |
| ABB-024 Identity Provider | Tokens | Required |
`;

test('a step shows the context of its Needs block, and an empty Needs has none', () => {
  const md = `---
id: AP-001
---
# AP-001 Take an order

## Scenarios

### S1 Take an order

Follows: UC-001/S1

| Step | Actor | Target | Action | Connection | Needs |
|---:|---|---|---|---|---|
| 1 | ABB-001 Orders | ABB-002 Ledger | records | IF-01 | ABB-001 |
| 2 | ABB-002 Ledger | ABB-001 Orders | confirms | IF-01 | |
`;
  const pattern = readPattern(md, {blocks: {'ABB-001': {part_of: 'BC-004'}}});
  assert.equal(pattern.scenarios[0].follows, 'UC-001/S1');
  assert.equal(pattern.scenarios[0].steps[0].needs, 'ABB-001');
  assert.equal(pattern.scenarios[0].steps[0].context, 'BC-004');
  assert.equal(pattern.scenarios[0].steps[1].needs, undefined);
  assert.equal(pattern.scenarios[0].steps[1].context, undefined);
});

test('a scenario table without Needs still reads, and has no context', () => {
  const pattern = readPattern(RA);
  assert.equal(pattern.scenarios[0].follows, undefined);
  assert.equal(pattern.scenarios[0].steps[0].needs, undefined);
  assert.equal(pattern.scenarios[0].steps[0].context, undefined);
});

test('participating patterns come from Uses cells, with aggregation from Patterns Applied', () => {
  const [p] = participatingPatterns(RA);
  assert.equal(p.id, 'RA-902');
  assert.deepEqual(p.scenarios, ['S1']);
  assert.equal(p.aggregation, 'shared');
});

test('a block shared with an approved shared pattern is decided there and left out', () => {
  const draft = packPlan(RA, {resolvePattern: () => ({markdown: SHARED, approved: false})});
  assert.deepEqual(draft.blocks, ['SBB-018.2', 'ABB-024', 'SBB-126.1']);
  const approved = packPlan(RA, {resolvePattern: () => ({markdown: SHARED, approved: true})});
  assert.deepEqual(approved.blocks, ['SBB-126.1']);
  assert.deepEqual(approved.omitted.map((o) => o.id), ['SBB-018.2', 'ABB-024']);
});

test('usage names the ports, steps and controls that touch a block', () => {
  const u = usageOf(RA, 'SBB-126.1');
  assert.deepEqual(u.connections.map((c) => [c.id, c.side, c.port]), [['IF-02', 'provides', 'I1']]);
  assert.deepEqual(u.steps.map((s) => `${s.scenario}.${s.step}`), ['S1.1', 'S1.2']);
  assert.deepEqual(u.controls.map((c) => c.id), ['LC-01']);
  assert.deepEqual(usageOf(RA, 'ABB-024').connections.map((c) => c.otherPort), ['I5']);
});

test('the summary is the block document\u2019s own Summary section, rendered with its usage', () => {
  const doc = '---\ntitle: ABB-024\n---\n# ABB-024 Identity Provider\n\nIntro.\n\n## Summary\n\nIssues tokens.\n\n### Ports\n\n| Port | Direction |\n|---|---|\n| I3 | provided |\n\n## 1  Purpose\n\nLong.\n';
  const s = blockSummary(doc);
  assert.match(s, /Issues tokens/);
  assert.match(s, /I3/);
  assert.doesNotMatch(s, /Long/);
  assert.equal(blockSummary('# No summary\n'), null);
  const html = summaryPageHtml({id: 'ABB-024', title: 'ABB-024 Identity Provider', summary: s,
    usage: usageOf(RA, 'ABB-024'), patternId: 'RA-901', link: 'https://example/abb-024/'});
  assert.match(html, /In RA-901/);
  assert.match(html, /IF-01/);
});
