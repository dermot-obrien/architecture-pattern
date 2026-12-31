// SPDX-FileCopyrightText: 2026 Dermot O'Brien
// SPDX-License-Identifier: Apache-2.0
'use strict';

// Run: node --test skills/cross-reference/tests/*.test.cjs

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('fs');
const os = require('os');
const path = require('path');

const {loadRegisters} = require('../scripts/lib/registers.cjs');
const {readBindings, loadLocalMap} = require('../scripts/lib/config.cjs');
const remarkXref = require('../scripts/docusaurus/remark-xref.cjs');
const idRoutesPlugin = require('../scripts/docusaurus/id-routes.cjs');
const {writeIdRoutes, pagePath, docRoutes} = idRoutesPlugin;
const {check, configure, stripCode} = require('../scripts/xref.cjs');
const {registerToMap, fromRegister} = require('../scripts/lib/local-register.cjs');

const EXAMPLE = path.join(__dirname, '..', 'examples', 'catalogue');
const reg = (f) => path.join(EXAMPLE, 'registers', f);

function tmpRegisters(nsRows, idRows = []) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'xref-'));
  fs.writeFileSync(path.join(dir, 'ns.csv'), ['namespace,name,self,base_url,url_template,manifest,owner,notes', ...nsRows].join('\n'));
  fs.writeFileSync(path.join(dir, 'ids.csv'), ['namespace,id,name,repository,url,notes', ...idRows].join('\n'));
  fs.writeFileSync(path.join(dir, 'schemes.csv'), 'prefix\nBB\nPAT\n');
  return {namespaces: path.join(dir, 'ns.csv'), external: path.join(dir, 'ids.csv'), schemes: path.join(dir, 'schemes.csv')};
}

test('namespace codes follow the rules', () => {
  const regs = loadRegisters(tmpRegisters([
    'ex,Example,yes,https://e.org/,,,,',
    'ops,Ops,no,https://o.org,,,,',
    'bb,Clash,no,,,,,',
    'toolong,Long,no,,,,,',
    'Up,Upper,no,,,,,',
    'a-b,Hyphen,no,,,,,',
    'ops,Duplicate,no,,,,,',
  ]));
  assert.deepEqual([...regs.namespaces.keys()], ['ex', 'ops']);
  assert.equal(regs.namespaces.get('ops').baseUrl, 'https://o.org/');
  assert.equal(regs.self.namespace, 'ex');
  assert.equal(regs.warnings.length, 5);
  assert.match(regs.warnings.join('\n'), /"bb": it is an identifier prefix/);
  assert.match(regs.warnings.join('\n'), /"ops": duplicate/);
});

test('identifier register rows are validated', () => {
  const regs = loadRegisters(tmpRegisters(
    ['ex,Example,yes,,,,,', 'lab,Lab,no,,,,,'],
    [
      'lab,BB-007,Broker,lab-notes,https://l.org/broker,',
      'zzz,BB-001,x,y,https://z.org,',
      'ex,BB-001,x,y,https://e.org,',
      'lab,bad,x,y,https://l.org,',
      'lab,BB-008,x,y,/relative,',
      'lab,BB-007,again,y,https://l.org/again,',
    ],
  ));
  assert.deepEqual([...regs.ids.keys()], ['lab:BB-007']);
  assert.equal(regs.warnings.length, 5);
});

test('resolution order', () => {
  const regs = loadRegisters({namespaces: reg('identifier-namespaces.csv'), external: reg('external-identifiers.csv'), schemes: reg('identifier-schemes.csv')});
  assert.deepEqual(regs.warnings, []);
  const local = (id) => (id === 'BB-001' ? '/blocks/bb-001' : null);
  assert.equal(regs.resolve('ex', 'BB-001', local).url, '/blocks/bb-001');
  assert.match(regs.resolve('ex', 'BB-404', local).problem, /not an identifier this catalogue publishes/);
  assert.equal(regs.resolve('ops', 'BB-024').url, 'https://ops.example.org/architecture/id/BB-024/');
  assert.equal(regs.resolve('ops', 'BB-024').title, 'BB-024 in Operations Platform');
  const lab = regs.resolve('lab', 'BB-007');
  assert.equal(lab.url, 'https://lab.example.org/notes/message-broker');
  assert.equal(lab.title, 'Message broker (lab-notes)');
  assert.match(regs.resolve('lab', 'BB-099').problem, /has no URL/);
  assert.match(regs.resolve('nope', 'BB-001').problem, /not a registered namespace/);
});

test('bindings and the local map load from the workspace', () => {
  const b = readBindings(EXAMPLE);
  assert.equal(b.namespaces, '../registers/identifier-namespaces.csv');
  assert.equal(b.base, path.join(EXAMPLE, '.agents'));
  assert.deepEqual(b.scan, ['../docs']);
  assert.equal(loadLocalMap(EXAMPLE, b).get('AP-001'), 'patterns/ap-001/');
});

