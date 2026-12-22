/* Search logic with no DOM (AC-5..AC-14, AC-16, 6.7, 6.8, 9.2). Loaded by the search page and by the Node tests. */
(function (root, factory) {
  'use strict';
  var api = factory();
  if (typeof module === 'object' && module.exports) module.exports = api;
  else root.CatalogSearch = api;
})(this, function () {
  'use strict';

  var MAX_QUERY = 200; // 6.8
  var TYPES = ['plugin', 'skill', 'agent', 'command', 'hook', 'bin'];
  var TYPE_ORDER = { plugin: 0, skill: 1, agent: 2, command: 3, hook: 4, bin: 5 };
  var TYPE_LABEL = { plugin: 'Plugin', skill: 'Skill', agent: 'Agent', command: 'Command', hook: 'Hook', bin: 'Bin' };
  var TYPE_PLURAL = { plugin: 'Plugins', skill: 'Skills', agent: 'Agents', command: 'Commands', hook: 'Hooks', bin: 'Bin commands' };
  var MAX_DOCS = 10;

  // AC-6: pronouns, articles, prepositions, conjunctions, and the verbs of asking for something.
  var FILLER = new Set((
    "i i'm im me my mine myself we we're us our ours you your yours it its it's they them their he she him her " +
    'a an the this that these those some any something anything one ' +
    'for to of in on at with by from about into onto over under up out as via per than then ' +
    'and or but so if when while ' +
    'need needs needed needing want wants wanted wanting would like looking look looks find finding get getting ' +
    'help helps helping please can could should will shall may might must is am are was were be been being ' +
    'do does did have has had got which what who whom how where there here thing things way ways'
  ).split(' '));

  // AC-7: a type name or its plural.
  var TYPE_WORDS = {
    plugin: 'plugin', plugins: 'plugin', skill: 'skill', skills: 'skill', agent: 'agent', agents: 'agent',
    subagent: 'agent', subagents: 'agent', command: 'command', commands: 'command', hook: 'hook', hooks: 'hook',
    bin: 'bin', bins: 'bin'
  };

  var WORD = /[\p{L}\p{N}]+(?:'[\p{L}]+)*/gu;

  /** Split a query into words, each marked filler, type or term. */
  function parseQuery(raw) {
    var text = String(raw || '').slice(0, MAX_QUERY);
    var tokens = [];
    var m;
    var re = new RegExp(WORD.source, 'gu');
    var norm = text.replace(/[‘’]/g, "'");
    while ((m = re.exec(norm)) !== null) {
      var word = m[0];
      var lower = word.toLowerCase();
      var kind = FILLER.has(lower) ? 'filler' : (TYPE_WORDS[lower] ? 'type' : 'term');
      tokens.push({ word: text.substr(m.index, word.length), lower: lower, kind: kind });
    }
    var terms = [];
    var types = [];
    var ignored = [];
    var run = [];
    for (var i = 0; i < tokens.length; i++) {
      var t = tokens[i];
      if (t.kind === 'filler') { run.push(t.word); continue; }
      if (run.length) { ignored.push(run.join(' ')); run = []; }
      if (t.kind === 'type') { if (types.indexOf(TYPE_WORDS[t.lower]) < 0) types.push(TYPE_WORDS[t.lower]); }
      else if (terms.indexOf(t.lower) < 0) terms.push(t.lower);
    }
    if (run.length) ignored.push(run.join(' '));
    return { text: text, tokens: tokens, terms: terms, types: types, ignored: ignored };
  }

  /** A light suffix stemmer, so "reviewing" also finds "reviewer" (by prefix of "review"). */
  function stem(word) {
    var suffixes = ['ings', 'ing', 'ers', 'er', 'ies', 'ied', 'ed', 'es', 's'];
    for (var i = 0; i < suffixes.length; i++) {
      var s = suffixes[i];
      if (word.length - s.length >= 4 && word.slice(-s.length) === s) return word.slice(0, -s.length);
    }
    return word;
  }

  // AC-8: a word of 3+ letters matches as a prefix; a word of 5+ letters matches at one letter's difference.
  var OPTIONS = {
    prefix: function (term) { return term.length >= 3; },
    fuzzy: function (term) { return term.length >= 5 ? 1 : false; },
    maxFuzzy: 1
  };

  // AC-5: name (and invocation) above description above body.
  var FIELD_TIER = { name: 0, inv: 0, desc: 1, body: 2 };

  function createEngine(MiniSearch, index) {
    var cards = new MiniSearch({ fields: ['name', 'inv', 'desc', 'body'], idField: 'id' });
    cards.addAll(index.cards);
    var docs = new MiniSearch({ fields: ['path', 'text'], idField: 'id' });
    docs.addAll(index.docs);
    var byId = {};
    index.cards.forEach(function (c) { byId[c.id] = c; });
    var docById = {};
    index.docs.forEach(function (d) { docById[d.id] = d; });
    return { cards: cards, docs: docs, byId: byId, docById: docById, index: index };
  }

  function queryTree(terms) {
    return {
      combineWith: 'OR',
      queries: terms.map(function (t) {
        var s = stem(t);
        return s !== t ? { combineWith: 'OR', queries: [t, s] } : t;
      })
    };
  }

  function byStartOrder(a, b) {
    return (TYPE_ORDER[a.type] - TYPE_ORDER[b.type]) || cmp(a.name.toLowerCase(), b.name.toLowerCase()) || cmp(a.plugin, b.plugin);
  }

  function cmp(a, b) { return a < b ? -1 : (a > b ? 1 : 0); }

  function passes(card, state) {
    return (!state.types.length || state.types.indexOf(card.type) >= 0) &&
      (!state.plugins.length || state.plugins.indexOf(card.plugin) >= 0);
  }

  /**
   * Run a search. state = {q, types[], plugins[]}.
   * Returns {mode: 'start'|'results'|'empty', parsed, cards: [card], docs: [{doc, segments}]}.
   */
  function search(engine, state) {
    var parsed = parseQuery(state.q);
    var filtered = state.types.length > 0 || state.plugins.length > 0;
    if (!parsed.terms.length && !parsed.types.length && !filtered) {
      return { mode: 'start', parsed: parsed, cards: [], docs: [] }; // AC-17, 6.7
    }
    var cards;
    var docs = [];
    if (!parsed.terms.length) {
      // Only type words and/or filters: every card that fits, wanted types first, in start order.
      cards = engine.index.cards.filter(function (c) {
        return passes(c, state) && (!parsed.types.length || parsed.types.indexOf(c.type) >= 0);
      }).sort(byStartOrder);
    } else {
      var tree = queryTree(parsed.terms);
      var hits = engine.cards.search(tree, OPTIONS);
      var ranked = [];
      hits.forEach(function (hit) {
        var card = engine.byId[hit.id];
        if (!card || !passes(card, state)) return;
        var tier = 3;
        Object.keys(hit.match).forEach(function (term) {
          hit.match[term].forEach(function (field) { tier = Math.min(tier, FIELD_TIER[field]); });
        });
        var matchedTerms = parsed.terms.filter(function (t) {
          var s = stem(t);
          return hit.queryTerms.indexOf(t) >= 0 || hit.queryTerms.indexOf(s) >= 0;
        }).length;
        ranked.push({ card: card, wanted: parsed.types.indexOf(card.type) >= 0 ? 0 : 1, tier: tier, terms: matchedTerms, score: hit.score });
      });
      ranked.sort(function (a, b) {
        return (a.wanted - b.wanted) || (a.tier - b.tier) || (b.terms - a.terms) || (b.score - a.score) || byStartOrder(a.card, b.card);
      });
      cards = ranked.map(function (r) { return r.card; });

      engine.docs.search(tree, OPTIONS).forEach(function (hit) {
        var doc = engine.docById[hit.id];
        if (!doc || (state.plugins.length && state.plugins.indexOf(doc.plugin) < 0)) return;
        if (docs.length < MAX_DOCS) docs.push({ doc: doc, segments: excerpt(doc.text, hit.terms) });
      });
    }
    var mode = cards.length || docs.length ? 'results' : 'empty'; // AC-16
    return { mode: mode, parsed: parsed, cards: cards, docs: docs };
  }

  function escapeRe(s) { return s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'); }

  /**
   * An excerpt of `text` around the first matched word, as [{text, mark}] segments (AC-9).
   * Built as data, never as HTML: the page puts each segment in a text node or a <mark>.
   */
  function excerpt(text, terms, width) {
    width = width || 220;
    var words = (terms || []).filter(Boolean).slice().sort(function (a, b) { return b.length - a.length; });
    if (!words.length) return [{ text: text.slice(0, width), mark: false }];
    var re = new RegExp('(?<![\\p{L}\\p{N}])(' + words.map(escapeRe).join('|') + ')(?![\\p{L}\\p{N}])', 'giu');
    var first = re.exec(text);
    var at = first ? first.index : 0;
    var start = Math.max(0, at - 70);
    if (start > 0) { var sp = text.indexOf(' ', start); if (sp >= 0 && sp < at) start = sp + 1; }
    var end = Math.min(text.length, start + width);
    if (end < text.length) { var back = text.lastIndexOf(' ', end); if (back > at) end = back; }
    var slice = text.slice(start, end);
    var out = [];
    if (start > 0) out.push({ text: '… ', mark: false });
    var last = 0;
    var m;
    re.lastIndex = 0;
    while ((m = re.exec(slice)) !== null) {
      if (m.index > last) out.push({ text: slice.slice(last, m.index), mark: false });
      out.push({ text: m[0], mark: true });
      last = m.index + m[0].length;
    }
    if (last < slice.length) out.push({ text: slice.slice(last), mark: false });
    if (end < text.length) out.push({ text: ' …', mark: false });
    return out;
  }

  /** Read the search state from a URL query string; unknown types and plugins are dropped (9.2). */
  function readState(search, knownPlugins) {
    var params = new URLSearchParams(search || '');
    var keep = function (values, known) {
      var out = [];
      values.forEach(function (v) { if (known.indexOf(v) >= 0 && out.indexOf(v) < 0) out.push(v); });
      return out;
    };
    return {
      q: (params.get('q') || '').slice(0, MAX_QUERY),
      types: keep(params.getAll('type'), TYPES),
      plugins: keep(params.getAll('plugin'), knownPlugins || [])
    };
  }

  /** The URL query string for a search state (AC-13). `light` keeps the theme (AC-33). */
  function writeState(state, light) {
    var params = new URLSearchParams();
    if (state.q && state.q.trim()) params.set('q', state.q);
    state.types.forEach(function (t) { params.append('type', t); });
    state.plugins.forEach(function (p) { params.append('plugin', p); });
    if (light) params.set('theme', 'light');
    var s = params.toString();
    return s ? '?' + s : '';
  }

  /** The heading and note above the results, as plain strings (the page sets them as text). */
  function summary(result, state) {
    var n = result.cards.length;
    var parts = { count: n + (n === 1 ? ' card' : ' cards'), terms: result.parsed.terms.join(' '), notes: [] };
    if (result.parsed.types.length) {
      var labels = result.parsed.types.map(function (t) { return TYPE_PLURAL[t]; });
      parts.notes.push(labels.join(' and ') + ' first, since the query names ' + result.parsed.types.join(' and ') + '.');
    }
    if (state.types.length) parts.notes.push('Only ' + state.types.map(function (t) { return TYPE_PLURAL[t].toLowerCase(); }).join(', ') + '.');
    if (state.plugins.length) parts.notes.push('Only plugin ' + state.plugins.join(', ') + '.');
    return parts;
  }

  return {
    MAX_QUERY: MAX_QUERY,
    TYPES: TYPES,
    TYPE_LABEL: TYPE_LABEL,
    TYPE_PLURAL: TYPE_PLURAL,
    FILLER: FILLER,
    parseQuery: parseQuery,
    stem: stem,
    createEngine: createEngine,
    search: search,
    excerpt: excerpt,
    readState: readState,
    writeState: writeState,
    summary: summary
  };
});
