/* GregMat: every GRE question they have answered there, as one list of results. Runs in their own signed-in tab, only after they press
 * "Read all my results".
 *
 * It asks for the same lists and quizzes the site's own pages ask for, one at a time with a pause, and only ever with GET: nothing there is
 * answered, reset or changed. Only quizzes they have done are opened. The questions and choices are dropped here, before anything is sent on.
 * GregMat's pages prove who is asking with a key the page itself holds. It is used for these requests to GregMat, kept nowhere else, and
 * never part of the result.
 */
globalThis.readGregmat = async function (io) {
  'use strict';
  io = io || {};
  var sleep = io.sleep || function (ms) { return new Promise(function (go) { setTimeout(go, ms); }); };
  var tell = io.tell || function () {};
  var PAUSE = 1500, MOST = 900, MINUTES = 60, began = Date.now(), asked = 0;
  var MAIN = 'https://gre-api.gregmat.com', SWIFT = 'https://prepswift-api.gregmat.com';
  var LISTS = [[MAIN, 'gre-mixed-practice-sets'], [MAIN, 'quant-foundation-quizzes'], [MAIN, 'timed-gre-quant-sections'], [MAIN, 'timed-gre-verbal-sections'], [SWIFT, 'prepswift-quizzes']];
  var FULL = ['full-practice-test-beta-1', 'full-practice-test-beta-2', 'full-practice-test-beta-3'];      /* in no list */
  /* Its words for a topic, as the app says them. A quiz that names no topic for its questions names it in its own title or its group's. */
  var AREAS = [[/data analysis|statistic|probability|counting/i, 'Data Analysis, Counting & Probability'], [/word problem|rates?\b/i, 'Word Problems & Rates'], [/algebra|coordinate|graph/i, 'Algebra & Coordinate Geometry'],
    [/geometry/i, 'Geometry'], [/arithmetic|number propert/i, 'Arithmetic & Number Properties']];
  var VERBAL = { 'Sentence Equivalence': 'Sentence Equivalence', 'TC 1 Blank': 'Text Completion (1-Blank)', 'TC 2 Blank': 'Text Completion (2/3-Blank)', 'TC 3 Blank': 'Text Completion (2/3-Blank)', 'Reading Multiple Choice': 'Reading Comprehension' };
  var rows = [], left = 0, gone = 0;

  function key() {
    try { return document.querySelector('#__nuxt').__vue_app__.$nuxt.payload.state['$sauth:raw-token'] || ''; } catch (e) { return ''; }
  }
  var ask = io.fetch || function (url) {
    var k = key();
    if (!k) return Promise.resolve({ ok: false, status: 401 });
    return fetch(url, { headers: { Authorization: /^Bearer /i.test(k) ? k : 'Bearer ' + k }, credentials: 'omit', cache: 'no-store' });
  };
  async function get(url, may) {
    for (var go = 0; ; go++) {
      if (++asked > MOST || Date.now() - began > MINUTES * 60000) throw new Error('That is a long history, so it stopped part of the way. What it read is kept.');
      var r = await ask(url);
      await sleep(PAUSE);
      if (r.ok) return r.json();
      if (r.status === 401 || r.status === 403) { if (may && r.status === 403) return null; throw new Error('GregMat does not see you as signed in. Sign in there, reload the page, then press this again.'); }
      if (may && r.status === 404) return null;
      if (go === 3 || r.status !== 429 && r.status < 500) throw new Error('GregMat did not answer as it used to (' + r.status + ').');
      await sleep(5000 * (go + 1));
    }
  }
  function area(words) { var hit = AREAS.find(function (a) { return a[0].test(words || ''); }); return hit ? hit[1] : ''; }
  function topic(q, quiz, group) {
    var sec = String(q.super_category || quiz.super_category || '').toLowerCase();
    if (sec === 'quant') return area(q.first_tlc) || area(quiz.title) || area(group);
    if (sec === 'verbal') return VERBAL[q.type] || (q.left_side_text ? 'Reading Comprehension' : '');
    return '';
  }
  function text(v) {
    if (v == null) return '';
    var t = (Array.isArray(v) ? v.join(', ') : typeof v === 'object' ? '' : String(v)).replace(/^"|"$/g, '').trim();
    return t.length > 40 || /</.test(t) ? '' : t;
  }
  function add(quiz, group) {
    var by = {};
    (quiz.questions || []).forEach(function (q) { by[q.slug] = q; });
    (quiz.attempts || []).forEach(function (go) {
      (go.attempts || []).forEach(function (a) {
        var q = by[a.question];
        if (!q || typeof a.correct !== 'boolean' || a.given_answer == null || a.given_answer === '') return;
        var t = topic(q, quiz, group);
        if (!t) { left++; return; }      /* vocabulary, and the few it names nothing for */
        rows.push({ Date: String(a.answered_at || go.created_at || '').slice(0, 10), Test: String(quiz.title || '').slice(0, 80), Section: /^(Reading|Text|Sentence)/.test(t) ? 'Verbal' : 'Quant',
          Question: String(Math.floor(+q.order_in_quiz || 0) + 1), 'Question type': t, 'Your answer': text(a.given_answer), 'Correct answer': text(q.answer), Result: a.correct ? 'Correct' : 'Incorrect',
          'Time (seconds)': a.seconds == null ? '' : String(a.seconds), Timed: quiz.timing_mode === 'Time Sensitive' ? 'Yes' : 'No' });
      });
    });
  }
  var stopped = '';
  try {
    var todo = [], seen = {};
    for (const [host, name] of LISTS) {
      const d = await get(host + '/ps/quizsupergroup/' + name + '/', true);
      if (!d) { gone++; continue; }
      if (!Array.isArray(d.quiz_groups)) throw new Error('GregMat has changed how it lists quizzes, so this cannot read it any more.');
      d.quiz_groups.forEach(function (g) { (g.quizzes || []).forEach(function (q) {
        if (!/^[a-z0-9-]+$/.test(q.slug || '') || seen[q.slug] || !(q.attempts || []).length || /toefl|gmat/i.test(g.title + ' ' + q.super_category)) return;
        seen[q.slug] = 1; todo.push([q.slug, g.title || '']);
      }); });
    }
    if (gone === LISTS.length) throw new Error('GregMat did not show any of its quiz lists.');
    FULL.forEach(function (s) { if (!seen[s]) todo.push([s, '']); });
    var n = 0;
    for (const [slug, group] of todo) {
      const quiz = await get(MAIN + '/ps/quiz/' + slug + '/', true);
      if (quiz) add(quiz, group);
      tell(++n, todo.length);
    }
  } catch (e) { stopped = e.message; }
  if (!stopped && left) stopped = left + (left === 1 ? ' answer was' : ' answers were') + ' left out: vocabulary, or no topic given.';
  return { stopped: stopped, left: 0, url: 'https://www.gregmat.com/', tables: rows.length ? [{ columns: ['Date', 'Test', 'Section', 'Question', 'Question type', 'Your answer', 'Correct answer', 'Result', 'Time (seconds)', 'Timed'], cut: 0, rows: rows }] : [] };
};