function para(...children) {
  return {type: 'root', children: [{type: 'paragraph', children}]};
}

test('remark plugin links text and link targets, and leaves the rest alone', () => {
  const warnings = [];
  const plugin = remarkXref({
    root: EXAMPLE,
    namespaces: 'registers/identifier-namespaces.csv',
    external: 'registers/external-identifiers.csv',
    localMap: () => new Map([['BB-001', '/blocks/bb-001']]),
    onWarn: (m) => warnings.push(m),
  });
  const tree = para(
    {type: 'text', value: 'See ops:BB-024, ex:BB-001, BB-001 bare, lab:BB-099, note:BB-1 and '},
    {type: 'link', url: 'lab:BB-007', children: [{type: 'text', value: 'the broker'}]},
    {type: 'text', value: ' and '},
    {type: 'link', url: 'lab:BB-404', children: [{type: 'text', value: 'a missing one'}]},
    {type: 'inlineCode', value: 'ops:BB-024'},
  );
  plugin(tree, {path: 'page.md'});
  const kids = tree.children[0].children;
  const links = kids.filter((k) => k.type === 'link');
  assert.deepEqual(links.map((l) => l.url), [
    'https://ops.example.org/architecture/id/BB-024/',
    '/blocks/bb-001',
    'https://lab.example.org/notes/message-broker',
  ]);
  assert.equal(links[2].title, 'Message broker (lab-notes)');
  assert.ok(kids.some((k) => k.type === 'text' && k.value.includes('BB-001 bare, lab:BB-099, note:BB-1')));
  assert.ok(kids.some((k) => k.type === 'text' && k.value === 'a missing one'), 'an unresolved link keeps its text');
  assert.equal(kids.at(-1).type, 'inlineCode');
  assert.equal(warnings.length, 2);
});

test('remark plugin rejoins a reference split into a text directive', () => {
  const plugin = remarkXref({root: EXAMPLE, namespaces: 'registers/identifier-namespaces.csv', onWarn: () => {}});
  const tree = para(
    {type: 'text', value: 'Uses ops'},
    {type: 'textDirective', name: 'BB-024', attributes: {}, children: []},
    {type: 'text', value: ' for sign-in.'},
  );
  plugin(tree, {});
  const kids = tree.children[0].children;
  assert.equal(kids[1].type, 'link');
  assert.equal(kids[1].children[0].value, 'ops:BB-024');
  assert.equal(kids[2].value, ' for sign-in.');
});

test('id routes write redirects and the manifest', () => {
  const outDir = fs.mkdtempSync(path.join(os.tmpdir(), 'xref-out-'));
  const regs = loadRegisters({namespaces: reg('identifier-namespaces.csv')});
  const {manifest, pages} = writeIdRoutes({
    outDir, baseUrl: '/catalogue/', map: new Map([['BB-001', '/blocks/bb-001'], ['AP-001', '/patterns/ap-001#scenarios'], ['bad id', '/x']]),
    self: regs.self, siteName: 'x', siteUrl: 'x',
  });
  assert.equal(pages, 4);
  assert.deepEqual(manifest.ids, {'BB-001': 'blocks/bb-001/', 'AP-001': 'patterns/ap-001/#scenarios'});
  assert.equal(manifest.namespace, 'ex');
  assert.match(fs.readFileSync(path.join(outDir, 'id', 'bb-001', 'index.html'), 'utf8'), /url=\/catalogue\/blocks\/bb-001\//);
  assert.equal(pagePath('/'), '');
});

test('a file-aware local resolver gets the page and may set the tooltip', () => {
  const seen = [];
  const plugin = remarkXref({
    root: EXAMPLE,
    namespaces: 'registers/identifier-namespaces.csv',
    localUrlFor: (id, file) => { seen.push(file.path); return {url: `../blocks/${id}.md`, title: 'Intake gateway'}; },
    onWarn: () => {},
  });
  const tree = para({type: 'text', value: 'See ex:BB-001.'});
  plugin(tree, {path: 'docs/page.md'});
  const link = tree.children[0].children[1];
  assert.equal(link.url, '../blocks/BB-001.md');
  assert.equal(link.title, 'Intake gateway');
  assert.deepEqual(seen, ['docs/page.md']);
});

test('id routes follow the docs plugin routes when localMap asks for them', async () => {
  const allContent = {'docusaurus-plugin-content-docs': {default: {loadedVersions: [{docs: [
    {source: '@site/blocks/bb-001.md', permalink: '/catalogue/blocks/intake/'},
  ]}]}}};
  assert.equal(docRoutes(allContent).get('blocks/bb-001.md'), '/catalogue/blocks/intake/');
  const outDir = fs.mkdtempSync(path.join(os.tmpdir(), 'xref-routes-'));
  const plugin = idRoutesPlugin(
    {siteConfig: {baseUrl: '/catalogue/', url: 'https://example.org', title: 'x'}, siteDir: EXAMPLE},
    {localMap: ({routes}) => new Map([['BB-001', routes.get('blocks/bb-001.md')]])},
  );
  const log = console.log;
  console.log = () => {};
  try {
    await plugin.allContentLoaded({allContent});
    await plugin.postBuild({outDir});
  } finally {
    console.log = log;
  }
  const manifest = JSON.parse(fs.readFileSync(path.join(outDir, 'id', 'index.json'), 'utf8'));
  assert.deepEqual(manifest.ids, {'BB-001': 'blocks/intake/'});
  assert.match(fs.readFileSync(path.join(outDir, 'id', 'BB-001', 'index.html'), 'utf8'), /url=\/catalogue\/blocks\/intake\//);
});

test('check ignores code and reports what cannot resolve', async () => {
  assert.equal(stripCode('a `lab:BB-1` b\n```\nlab:BB-2\n```\nc').includes('lab:'), false);
  const cfg = configure({root: EXAMPLE});
  const lines = [];
  assert.equal(await check(cfg, {offline: true, log: (l) => lines.push(l)}), 0);
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'xref-docs-'));
  fs.writeFileSync(path.join(dir, 'p.md'), 'ex:BB-404 and lab:BB-099 and lab:BB-007\n');
  const bad = configure({root: EXAMPLE});
  bad.bindings.scan = [dir];
  const out = [];
  assert.equal(await check(bad, {offline: true, log: (l) => out.push(l)}), 2);
  assert.match(out.join('\n'), /ex:BB-404 is not an identifier this catalogue publishes/);
  assert.match(out.join('\n'), /lab:BB-099 has no URL/);
});

