/* LSAT Demon: every question they have answered there, as one list of results. Runs in their own signed-in tab, only after they press
 * "Read all my results".
 *
 * It asks for the same records the site's own history pages ask for, one at a time with a pause, and only ever with GET: nothing there is
 * answered, finished, changed or deleted. The question, the passage and the choices are dropped here, before anything is sent on. It stops
 * at once when the site says no (401, 403), and after a cap on requests and minutes. No sign-in is read or kept.
 */
globalThis.readDemon = async function (io) {
  'use strict';
  io = io || {};
  var ask = io.fetch || function (p) { return fetch(p, { credentials: 'include' }); };
  var sleep = io.sleep || function (ms) { return new Promise(function (go) { setTimeout(go, ms); }); };
  var tell = io.tell || function () {};
  var PAUSE = 600, MOST = 1500, MINUTES = 60, began = Date.now(), asked = 0;
  /* the same addresses the site's own history pages use, word for word */
  var LIST = '&size=25&started=true&sortby=started&sortorder=desc&ticketsandnotes=true';
  var DRILLS = '/api/v2/drill/list?page={page}' + LIST + '&ps=false&use_cursor=true';
  var SECTIONS = '/api/practice-test/list?timedsection=true&page={page}' + LIST + '&withQuestionsAndSegments=true&filter_score=started,completed';
  var TESTS = '/api/practice-test/list?timedsection=false&page={page}' + LIST + '&withQuestionsAndSegments=true';
  var LETTER = ' ABCDE', TYPE = { LR: 'Logical Reasoning', RC: 'Reading Comprehension' };
  var tests = {}, sections = {}, rows = [], done = {};

  async function get(path) {
    for (var go = 0; ; go++) {
      if (++asked > MOST || Date.now() - began > MINUTES * 60000) throw new Error('That is a long history, so it stopped part of the way. What it read is kept.');
      var r = await ask(path);
      await sleep(PAUSE);
      if (r.ok) { var d = await r.json(); learn(d); return d; }
      if (r.status === 401 || r.status === 403) throw new Error('LSAT Demon asks you to sign in again. Sign in there, then press this again.');
      if (go === 3 || r.status !== 429 && r.status < 500) throw new Error('LSAT Demon did not answer as it used to (' + r.status + ').');
      await sleep(5000 * (go + 1));
    }
  }
  /* a test's name and a section's number are said here and there, never beside every answer */
  function learn(o, as) {
    if (!o || typeof o !== 'object') return;
    if (!Array.isArray(o) && o.id != null) {
      if (o.name && ('testDate' in o || as === 'test' || as === 'mergedTest')) tests[o.id] = o.name;
      if ('mergedSectionNo' in o && 'no' in o) sections[o.id] = o.no;
    }
    Object.keys(o).forEach(function (k) { learn(o[k], k); });
  }
  async function all(path) {
    var ids = [], page = 0, cursor = '';
    for (;;) {
      var d = await get(path.replace('{page}', page) + (cursor ? '&cursor=' + encodeURIComponent(cursor) : ''));
      var got = d.drills || d.practiceTests;
      if (!Array.isArray(got)) throw new Error('LSAT Demon has changed how it lists sessions, so this cannot read it any more.');
      got.forEach(function (x) { if (ids.indexOf(x.id) < 0) ids.push(x.id); });
      cursor = d.nextCursor || '';
      if (!got.length || page >= 200 || !(cursor || ids.length < d.count)) return ids;
      page++;
    }
  }
  function add(from, list, kind, at, timed) {
    (list || []).forEach(function (a) {
      var q = a.question || {}, mine = LETTER[a.givenAnswer], key = LETTER[q.answer];
      if (!a.givenAnswer || !mine || !key || q.removed || done[from + a.id]) return;      /* a drill's answer and a test's can have the same id */
      done[from + a.id] = 1;
      rows.push({ q: q, kind: TYPE[kind] || '', type: kindOf(q, kind), a: { Date: String(a.submittedAt || at || a.createdAt || '').slice(0, 10), 'Your answer': mine, 'Correct answer': key, Result: mine === key ? 'Correct' : 'Incorrect',
        'Time (seconds)': a.timeSpent == null ? '' : String(a.timeSpent), Timed: timed ? 'Yes' : 'No' } });
    });
  }
  /* LSAT Demon uses one word for several things, and the same word in both sections. This says it the way the app does; a word not here is
   * already the app's own. The question's wording is looked at here, for "purpose" and "agree" only, and goes no further. */
  var SAYS = { LR: { Agree: 'Point of Agreement', Complete: 'Most Strongly Supported', False: 'Must Be True', Reasoning: 'Method of Reasoning', Supported: 'Most Strongly Supported' },
    RC: { Agree: 'Inference', Complete: 'Inference', Disagree: 'Inference', False: 'Inference', Meaning: 'Meaning in Context', 'Must Be True': 'Inference', 'Necessary Assumption': 'Inference', Purpose: 'Function',
      Strengthen: 'RC Strengthen', Supported: 'Inference', Weaken: 'RC Weaken' } };
  function kindOf(q, sec) {
    var t = q.type || '', stem = sec === 'RC' ? String(q.question || '') : '';
    if (sec === 'RC' && t === 'Purpose' && /(primary|main|central|overall) purpose|purpose of (the|both) passages?/i.test(stem)) return 'Primary Purpose';
    if (sec === 'RC' && t === 'Agree' && /\bauthors?\b/i.test(stem)) return 'Author\'s Viewpoint';
    if (t === 'Parallel' && q.subType === 'Flaw') return 'Parallel Flaw';
    if (t === 'Reasoning' && q.subType === 'Role') return 'Role';
    return (SAYS[sec] || {})[t] || t || q.subType || '';
  }
  /* The same question number comes in every section, so the section's number is part of where it was. */
  function place(q) {
    var t = tests[q.testId], n = sections[q.sectionId];
    return (t ? /^\d+$/.test(t) ? 'PrepTest ' + t : t : q.testId ? 'Unnamed test ' + q.testId : 'Drill') + (n ? ', Section ' + n : '');
  }
  var stopped = '';
  try {
    var drills = await all(DRILLS);
    var papers = (await all(SECTIONS)).concat(await all(TESTS));
    var of = drills.length + papers.length, n = 0;
    for (const id of papers) {
      const got = await get('/api/practice-test/' + encodeURIComponent(id)), p = got.practiceTest || got;
      (p.practiceSections || []).forEach(function (s) { add('test', s.practiceQuestions, (s.section || {}).type, s.submittedTime || p.submittedTime || p.startTime, !p.isUntimed); });
      tell(++n, of);
    }
    for (const id of drills) {
      const got = await get('/api/drill/' + encodeURIComponent(id)), d = got.drill || got;
      add('drill', d.drillQuestions, d.type, d.submittedTime || d.startTime, false);
      tell(++n, of);
    }
  } catch (e) { stopped = e.message; }
  var columns = ['Date', 'Test', 'Section', 'Question', 'Question type', 'Your answer', 'Correct answer', 'Result', 'Time (seconds)', 'Timed'];
  return { stopped: stopped, left: 0, url: 'https://lsatdemon.com/', tables: rows.length ? [{ columns: columns, cut: 0, rows: rows.map(function (r) {
    return Object.assign({ Test: place(r.q), Section: r.kind,
      Question: String(r.q.no || ''), 'Question type': r.type }, r.a);
  }) }] : [] };
};
