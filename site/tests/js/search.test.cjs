// Search and install logic of the browser scripts, run with `node --test` (no packages).
// AC-5..AC-9, AC-11, AC-13, AC-14, AC-16, AC-21, AC-22, AC-25, AC-33, 6.7, 6.8, 9.2.
'use strict';
const test = require('node:test');
const assert = require('node:assert/strict');
const path = require('node:path');
const fs = require('node:fs');

const STATIC = path.join(__dirname, '..', '..', 'static');
const MiniSearch = require(path.join(STATIC, 'vendor', 'minisearch.js'));
const S = require(path.join(STATIC, 'search-core.js'));
const C = require(path.join(STATIC, 'common.js'));

function card(type, name, desc, body, plugin) {
  plugin = plugin || 'p';
  const inv = { plugin: name + '@m', skill: '/' + plugin + ':' + name, agent: plugin + ':' + name, command: '/' + plugin + ':' + name, hook: name, bin: name }[type];
  return { id: type + ':' + plugin + ':' + name, type, plugin, name, inv, desc: desc || '', body: body || '', url: '' };
}

const INDEX = {
  plugins: [{ name: 'p' }, { name: 'q' }],
  cards: [
    card('plugin', 'p', 'The p plugin.'),
    card('skill', 'code-review', 'Looks at diffs.'),
    card('skill', 'deploy', 'Ships builds after a code review.'),
    card('skill', 'notes', 'Takes notes.', 'Mentions review in the body only.'),
    card('agent', 'reviewer', 'Read-only reviewer of code.'),
    card('agent', 'planner', 'Plans work.', 'Writes the implementation plan.'),
    card('command', 'ship', 'Ship the branch.'),
    card('bin', 'p-lint', 'Lint files.'),
    card('skill', 'q-only', 'A skill of plugin q about linting.', '', 'q')
  ],
  docs: [
    { id: 'doc:README.md', path: 'README.md', url: 'u1', plugin: '', text: 'Intro. How to review code with the reviewer agent, then deploy.' },
    { id: 'doc:plugins/q/docs/x.md', path: 'plugins/q/docs/x.md', url: 'u2', plugin: 'q', text: 'Kubernetes rollout notes.' }
  ]
};

const engine = S.createEngine(MiniSearch, INDEX);
const run = (q, types, plugins) => S.search(engine, { q, types: types || [], plugins: plugins || [] });
const names = (r) => r.cards.map((c) => c.type + ':' + c.name);

test('AC-5 a name match ranks above a description match, which ranks above a body match', () => {
  const r = run('review');
  const order = names(r);
  assert.ok(order.indexOf('skill:code-review') < order.indexOf('skill:deploy'), order.join());
  assert.ok(order.indexOf('agent:reviewer') < order.indexOf('skill:deploy'), order.join());
  assert.ok(order.indexOf('skill:deploy') < order.indexOf('skill:notes'), order.join());
});

test('AC-6 filler words are ignored: same results in the same order', () => {
  const a = run('I need a skill for reviewing code');
  const b = run('skill reviewing code');
  assert.deepEqual(names(a), names(b));
  assert.deepEqual(a.docs.map((d) => d.doc.id), b.docs.map((d) => d.doc.id));
  assert.deepEqual(a.parsed.ignored, ['I need a', 'for']);
  assert.ok(names(a).length > 0);
  for (const q of ['I want something to review', 'looking for review', 'we need the review']) {
    assert.deepEqual(names(run(q)), names(run('review')), q);
  }
});

test('AC-7 a type word puts that type first and need not appear in the text', () => {
  const r = run('code agents');
  assert.equal(r.cards[0].type, 'agent');
  assert.deepEqual(r.parsed.types, ['agent']);
  assert.deepEqual(r.parsed.terms, ['code']);
  const plain = run('code');
  assert.notEqual(plain.cards[0].type, 'agent'); // without the type word an agent is not first
  // Only a type word: the cards of that type.
  assert.deepEqual(names(run('skills')), ['skill:code-review', 'skill:deploy', 'skill:notes', 'skill:q-only']);
});

test('AC-8 one letter off for words of 5+ letters, prefixes for words of 3+ letters', () => {
  assert.ok(names(run('reviewr')).includes('agent:reviewer')); // one letter missing
  assert.ok(names(run('reviewxr')).includes('agent:reviewer')); // one letter changed
  assert.ok(names(run('plannerr')).includes('agent:planner')); // one letter added
  assert.ok(names(run('dep')).includes('skill:deploy')); // 3-letter prefix
  assert.deepEqual(names(run('de')), []); // 2 letters: no prefix match
  assert.deepEqual(names(run('shap')), []); // 4 letters, one off: no fuzzy match
});

test('AC-9 docs matches come with path, link and an excerpt with marked words', () => {
  const r = run('review code');
  const doc = r.docs.find((d) => d.doc.path === 'README.md');
  assert.ok(doc);
  assert.equal(doc.doc.url, 'u1');
  const marked = doc.segments.filter((s) => s.mark).map((s) => s.text.toLowerCase());
  assert.ok(marked.includes('review') && marked.includes('code'), JSON.stringify(doc.segments));
  assert.equal(doc.segments.map((s) => s.text).join(''), doc.doc.text);
});

test('AC-9 excerpt is a window around the first match, as data not HTML', () => {
  const text = 'a '.repeat(200) + 'target <b>word</b> ' + 'z '.repeat(200);
  const segs = S.excerpt(text, ['target']);
  assert.equal(segs[0].text, '… ');
  assert.ok(segs.some((s) => s.mark && s.text === 'target'));
  assert.ok(segs.some((s) => s.text.includes('<b>word</b>'))); // left as text for a text node
});