// ------------------------------------------------------------------ the local register

function tmpRegister() {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'xref-register-'));
  const write = (rel, text) => {
    fs.mkdirSync(path.dirname(path.join(dir, rel)), {recursive: true});
    fs.writeFileSync(path.join(dir, rel), text);
  };
  write('docs/patterns/integration/AP-001-order-intake/index.md', '# AP-001 Order intake\n');
  write('docs/patterns/platform/AP-002-event-backbone/index.md', '# AP-002 Event backbone\n');
  write('docs/guide.md', 'See AP-001.\n');
  write('registers/catalogue.csv', [
    'id,type,name,status,path,url,summary',
    'AP-001,pattern,Order intake,Approved,../docs/patterns/integration/AP-001-order-intake,,"Accepts orders, all channels"',
    'AP-002,pattern,Event backbone,Draft,../docs/patterns/platform/AP-002-event-backbone/index.md,,',
    'AP-003,pattern,Moved away,Draft,../docs/patterns/gone/AP-003-x,,',
    'UC-001,use-case,Track an order,Draft,,https://wiki.example.org/uc-001,',
  ].join('\n') + '\n');
  return dir;
}

test('the register is a local map, for the CLI', () => {
  const dir = tmpRegister();
  const map = registerToMap(path.join(dir, 'registers', 'catalogue.csv'));
  assert.deepEqual([...map.keys()], ['AP-001', 'AP-002', 'AP-003', 'UC-001']);
  assert.equal(map.get('UC-001'), 'https://wiki.example.org/uc-001');
  fs.mkdirSync(path.join(dir, '.agents'));
  fs.writeFileSync(path.join(dir, '.agents', 'skill-bindings.toml'),
    '[suite.cross-reference]\nnamespaces = "../ns.csv"\nlocalRegister = "../registers/catalogue.csv"\n');
  assert.equal(loadLocalMap(dir, readBindings(dir)).size, 4);
});

test('fromRegister links a page to the file relative to it, and url wins', () => {
  const dir = tmpRegister();
  const local = fromRegister('registers/catalogue.csv', {root: dir});
  assert.deepEqual(local.localUrlFor('AP-001', {path: path.join(dir, 'docs', 'guide.md')}),
    {url: './patterns/integration/AP-001-order-intake/index.md', title: 'AP-001 Order intake'});
  assert.equal(local.localUrlFor('AP-002', {path: path.join(dir, 'docs', 'patterns', 'integration', 'AP-001-order-intake', 'index.md')}).url,
    '../../platform/AP-002-event-backbone/index.md');
  assert.equal(local.localUrlFor('AP-003', {path: path.join(dir, 'docs', 'guide.md')}), null, 'a path that names nothing');
  assert.equal(local.localUrlFor('UC-001', {}).url, 'https://wiki.example.org/uc-001');
  assert.equal(local.localUrlFor('AP-001', {path: path.join(dir, 'docs/patterns/integration/AP-001-order-intake/index.md')}), null, 'never the page itself');
  const routes = new Map([['docs/patterns/integration/AP-001-order-intake/index.md', '/patterns/order-intake/']]);
  assert.deepEqual([...local.localMap({routes})], [
    ['AP-001', '/patterns/order-intake/'],
    ['UC-001', 'https://wiki.example.org/uc-001'],
  ]);
});

