/* The search page: connects CatalogSearch to the DOM. The query is only ever set as text (9.2). */
(function () {
  'use strict';
  var S = window.CatalogSearch;
  var C = window.CatalogCommon;

  var input = document.getElementById('q');
  var clearBtn = document.getElementById('clear');
  var startEls = document.querySelectorAll('[data-start]');
  var results = document.getElementById('results');
  var heading = document.getElementById('rh');
  var note = document.getElementById('results-note');
  var grid = document.getElementById('results-grid');
  var docsBox = document.getElementById('docs');
  var docsList = document.getElementById('docs-list');
  var docsCount = document.getElementById('docs-count');
  var empty = document.getElementById('empty');
  var emptyNote = document.getElementById('empty-note');
  var live = document.getElementById('live');

  var engine = null;
  var knownPlugins = [];
  var state = S.readState(location.search, []);
  var cardNodes = {};

  // One node per card, taken from the start page and the plugin-card pool, cloned into results.
  document.querySelectorAll('#start .grid .card[data-id]').forEach(function (n) { cardNodes[n.getAttribute('data-id')] = n; });
  var pool = document.getElementById('card-pool');
  if (pool) pool.content.querySelectorAll('.card[data-id]').forEach(function (n) { cardNodes[n.getAttribute('data-id')] = n; });

  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text !== undefined) e.textContent = text;
    return e;
  }

  function syncControls() {
    if (input.value !== state.q) input.value = state.q;
    document.querySelectorAll('[data-filter-type]').forEach(function (b) {
      b.setAttribute('aria-pressed', String(state.types.indexOf(b.getAttribute('data-filter-type')) >= 0));
    });
    document.querySelectorAll('[data-filter-plugin]').forEach(function (b) {
      b.setAttribute('aria-pressed', String(state.plugins.indexOf(b.getAttribute('data-filter-plugin')) >= 0));
    });
    clearBtn.hidden = !(state.q || state.types.length || state.plugins.length);
  }

  function writeUrl() {
    var qs = S.writeState(state, C.isLight());
    var next = location.pathname + qs + location.hash;
    if (next !== location.pathname + location.search + location.hash) history.replaceState(history.state, '', next);
  }

  function show(mode) {
    startEls.forEach(function (n) { n.hidden = mode !== 'start'; });
    results.hidden = mode !== 'results';
    empty.hidden = mode !== 'empty';
  }

  function renderSummary(res) {
    var parts = S.summary(res, state);
    heading.textContent = parts.count + ' ';
    if (parts.terms) {
      var span = el('span', 'count', 'for ');
      span.appendChild(el('q', null, parts.terms));
      heading.appendChild(span);
    }
    note.textContent = parts.notes.join(' ') + (parts.notes.length ? ' ' : '');
    if (res.parsed.ignored.length) {
      note.appendChild(document.createTextNode('Ignored: '));
      res.parsed.ignored.forEach(function (run, i) {
        if (i) note.appendChild(document.createTextNode(' '));
        note.appendChild(el('s', 'ignored', run));
      });
    }
  }

  function renderDocs(docs) {
    docsList.replaceChildren();
    docsBox.hidden = !docs.length;
    docsCount.textContent = docs.length + (docs.length === 1 ? ' file' : ' files');
    docs.forEach(function (hit) {
      var li = el('li');
      var a = el('a', 'doc-link');
      a.href = hit.doc.url;
      a.rel = 'noopener noreferrer';
      a.textContent = hit.doc.path + ' ';
      var arrow = el('span', null, '↗');
      arrow.setAttribute('aria-hidden', 'true');
      a.appendChild(arrow);
      li.appendChild(a);
      var p = el('p', 'doc-excerpt');
      hit.segments.forEach(function (seg) {
        p.appendChild(seg.mark ? el('mark', null, seg.text) : document.createTextNode(seg.text));
      });
      li.appendChild(p);
      docsList.appendChild(li);
    });
  }

  function update(fromUser) {
    syncControls();
    if (fromUser) writeUrl();
    if (!engine) return;
    var res = S.search(engine, state);
    show(res.mode);
    if (res.mode === 'results') {
      renderSummary(res);
      grid.replaceChildren();
      res.cards.forEach(function (card) {
        var node = cardNodes[card.id];
        if (node) grid.appendChild(node.cloneNode(true));
      });
      renderDocs(res.docs);
      C.rewriteLinks();
      live.textContent = res.cards.length + (res.cards.length === 1 ? ' card' : ' cards') + ' and ' +
        res.docs.length + (res.docs.length === 1 ? ' file' : ' files') + ' match.';
    } else if (res.mode === 'empty') {
      var what = res.parsed.terms.length ? '“' + res.parsed.terms.join(' ') + '”' : 'these filters';
      emptyNote.textContent = 'No card or file matches ' + what + (state.types.length || state.plugins.length ? ' with these filters.' : '.');
      live.textContent = 'Nothing matched.';
    } else {
      live.textContent = '';
    }
  }

  function clearAll() {
    state = { q: '', types: [], plugins: [] };
    update(true);
    input.focus();
  }

  input.addEventListener('input', function () {
    state.q = input.value.slice(0, S.MAX_QUERY);
    update(true);
  });
  clearBtn.addEventListener('click', clearAll);
  document.getElementById('empty-clear').addEventListener('click', clearAll);
  document.addEventListener('click', function (ev) {
    var b = ev.target.closest && ev.target.closest('[data-filter-type], [data-filter-plugin]');
    if (!b) return;
    var key = b.hasAttribute('data-filter-type') ? 'types' : 'plugins';
    var value = b.getAttribute(key === 'types' ? 'data-filter-type' : 'data-filter-plugin');
    var list = state[key];
    var at = list.indexOf(value);
    if (at >= 0) list.splice(at, 1); else list.push(value);
    update(true);
  });

  // AC-15: "/" outside a text field moves the focus to the search field.
  document.addEventListener('keydown', function (ev) {
    if (ev.key !== '/' || ev.ctrlKey || ev.metaKey || ev.altKey) return;
    var t = ev.target;
    var tag = t && t.tagName;
    if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT' || (t && t.isContentEditable)) return;
    ev.preventDefault();
    input.focus();
    input.select();
  });

  syncControls();
  fetch('search-index.json', { credentials: 'omit' })
    .then(function (r) { if (!r.ok) throw new Error('HTTP ' + r.status); return r.json(); })
    .then(function (index) {
      engine = S.createEngine(window.MiniSearch, index);
      knownPlugins = index.plugins.map(function (p) { return p.name; });
      state = S.readState(location.search, knownPlugins); // AC-14
      update(false);
      writeUrl(); // drop ignored parameters from the URL
    })
    .catch(function () {
      live.textContent = 'The search index could not be loaded.';
      note.textContent = '';
    });
})();
