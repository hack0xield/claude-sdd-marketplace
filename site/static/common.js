/* Every page: theme (AC-33), install scope (AC-22), copy buttons (AC-21, AC-23, AC-24).
 * No cookies or storage (7.3): the theme rides in the URL as ?theme=light. */
(function (root, factory) {
  'use strict';
  var api = factory();
  if (typeof module === 'object' && module.exports) module.exports = api;
  else { root.CatalogCommon = api; api.init(); }
})(this, function () {
  'use strict';

  /* Pure parts, tested in Node --------------------------------------------------------------- */

  /** The command lines of spec 5.2: one marketplace line, then one install line per plugin. */
  function installLines(source, marketplace, plugins, scope) {
    var suffix = scope === 'user' ? '' : ' --scope project';
    var lines = ['claude plugin marketplace add ' + source + suffix];
    for (var i = 0; i < plugins.length; i++) lines.push('claude plugin install ' + plugins[i] + '@' + marketplace + suffix);
    return lines.join('\n');
  }

  /** The .claude/settings.json entries the project-scope lines write (AC-25). */
  function settingsFragment(source, marketplace, plugins) {
    var known = {};
    known[marketplace] = { source: { source: 'git', url: source } };
    var enabled = {};
    for (var i = 0; i < plugins.length; i++) enabled[plugins[i] + '@' + marketplace] = true;
    return JSON.stringify({ extraKnownMarketplaces: known, enabledPlugins: enabled }, null, 2);
  }

  /** `href` (resolved against `base`) with ?theme=light set or removed; null for links to other sites. */
  function themeHref(href, base, light) {
    if (!href || href.charAt(0) === '#') return null;
    var url;
    try { url = new URL(href, base); } catch (e) { return null; }
    var from = new URL(base);
    if (url.origin !== from.origin || (url.protocol !== 'http:' && url.protocol !== 'https:' && url.protocol !== 'file:')) return null;
    if (light) url.searchParams.set('theme', 'light'); else url.searchParams.delete('theme');
    return url.pathname + url.search + url.hash;
  }

  /* Page wiring ------------------------------------------------------------------------------- */

  var state = { scope: 'project' };
  var live = null;

  function isLight() { return document.documentElement.classList.contains('t-light'); }

  function applyTheme(light) {
    var cl = document.documentElement.classList;
    cl.toggle('t-light', light);
    cl.toggle('t-dark', !light);
  }

  function rewriteLinks() {
    var light = isLight();
    var links = document.querySelectorAll('a[href]');
    for (var i = 0; i < links.length; i++) {
      var next = themeHref(links[i].getAttribute('href'), location.href, light);
      if (next !== null) links[i].setAttribute('href', next);
    }
  }

  function syncThemeButtons() {
    var label = isLight() ? 'Switch to dark theme' : 'Switch to light theme';
    var buttons = document.querySelectorAll('[data-theme-toggle]');
    for (var i = 0; i < buttons.length; i++) {
      buttons[i].setAttribute('aria-label', label);
      buttons[i].setAttribute('title', label);
    }
  }

  function toggleTheme() {
    applyTheme(!isLight());
    syncThemeButtons();
    rewriteLinks();
    var here = themeHref(location.href, location.href, isLight());
    if (here !== null) history.replaceState(history.state, '', here);
  }

  function site() {
    return { source: document.body.getAttribute('data-source'), marketplace: document.body.getAttribute('data-marketplace') };
  }

  function tickedPlugins() {
    var boxes = document.querySelectorAll('input[data-builder-plugin]');
    var out = [];
    for (var i = 0; i < boxes.length; i++) if (boxes[i].checked) out.push(boxes[i].getAttribute('data-builder-plugin'));
    return out;
  }

  function refreshCommands() {
    var s = site();
    var nodes = document.querySelectorAll('[data-cmd]');
    for (var i = 0; i < nodes.length; i++) {
      var el = nodes[i];
      var kind = el.getAttribute('data-cmd');
      if (kind === 'market') el.textContent = installLines(s.source, s.marketplace, [], state.scope);
      else if (kind === 'plugin') el.textContent = installLines(s.source, s.marketplace, [el.getAttribute('data-plugin')], state.scope);
      else if (kind === 'builder') el.textContent = installLines(s.source, s.marketplace, tickedPlugins(), state.scope);
      else if (kind === 'settings') el.textContent = settingsFragment(s.source, s.marketplace, tickedPlugins());
    }
  }

  function setScope(scope) {
    state.scope = scope === 'user' ? 'user' : 'project';
    var buttons = document.querySelectorAll('[data-scope]');
    for (var i = 0; i < buttons.length; i++) {
      buttons[i].setAttribute('aria-pressed', String(buttons[i].getAttribute('data-scope') === state.scope));
    }
    var project = state.scope === 'project';
    var only = document.querySelectorAll('[data-project-only]');
    for (var j = 0; j < only.length; j++) only[j].hidden = !project;
    var notes = document.querySelectorAll('[data-scope-note]');
    for (var k = 0; k < notes.length; k++) {
      notes[k].textContent = project
        ? 'Project scope: written to .claude/settings.json, shared with the repo.'
        : 'User scope: available in every project on this machine.';
    }
    var names = document.querySelectorAll('[data-scope-name]');
    for (var n = 0; n < names.length; n++) names[n].textContent = state.scope;
    refreshCommands();
    // Fallback blocks shown after a refused copy follow the scope too.
    var fallbacks = document.querySelectorAll('.copy-fallback[data-plugin]');
    var s = site();
    for (var f = 0; f < fallbacks.length; f++) {
      fallbacks[f].textContent = installLines(s.source, s.marketplace, [fallbacks[f].getAttribute('data-plugin')], state.scope);
    }
  }

  function announce(text) {
    if (!live) {
      live = document.createElement('div');
      live.className = 'sr-only';
      live.setAttribute('aria-live', 'polite');
      document.body.appendChild(live);
    }
    live.textContent = '';
    setTimeout(function () { live.textContent = text; }, 30);
  }

  function selectText(el) {
    var range = document.createRange();
    range.selectNodeContents(el);
    var sel = window.getSelection();
    sel.removeAllRanges();
    sel.addRange(range);
  }

  function setLabel(button, text) {
    var label = button.querySelector('.btn-label') || button;
    if (!button.hasAttribute('data-label')) button.setAttribute('data-label', label.textContent);
    label.textContent = text;
  }

  function copied(button) {
    setLabel(button, 'Copied');
    button.classList.add('is-copied');
    announce('Copied');
    clearTimeout(button._copyTimer);
    button._copyTimer = setTimeout(function () {
      setLabel(button, button.getAttribute('data-label'));
      button.classList.remove('is-copied');
    }, 2000); // AC-23
  }

  /** AC-24: the browser refused the clipboard, so show the lines selected for copying by hand. */
  function refused(button, text, target) {
    var block = target;
    if (!block) {
      var host = button.closest('.card, .hero-side, .item-side, .panel') || button.parentNode;
      block = host.querySelector('.copy-fallback');
      if (!block) {
        block = document.createElement('pre');
        block.className = 'cmd copy-fallback';
        block.setAttribute('data-plugin', button.getAttribute('data-plugin') || '');
        block.setAttribute('tabindex', '0');
        block.setAttribute('aria-label', 'Install commands, selected for copying');
        host.appendChild(block);
      }
      block.textContent = text;
    }
    selectText(block);
    setLabel(button, 'Select and copy');
    announce('Copy was refused. The commands are selected: copy them by hand.');
  }

  function onCopy(button) {
    var targetId = button.getAttribute('data-copy-target');
    var target = targetId ? document.getElementById(targetId) : null;
    var s = site();
    var text = target ? target.textContent
      : installLines(s.source, s.marketplace, [button.getAttribute('data-plugin')], state.scope);
    var fail = function () { refused(button, text, target); };
    try {
      if (!navigator.clipboard || !window.isSecureContext) { fail(); return; }
      navigator.clipboard.writeText(text).then(function () { copied(button); }, fail);
    } catch (e) { fail(); }
  }

  function onReady() {
    syncThemeButtons();
    rewriteLinks();
    document.addEventListener('click', function (ev) {
      var el = ev.target.closest && ev.target.closest('button');
      if (!el) return;
      if (el.hasAttribute('data-theme-toggle')) toggleTheme();
      else if (el.hasAttribute('data-scope')) setScope(el.getAttribute('data-scope'));
      else if (el.hasAttribute('data-copy-target') || el.getAttribute('data-copy') === 'plugin') onCopy(el);
    });
    document.addEventListener('change', function (ev) {
      if (ev.target.hasAttribute && ev.target.hasAttribute('data-builder-plugin')) refreshCommands();
    });
    setScope('project'); // AC-22: each page opens at project scope.
  }

  function init() {
    // Before first paint, so a light page never flashes dark (AC-33, 9.2: only "light" is honoured).
    var light = new URLSearchParams(location.search).get('theme') === 'light';
    applyTheme(light);
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', onReady);
    else onReady();
  }

  return {
    installLines: installLines,
    settingsFragment: settingsFragment,
    themeHref: themeHref,
    isLight: function () { return isLight(); },
    rewriteLinks: function () { rewriteLinks(); },
    init: init
  };
});