test('bare identifiers link when asked, only when known, and never in a heading', () => {
  const dir = tmpRegister();
  const local = fromRegister('registers/catalogue.csv', {root: dir});
  const warnings = [];
  const plugin = remarkXref({
    root: EXAMPLE,
    namespaces: 'registers/identifier-namespaces.csv',
    localUrlFor: local.localUrlFor,
    bare: true,
    onWarn: (m) => warnings.push(m),
  });
  const tree = {type: 'root', children: [
    {type: 'heading', depth: 1, children: [{type: 'text', value: 'AP-001 in a heading'}]},
    {type: 'paragraph', children: [{type: 'text', value: 'AP-001, ISO-9001, x-AP-002, ex:AP-002 and ops:BB-024.'}]},
  ]};
  plugin(tree, {path: path.join(dir, 'docs', 'guide.md')});
  assert.equal(tree.children[0].children.length, 1, 'the heading is untouched');
  const links = tree.children[1].children.filter((k) => k.type === 'link');
  assert.deepEqual(links.map((l) => l.children[0].value), ['AP-001', 'ex:AP-002', 'ops:BB-024']);
  assert.equal(links[0].title, 'AP-001 Order intake');
  assert.deepEqual(warnings, []);
  // Without the option a bare identifier stays text, as before.
  const off = remarkXref({root: EXAMPLE, namespaces: 'registers/identifier-namespaces.csv', localUrlFor: local.localUrlFor, onWarn: () => {}});
  const t2 = para({type: 'text', value: 'AP-001 here'});
  off(t2, {path: path.join(dir, 'docs', 'guide.md')});
  assert.equal(t2.children[0].children.length, 1);
});

