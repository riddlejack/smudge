/* Finds the results on a page: tables, and lists that repeat like one. Used in two places, unchanged: the app runs it on what someone
 * pastes, and the browser extension runs it on the page they are looking at, after they press Read.
 *
 * It only looks. It never clicks, types, scrolls, opens anything or asks the site for anything. It does not read what is typed in a
 * form, and any cell long enough to be a question is left behind: `left` counts them.
 */
globalThis.readResults = function (root) {
  'use strict';
  var LONG = 80, MAX_ROWS = 5000;
  var doc = root.ownerDocument || root, win = doc.defaultView;
  var SKIP = /^(SCRIPT|STYLE|NOSCRIPT|TEMPLATE|INPUT|TEXTAREA|SELECT|OPTION|IFRAME|OBJECT|VIDEO|AUDIO|CANVAS|NAV|HEADER|FOOTER)$/;
  var LOOK = /^(is-?|answer-?)?correct$/i, RIGHT = /^(correct|right|is-?correct|answer-?correct|success)$/i, WRONG = /^(incorrect|wrong|is-?(incorrect|wrong)|answer-?(incorrect|wrong)|not-?correct)$/i;
  var left = 0;

  function hidden(el) {
    if (el.hidden || el.getAttribute('aria-hidden') === 'true' && !el.querySelector('svg,img') && el.tagName !== 'SVG' && el.tagName !== 'svg') return true;
    if (!win) return /display:\s*none|visibility:\s*hidden/i.test(el.getAttribute('style') || '');
    var s = win.getComputedStyle(el);
    return s.display === 'none' || s.visibility === 'hidden';
  }
  function away(el) {      /* hidden itself, or inside something hidden or being typed in */
    for (var e = el; e && e.nodeType === 1; e = e.parentElement) if (hidden(e) || e.hasAttribute('contenteditable') && e.getAttribute('contenteditable') !== 'false') return true;
    return false;
  }
  function words(el) {
    var out = [];
    (function walk(n) {
      if (n.nodeType === 3) { if (n.nodeValue.trim()) out.push(n.nodeValue.trim()); return; }
      if (n.nodeType !== 1 || SKIP.test(n.tagName.toUpperCase()) || hidden(n) || n.hasAttribute('contenteditable') && n.getAttribute('contenteditable') !== 'false') return;
      for (var c = n.firstChild; c; c = c.nextSibling) walk(c);
    })(el);
    return out.join(' ').replace(/\s+/g, ' ').trim();
  }
  /* A tick or a cross drawn as an icon, or a coloured cell: only its own label or class name, and only when that says so in as many words.
   * Both in one place means it cannot be told, so nothing is said. */
  function mark(el, only) {
    var all = only ? [el] : [el].concat([].slice.call(el.querySelectorAll('*'))), yes = false, no = false;
    for (var i = 0; i < all.length; i++) {
      if (hidden(all[i])) continue;
      var said = ['aria-label', 'title', 'alt'].map(function (a) { return (all[i].getAttribute(a) || '').trim(); });
      String(all[i].getAttribute('class') || '').split(/\s+/).forEach(function (c) { if (LOOK.test(c)) yes = true; else if (WRONG.test(c.replace(/^wrong$/, 'incorrect'))) no = true; });      /* "right" alone is how a column is lined up */
      if (all[i].tagName.toLowerCase() === 'title') said.push(all[i].textContent.trim());
      said.forEach(function (w) { if (WRONG.test(w)) no = true; else if (RIGHT.test(w)) yes = true; });
    }
    return yes === no ? '' : no ? 'Incorrect' : 'Correct';
  }
  /* The row's own mark, or its cells'. A letter coloured "correct" may be the key and not what they picked, so it counts only under a
   * heading that is not about the right answer. */
  function verdict(r, head) {
    if (r.own) return r.own;
    var got = {};
    r.marks.forEach(function (m, i) {
      var name = head[i] || '', text = r.cells[i];
      if (!m || /correct (answer|choice|response)|right answer|answer key|^key$|credited|wrong|incorrect|miss|mistake|error|not |guess|flag/i.test(name)) return;      /* a tick under "Wrong" is not a point */
      if (m === 'Correct' && text && !RIGHT.test(text) && !/\b(you|your|my|chosen|picked|selected)\b/i.test(name)) return;
      got[m] = 1;
    });
    var all = Object.keys(got);
    return all.length === 1 ? all[0] : '';
  }
  function link(el) {
    var a = el.matches('a[href]') ? el : el.querySelector('a[href]');
    var href = a && a.getAttribute('href');
    if (!href) return '';
    try { var u = new URL(href, win ? doc.baseURI : undefined); return /^https?:$/.test(u.protocol) ? u.origin + u.pathname : ''; } catch (e) { return ''; }      /* what follows ? or # may hold a sign-in */
  }
  function cell(el) {
    var t = words(el) || mark(el);
    if (t.length > LONG) { left++; return ''; }
    return t;
  }
  /* Is the first row the names of the columns? Not when its cells come again further down, or say right or wrong like the ones below them. */
  function named(rows) {
    if (rows.length < 2) return false;
    var first = rows[0].cells, full = first.filter(Boolean), says = /^(in)?correct$|^right$|^wrong$|^missed$|^omitted$/i;
    if (full.length < 2 || full.length < first.length / 2 || full.some(function (c) { return /^[\d✓✔✗✘]/.test(c); })) return false;
    var data = first.filter(function (c, i) { return c && rows.slice(1).some(function (r) { return r.cells[i] === c || says.test(c) && says.test(r.cells[i] || ''); }); }).length;
    return !data || data * 2 <= full.length && full.some(function (c) { return /^(question|topic|type|section|date|time|difficulty|level|skill|domain|category|subject|your answer|no\.?$|#)/i.test(c); });
  }
  function build(rows, head, lost) {
    rows.forEach(function (r) { r.mark = verdict(r, head); });
    var wide = Math.max.apply(null, rows.map(function (r) { return r.cells.length; }).concat(head.length));
    var columns = [], extra = { Result: rows.some(function (r) { return r.mark; }), Link: rows.some(function (r) { return r.link; }) };
    for (var i = 0; i < wide; i++) { var n = head[i] || 'Column ' + (i + 1); columns.push(columns.indexOf(n) < 0 ? n : n + ' (' + (i + 1) + ')'); }
    var said = columns.some(function (c) { return /^(result|correct|status|outcome)$/i.test(c); });
    var markName = said ? 'Mark on the page' : 'Result';
    if (extra.Result) columns.push(markName);
    if (extra.Link) columns.push('Link');
    return { columns: columns, cut: Math.max(0, rows.length - MAX_ROWS) + (lost || 0), rows: rows.slice(0, MAX_ROWS).map(function (r) {
      var o = {}; columns.forEach(function (c, i) { o[c] = i < wide ? r.cells[i] || '' : c === 'Link' ? r.link : r.mark; }); return o;
    }) };
  }
  function row(el, cells) { return { cells: cells.map(cell), marks: cells.map(function (c) { return mark(c); }), own: mark(el, true), link: link(el) }; }

  var tables = [], used = [];
  function free(el) { return !used.some(function (u) { return u.contains(el) || el.contains(u); }); }
  [].forEach.call(root.querySelectorAll('table,[role=table],[role=grid]'), function (t) {
    if (away(t) || t.querySelector('table,[role=table],[role=grid]')) return;        /* the innermost holds the rows; an outer one is layout */
    var rs = [].slice.call(t.querySelectorAll('tr,[role=row]')).filter(function (r) { return !hidden(r); });
    var head = [], rows = [], lost = 0;
    rs.forEach(function (r) {
      var cs = [].slice.call(r.querySelectorAll('td,th,[role=cell],[role=gridcell],[role=columnheader],[role=rowheader]')).filter(function (c) { return !hidden(c); });
      if (!cs.length) return;
      var top = cs.every(function (c) { return c.tagName === 'TH' || c.getAttribute('role') === 'columnheader'; });
      if (top && !rows.length) head = cs.map(words); else if (!top) rows.push(row(r, cs)); else if (cs.map(words).join('|') !== head.join('|')) lost++;
    });
    if (!head.length && named(rows)) head = rows.shift().cells;
    if (rows.length) { tables.push(build(rows, head, lost)); used.push(t); }
  });
  /* No table: the biggest run of brothers built alike, each with three parts or more. */
  [].forEach.call(root.querySelectorAll('ul,ol,div,section,tbody'), function (box) {
    if (box.children.length < 3 || !free(box) || away(box)) return;
    var shape = {}, best = '';
    [].forEach.call(box.children, function (c) { var k = c.tagName + '.' + String(c.getAttribute('class') || '').split(/\s+/)[0]; (shape[k] = shape[k] || []).push(c); if (!best || shape[k].length > shape[best].length) best = k; });
    var rows = shape[best].filter(function (c) { return !hidden(c); }).map(function (c) {
      var parts = [].slice.call(c.children);
      while (parts.length === 1 && parts[0].children.length) parts = [].slice.call(parts[0].children);
      return row(c, parts.filter(function (p) { return !hidden(p) && !SKIP.test(p.tagName.toUpperCase()); }));
    });
    var good = rows.filter(function (r) { return r.cells.length >= 3 && r.cells.filter(Boolean).length >= 2; });
    if (good.length < 3 || good.length < rows.length / 2) return;
    tables.push(build(good, [])); used.push(box);
  });
  return { tables: tables, left: left };
};