test('AC-11 type and plugin filters, with and without a query', () => {
  assert.deepEqual(names(run('', ['agent'])), ['agent:planner', 'agent:reviewer']);
  assert.deepEqual(names(run('review', ['agent'])), ['agent:reviewer']);
  assert.deepEqual(names(run('', [], ['q'])), ['skill:q-only']);
  assert.deepEqual(names(run('', ['skill', 'bin'], ['p'])), ['skill:code-review', 'skill:deploy', 'skill:notes', 'bin:p-lint']);
  assert.deepEqual(run('kubernetes', [], ['p']).docs, []); // a plugin filter also narrows the files
});

test('AC-13 and AC-14 query and filters round-trip through the URL', () => {
  const state = { q: 'reviewing code', types: ['skill', 'agent'], plugins: ['q'] };
  const qs = S.writeState(state, false);
  assert.equal(qs, '?q=reviewing+code&type=skill&type=agent&plugin=q');
  assert.deepEqual(S.readState(qs, ['p', 'q']), state);
  assert.equal(S.writeState({ q: '  ', types: [], plugins: [] }, false), '');
  assert.equal(S.writeState({ q: 'x', types: [], plugins: [] }, true), '?q=x&theme=light');
});

test('9.2 unknown types and plugins in the URL are ignored', () => {
  const s = S.readState('?q=%3Cimg%20src%3Dx%3E&type=skill&type=evil&type=__proto__&plugin=nope&plugin=p', ['p']);
  assert.deepEqual(s, { q: '<img src=x>', types: ['skill'], plugins: ['p'] });
});

test('AC-16 nothing matched', () => {
  const r = run('zzzzqqq');
  assert.equal(r.mode, 'empty');
  assert.equal(run('ship', ['hook']).mode, 'empty'); // a type filter narrows the cards; no doc says ship
  assert.equal(run('code', ['hook']).mode, 'results'); // the docs still match
});

test('6.7 a query of only filler words shows the start page', () => {
  assert.equal(run('I need a').mode, 'start');
  assert.equal(run('   ').mode, 'start');
  assert.equal(run('').mode, 'start');
});

test('6.8 only the first 200 characters of a query are used', () => {
  const q = 'x'.repeat(199) + ' deploy';
  assert.equal(S.parseQuery(q).text.length, 200);
  assert.deepEqual(S.parseQuery(q).terms, ['x'.repeat(199)]);
  assert.equal(S.readState('?q=' + 'y'.repeat(300), []).q.length, 200);
});

test('AC-21 AC-22 install lines per scope (5.2)', () => {
  const src = 'https://github.com/hack0xield/claude-sdd-marketplace.git';
  assert.equal(C.installLines(src, 'claude-sdd', [], 'project'), 'claude plugin marketplace add ' + src + ' --scope project');
  assert.equal(
    C.installLines(src, 'claude-sdd', ['sdd'], 'project'),
    'claude plugin marketplace add ' + src + ' --scope project\nclaude plugin install sdd@claude-sdd --scope project'
  );
  assert.equal(
    C.installLines(src, 'claude-sdd', ['sdd', 'x'], 'user'),
    'claude plugin marketplace add ' + src + '\nclaude plugin install sdd@claude-sdd\nclaude plugin install x@claude-sdd'
  );
});

test('AC-25 settings fragment for the ticked plugins', () => {
  const src = 'https://github.com/hack0xield/claude-sdd-marketplace.git';
  assert.deepEqual(JSON.parse(C.settingsFragment(src, 'claude-sdd', ['sdd'])), {
    extraKnownMarketplaces: { 'claude-sdd': { source: { source: 'git', url: src } } },
    enabledPlugins: { 'sdd@claude-sdd': true }
  });
  assert.deepEqual(JSON.parse(C.settingsFragment(src, 'claude-sdd', [])).enabledPlugins, {});
});

test('AC-33 internal links carry ?theme=light; outside links are left alone', () => {
  const base = 'https://hack0xield.github.io/claude-sdd-marketplace/sdd/';
  assert.equal(C.themeHref('skill/implement/', base, true), '/claude-sdd-marketplace/sdd/skill/implement/?theme=light');
  assert.equal(C.themeHref('../?q=x#search', base, true), '/claude-sdd-marketplace/?q=x&theme=light#search');
  assert.equal(C.themeHref('/claude-sdd-marketplace/?theme=light', base, false), '/claude-sdd-marketplace/');
  assert.equal(C.themeHref('https://github.com/x', base, true), null);
  assert.equal(C.themeHref('#top', base, true), null);
});

test('the built fixture index: the user-story query', { skip: !process.env.CATALOG_INDEX }, () => {
  const index = JSON.parse(fs.readFileSync(process.env.CATALOG_INDEX, 'utf8'));
  const e = S.createEngine(MiniSearch, index);
  const a = S.search(e, { q: 'I need a skill for reviewing code', types: [], plugins: [] });
  const b = S.search(e, { q: 'skill reviewing code', types: [], plugins: [] });
  assert.deepEqual(a.cards.map((c) => c.id), b.cards.map((c) => c.id));
  assert.equal(a.cards[0].id, 'skill:alpha:review-code');
  assert.ok(a.docs.some((d) => d.doc.path === 'plugins/alpha/docs/guide.md'));
});