test('proxy register redirects redirect_on_publish=true to the master and keeps local assumed-port proxies local', () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'xref-proxy-'));
  const nsPath = path.join(dir, 'ns.csv');
  const proxyPath = path.join(dir, 'proxies.csv');
  fs.writeFileSync(nsPath, [
    'namespace,name,self,base_url,url_template,manifest,owner,notes',
    'ai,AI Catalogue,yes,https://ai.example.org/,,id/index.json,AI EA,',
    'ext,Enterprise Catalogue,no,https://ext.example.org/,,id/index.json,Ext EA,',
    'draft,Unpublished Catalogue,no,,,,Draft EA,',
  ].join('\n'));
  fs.writeFileSync(proxyPath, [
    'local_id,local_name,local_path,federation_role,authoritative_ref,authoritative_name,enterprise_domain,enterprise_ea,redirect_on_publish,rationale',
    'SBB-018,Vault,sbbs/sbb-018/index.md,proxy,ext:SBB-SEC-002,HashiCorp Vault,Security,Enterprise EA,true,Exact duplicate',
    'SBB-060,Agent Identity,sbbs/sbb-060/index.md,proxy,ext:SBB-IAM-001,Identity Provider,IAM,Enterprise EA,false,Retain local assumed ports',
    'ABB-099,Pending,abbs/abb-099/index.md,proxy,draft:ABB-001,Draft Master,Core,EA Two,true,No base_url yet so falls back to local',
    'BAD-001,Unknown ns,,proxy,nope:ABB-001,Bad,Core,EA Two,true,Should warn',
  ].join('\n'));

  const regs = loadRegisters({namespaces: nsPath, proxies: proxyPath});
  assert.equal(regs.proxies.size, 3);
  assert.equal(regs.warnings.length, 1);
  assert.match(regs.warnings[0], /namespace "nope" is not in the namespace register/);

  // redirect_on_publish=true + published base_url -> redirects to master
  const redir = regs.proxyRedirectUrl('SBB-018');
  assert.equal(redir.url, 'https://ext.example.org/id/SBB-SEC-002/');
  assert.equal(redir.authoritative, 'ext:SBB-SEC-002');
  // redirect_on_publish=false -> stays local
  assert.equal(regs.proxyRedirectUrl('SBB-060'), null);
  // redirect_on_publish=true but foreign namespace has no base_url yet -> falls back safely to local
  assert.equal(regs.proxyRedirectUrl('ABB-099'), null);

  // id-routes writes external redirect for SBB-018 and local redirects for SBB-060 & ABB-099
  const outDir = path.join(dir, 'build');
  const map = new Map([
    ['SBB-018', '/sbbs/sbb-018'],
    ['SBB-060', '/sbbs/sbb-060'],
    ['ABB-099', '/abbs/abb-099'],
  ]);
  const {manifest} = writeIdRoutes({outDir, baseUrl: '/', map, self: regs.self, siteName: 'AI', siteUrl: 'https://ai.example.org/', regs});
  assert.match(fs.readFileSync(path.join(outDir, 'id', 'SBB-018', 'index.html'), 'utf8'), /https:\/\/ext\.example\.org\/id\/SBB-SEC-002\//);
  assert.match(fs.readFileSync(path.join(outDir, 'id', 'SBB-060', 'index.html'), 'utf8'), /\/sbbs\/sbb-060\//);
  assert.match(fs.readFileSync(path.join(outDir, 'id', 'ABB-099', 'index.html'), 'utf8'), /\/abbs\/abb-099\//);
  assert.equal(manifest.redirects['SBB-018'].url, 'https://ext.example.org/id/SBB-SEC-002/');
  assert.equal(manifest.ids['SBB-060'], 'sbbs/sbb-060/');

  // By default no link lands on a proxy: a proxy's identifier links to the block it stands
  // in for, redirecting or not, and stays plain text while that block has no URL.
  const linked = (options) => {
    const plugin = remarkXref({registers: regs, localMap: () => map, bare: true, onWarn: () => {}, ...options});
    const tree = para({type: 'text', value: 'Uses SBB-018, ai:SBB-018, SBB-060, ai:SBB-060 and ABB-099.'});
    plugin(tree, {path: 'doc.md'});
    return tree.children[0].children.filter((k) => k.type === 'link').map((l) => l.url);
  };
  assert.deepEqual(linked({}), [
    'https://ext.example.org/id/SBB-SEC-002/',
    'https://ext.example.org/id/SBB-SEC-002/',
    'https://ext.example.org/id/SBB-IAM-001/',
    'https://ext.example.org/id/SBB-IAM-001/',
  ]);
  assert.equal(regs.proxyTarget('ABB-099').url, null);
  assert.equal(regs.proxyTarget('AP-001'), null);
  assert.equal(regs.resolve('ai', 'ABB-099', (id) => map.get(id)).url, null);

  // proxyLinks: 'proxy' keeps the proxy page until the proxy redirects.
  assert.deepEqual(linked({proxyLinks: 'proxy'}), [
    'https://ext.example.org/id/SBB-SEC-002/',
    'https://ext.example.org/id/SBB-SEC-002/',
    '/sbbs/sbb-060',
    '/sbbs/sbb-060',
    '/abbs/abb-099',
  ]);
});

test('proxies may come from several registers, one per kind', () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'xref-proxies-'));
  const nsPath = path.join(dir, 'ns.csv');
  fs.writeFileSync(nsPath, [
    'namespace,name,self,base_url,url_template,manifest,owner,notes',
    'ai,AI Catalogue,yes,https://ai.example.org/,,id/index.json,AI EA,',
    'ext,Enterprise Catalogue,no,https://ext.example.org/,,id/index.json,Ext EA,',
  ].join('\n'));
  const head = 'local_id,federation_role,authoritative_ref,redirect_on_publish';
  const abbs = path.join(dir, 'abb-proxies.csv');
  const sbbs = path.join(dir, 'sbb-proxies.csv');
  fs.writeFileSync(abbs, [head, 'ABB-121,proxy,ext:ABB-INT-001,true'].join('\n'));
  fs.writeFileSync(sbbs, [head, 'SBB-018,proxy,ext:SBB-SEC-002,true', 'ABB-121,proxy,ext:ABB-INT-002,true'].join('\n'));
  const regs = loadRegisters({namespaces: nsPath, proxies: [abbs, sbbs]});
  assert.equal(regs.proxies.size, 2);
  assert.equal(regs.proxyRedirectUrl('SBB-018').url, 'https://ext.example.org/id/SBB-SEC-002/');
  assert.equal(regs.proxyRedirectUrl('ABB-121').url, 'https://ext.example.org/id/ABB-INT-001/');
  assert.match(regs.warnings.join('\n'), /skipped ABB-121: duplicate local_id/);
});

test('url_template supports {scheme}, {area}, {area_lower}, {id_lower} and schemeRoutes emits /<scheme>/<id>/', () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'xref-'));
  const nsFile = path.join(dir, 'ns.csv');
  fs.writeFileSync(nsFile, [
    'namespace,name,self,base_url,url_template,manifest,owner,notes',
    'ai,AI Platform,yes,https://ai.example.org/,,id/index.json,AI,',
    'ext,Enterprise,no,https://ext.example.org/,{base_url}{scheme}/{area_lower}/{id_lower}/,id/index.json,EA,',
    'data,Data Platform,no,https://data.example.org/,{base_url}{scheme}/{id}/,id/index.json,Data,',
  ].join('\n'));
  const regs = loadRegisters({namespaces: nsFile});
  assert.equal(regs.warnings.length, 0);
  assert.equal(regs.externalUrl('ext', 'ABB-INT-001'), 'https://ext.example.org/abb/int/abb-int-001/');
  assert.equal(regs.externalUrl('ext', 'SBB-IAM-002'), 'https://ext.example.org/sbb/iam/sbb-iam-002/');
  assert.equal(regs.externalUrl('data', 'ABB-012'), 'https://data.example.org/abb/ABB-012/');

  const outDir = path.join(dir, 'out');
  const {manifest} = writeIdRoutes({
    outDir,
    baseUrl: '/ai/',
    map: new Map([['SBB-060', '/building-blocks/sbbs/SBB-060-agent-identity']]),
    self: regs.self,
    siteName: 'AI',
    siteUrl: 'https://ai.example.org/',
    regs,
    schemeRoutes: true,
  });
  assert.equal(manifest.scheme_template, '{base_url}{scheme}/{id}/');
  assert.ok(fs.existsSync(path.join(outDir, 'sbb', 'SBB-060', 'index.html')));
  assert.ok(fs.existsSync(path.join(outDir, 'sbb', 'sbb-060', 'index.html')));
  assert.ok(fs.existsSync(path.join(outDir, 'id', 'SBB-060', 'index.html')));
});

test('remark-xref linkInlineCode wraps exact-identifier inlineCode pills without touching multi-word code', () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'xref-'));
  const nsFile = path.join(dir, 'ns.csv');
  fs.writeFileSync(nsFile, [
    'namespace,name,self,base_url,url_template,manifest,owner,notes',
    'ai,AI Platform,yes,https://ai.example.org/,,id/index.json,AI,',
    'ext,Enterprise,no,https://ext.example.org/,{base_url}{scheme}/{id}/,id/index.json,EA,',
  ].join('\n'));
  const tree = {
    type: 'root',
    children: [{
      type: 'paragraph',
      children: [
        {type: 'inlineCode', value: 'SBB-060'},
        {type: 'text', value: ' and '},
        {type: 'inlineCode', value: 'ext:SBB-IAM-002'},
        {type: 'text', value: ' not '},
        {type: 'inlineCode', value: 'POST /job/build'},
      ],
    }],
  };
  remarkXref({
    namespaces: nsFile,
    localUrlFor: (id) => (id === 'SBB-060' ? '/sbbs/sbb-060' : null),
    bare: true,
    linkInlineCode: true,
  })(tree, {});
  const kids = tree.children[0].children;
  assert.equal(kids[0].type, 'link');
  assert.equal(kids[0].url, '/sbbs/sbb-060');
  assert.equal(kids[2].type, 'link');
  assert.equal(kids[2].url, 'https://ext.example.org/sbb/SBB-IAM-002/');
  assert.equal(kids[4].type, 'inlineCode');
});

test('cache-key changes when a register or the local map changes, and folds into a cache that is on', () => {
  const cacheKeyPlugin = require('../scripts/docusaurus/cache-key.cjs');
  const {cacheKey, foldCacheKey} = cacheKeyPlugin;
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'xref-cache-'));
  const ns = path.join(dir, 'ns.csv');
  const head = 'namespace,name,self,base_url,url_template,manifest,owner,notes';
  fs.writeFileSync(ns, [head, 'ai,AI,yes,,,,,', 'ext,Ext,no,,,,,'].join('\n'));
  const opts = {namespaces: 'ns.csv', proxies: ['missing.csv'], localMap: () => new Map([['ABB-001', '/abbs/abb-001']])};

  const before = cacheKey(opts, dir);
  assert.match(before, /^[0-9a-f]{16}$/);
  assert.equal(cacheKey(opts, dir), before, 'stable for the same inputs');

  fs.writeFileSync(ns, [head, 'ai,AI,yes,,,,,', 'ext,Ext,no,https://ext.example.org/,,,,'].join('\n'));
  const published = cacheKey(opts, dir);
  assert.notEqual(published, before, 'a base_url being set changes the key');

  fs.writeFileSync(path.join(dir, 'missing.csv'), 'local_id,authoritative_ref\n');
  assert.notEqual(cacheKey(opts, dir), published, 'a register appearing changes the key');

  const moved = {...opts, localMap: () => new Map([['ABB-001', '/abbs/moved']])};
  assert.notEqual(cacheKey(moved, dir), cacheKey(opts, dir), 'a page moving changes the key');

  const config = {cache: {type: 'filesystem', version: '3.10'}, experiments: {cache: {version: 'r1'}}};
  foldCacheKey(config, 'abc');
  assert.equal(config.cache.version, '3.10-xref-abc');
  assert.equal(config.experiments.cache.version, 'r1-xref-abc');
  const off = {cache: false};
  foldCacheKey(off, 'abc');
  assert.equal(off.cache, false, 'a cache that is off stays off');

  const plugin = cacheKeyPlugin({siteDir: dir}, opts);
  assert.equal(plugin.name, 'cross-reference-cache-key');
  const cfg = {cache: {version: 'v'}};
  assert.deepEqual(plugin.configureWebpack(cfg), {});
  assert.equal(cfg.cache.version, `v-xref-${cacheKey(opts, dir)}`);
});

test('each catalogue keeps its own identifier scheme through id_pattern', () => {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'xref-'));
  fs.writeFileSync(path.join(dir, 'ns.csv'), [
    'namespace,name,self,base_url,url_template,id_pattern,manifest,owner,notes',
    'ex,Example,yes,https://e.org/,,,,,',
    'ops,Ops,no,https://o.org/,{base_url}svc/{id}/,svc-[0-9]{2},,,',
    'sec,Sec,no,https://s.org/,,GSC-[0-9]{3},,,',
    'bad,Bad,no,https://b.org/,,[unclosed,,,',
  ].join('\n'));
  fs.writeFileSync(path.join(dir, 'ids.csv'), 'namespace,id,name,repository,url,notes\nsec,BB-001,x,y,https://s.org/x,\nsec,GSC-001,Control,y,https://s.org/gsc-001,\n');
  fs.writeFileSync(path.join(dir, 'schemes.csv'), 'prefix\nBB\n');
  const regs = loadRegisters({namespaces: path.join(dir, 'ns.csv'), external: path.join(dir, 'ids.csv'), schemes: path.join(dir, 'schemes.csv')});
  assert.ok(!regs.namespaces.has('bad'));
  assert.match(regs.warnings.join('\n'), /"bad": id_pattern is not a valid regular expression/);
  assert.match(regs.warnings.join('\n'), /sec:BB-001: not an identifier of sec/);
  assert.ok(regs.ids.has('sec:GSC-001'));

  const {findReferences} = require('../scripts/lib/registers.cjs');
  const hits = findReferences('See ops:svc-12, sec:GSC-001. Not sec:BB-001 or ops:SVC-12.', regs).map((h) => h[0]);
  assert.deepEqual(hits, ['ops:svc-12', 'sec:GSC-001']);
  assert.equal(regs.resolve('ops', 'svc-12').url, 'https://o.org/svc/svc-12/');
});

test('syncRegistry pulls central registers, preserves self = yes, filters own external rows and detects drift', async () => {
  const {syncRegistry} = require('../scripts/lib/sync.cjs');
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'xref-sync-'));
  const central = path.join(root, 'central');
  const local = path.join(root, 'local');
  fs.mkdirSync(central, {recursive: true});
  fs.mkdirSync(local, {recursive: true});

  fs.writeFileSync(path.join(central, 'identifier-namespaces.csv'), [
    'namespace,name,self,base_url,url_template,manifest,owner,notes',
    'ops,Operations,yes,https://ops.example.org/,,id/index.json,Team A,',
    'lib,Library,no,https://lib.example.org/,,id/index.json,Team B,',
    'ext,External,no,,,,,',
  ].join('\n') + '\n');
  fs.writeFileSync(path.join(central, 'external-identifiers.csv'), [
    'namespace,id,name,repository,url,notes',
    'lib,DOC-001,Guide,lib-repo,https://lib.example.org/doc-001,',
    'ext,NOTE-002,Note,ext-repo,https://ext.example.org/note-002,',
  ].join('\n') + '\n');

  const localNs = path.join(local, 'identifier-namespaces.csv');
  const localExt = path.join(local, 'external-identifiers.csv');
  fs.writeFileSync(localNs, [
    'namespace,name,self,base_url,url_template,manifest,owner,notes',
    'lib,Library,yes,https://lib.example.org/,,id/index.json,Team B,',
  ].join('\n') + '\n');

  const drift = await syncRegistry({namespacesFile: localNs, externalFile: localExt, source: central, check: true});
  assert.equal(drift.changed, true);
  assert.equal(drift.selfNamespace, 'lib');
  assert.equal(drift.files[0].status, 'drifted');
  assert.equal(drift.files[1].status, 'missing');

  const applied = await syncRegistry({namespacesFile: localNs, externalFile: localExt, source: central, check: false});
  assert.equal(applied.changed, true);
  const regs = loadRegisters({namespaces: localNs, external: localExt});
  assert.deepEqual(regs.warnings, []);
  assert.equal(regs.self.namespace, 'lib');
  assert.equal(regs.namespaces.get('ops').self, false);
  assert.ok(!regs.ids.has('lib:DOC-001'), 'own namespace rows filtered out of external-identifiers.csv');
  assert.ok(regs.ids.has('ext:NOTE-002'));

  const clean = await syncRegistry({namespacesFile: localNs, externalFile: localExt, source: central, check: true});
  assert.equal(clean.changed, false);
  assert.deepEqual(clean.files.map((f) => f.status), ['in-sync', 'in-sync']);
});

test('fromFrontmatter discovers identifiers and former_ids, and combineLocal merges with fromRegister', () => {
  const {fromFrontmatter, combineLocal} = require('../scripts/lib/discover.cjs');
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'xref-fm-'));
  fs.mkdirSync(path.join(dir, 'docs', 'notes'), {recursive: true});
  fs.mkdirSync(path.join(dir, 'registers'), {recursive: true});
  fs.writeFileSync(path.join(dir, 'registers', 'schemes.csv'), 'prefix\nDOC\nOLD\nREG\n');
  fs.writeFileSync(path.join(dir, 'registers', 'catalogue.csv'), 'id,name,path\nREG-001,Registered Page,../docs/notes/reg.md\n');
  fs.writeFileSync(path.join(dir, 'docs', 'notes', 'reg.md'), '---\ntitle: Registered\n---\nBody\n');
  fs.writeFileSync(path.join(dir, 'docs', 'notes', 'item.md'), [
    '---',
    'title: "Item One"',
    'id_code: DOC-001',
    'former_ids: [OLD-009]',
    '---',
    '# Item One',
  ].join('\n'));
  fs.writeFileSync(path.join(dir, 'docs', 'notes', 'caller.md'), '# Caller\n');

  const fm = fromFrontmatter({root: dir, scan: ['docs'], fields: ['id_code'], schemes: 'registers/schemes.csv'});
  const regSrc = fromRegister('registers/catalogue.csv', {root: dir});
  const combined = combineLocal(regSrc, fm);

  const caller = {path: path.join(dir, 'docs', 'notes', 'caller.md')};
  assert.deepEqual(combined.localUrlFor('DOC-001', caller), {url: './item.md', title: 'DOC-001 Item One'});
  assert.deepEqual(combined.localUrlFor('OLD-009', caller), {url: './item.md', title: 'OLD-009 Item One'});
  assert.deepEqual(combined.localUrlFor('REG-001', caller), {url: './reg.md', title: 'REG-001 Registered Page'});
  assert.equal(combined.localUrlFor('DOC-001', {path: path.join(dir, 'docs', 'notes', 'item.md')}), null);

  const routes = new Map([
    ['docs/notes/item.md', '/notes/item/'],
    ['docs/notes/reg.md', '/notes/reg/'],
  ]);
  const map = combined.localMap({routes});
  assert.equal(map.get('DOC-001'), '/notes/item/');
  assert.equal(map.get('OLD-009'), '/notes/item/');
  assert.equal(map.get('REG-001'), '/notes/reg/');
});

test('id-routes supports alias folders and bare-scheme index redirects', () => {
  const outDir = fs.mkdtempSync(path.join(os.tmpdir(), 'xref-alias-'));
  const {manifest} = writeIdRoutes({
    outDir,
    baseUrl: '/site/',
    map: new Map([['DOC-001', '/docs/doc-001/']]),
    siteName: 'Example',
    siteUrl: 'https://example.org/site/',
    aliases: [{scheme: 'doc', folder: 'documents'}],
    indexes: [{folder: 'doc', target: 'docs/'}],
  });
  assert.equal(manifest.count, 1);
  assert.ok(fs.existsSync(path.join(outDir, 'documents', 'DOC-001', 'index.html')));
  assert.ok(fs.existsSync(path.join(outDir, 'documents', 'doc-001', 'index.html')));
  const idxHtml = fs.readFileSync(path.join(outDir, 'doc', 'index.html'), 'utf-8');
  assert.match(idxHtml, /\/site\/docs\//);
});

test('xref CLI supports dump and manifest with localFrontmatter binding', async () => {
  const {main} = require('../scripts/xref.cjs');
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'xref-cli-'));
  fs.mkdirSync(path.join(dir, '.agents'), {recursive: true});
  fs.mkdirSync(path.join(dir, 'registers'), {recursive: true});
  fs.mkdirSync(path.join(dir, 'docs'), {recursive: true});
  fs.writeFileSync(path.join(dir, 'registers', 'ns.csv'), 'namespace,name,self,base_url,url_template,manifest,owner,notes\nex,Example,yes,https://ex.example.org/,,id/index.json,Owner,\n');
  fs.writeFileSync(path.join(dir, 'docs', 'a.md'), '---\nid_code: DOC-010\ntitle: Alpha\n---\n');
  fs.writeFileSync(path.join(dir, '.agents', 'skill-bindings.toml'), [
    '[suite.cross-reference]',
    'namespaces = "../registers/ns.csv"',
    'localFrontmatter = ["id_code"]',
    'scan = ["../docs"]',
  ].join('\n'));
  const outManifest = path.join(dir, 'out', 'index.json');
  const code = await main(['manifest', '--root', dir, '--out', outManifest]);
  assert.equal(code, 0);
  const json = JSON.parse(fs.readFileSync(outManifest, 'utf-8'));
  assert.equal(json.namespace, 'ex');
  assert.equal(json.count, 1);
  assert.equal(json.ids['DOC-010'], 'docs/a.md/');
});
