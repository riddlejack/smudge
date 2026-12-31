/* Every shape that crosses HTTP. This file is the contract; docs/API.md says which route sends what.
   Python builds these by hand, so a change here is a change on both sides. Times are ISO UTC. Days are YYYY-MM-DD in the student's zone. */

/** A folder name in data/exams or in the student's own records. Any page must work for one it has never heard of. */
export type ExamId = string;
/** A topic address: section, then type, then subtype. "quant", "quant.algebra", "quant.algebra.inequalities". */
export type Scope = string;
export type Job = { job: string };
export type Range = { mid: number; low: number; high: number };

// ---------------------------------------------------------------- state
export interface Profile {
  exam: ExamId;
  test_date: string | null;
  stage: 'starting' | 'own' | 'site' | 'again';
  site: string | null;
  goal: string | null;
  hours: number;
  timezone: string;
}
export interface Exam {
  id: ExamId;
  name: string;
  full_name: string;
  /** `minutes` is one section. `tools` are the on-screen tools the real test gives. */
  sections: { id: string; name: string; short: string; minutes: number; seconds_per_question: number; questions_per_section?: number; scored_questions_per_test: number; tools?: ('calculator' | 'graphing')[] }[];
  types: { id: string; section: string; name: string; test_weight: number; subtypes?: { id: string; name: string }[] }[];
  causes: { id: string; label: string; stage: string; sections: string[]; description: string }[];
  /** The part of the test the app does not teach, with the publisher's free page for it: GRE's essay. */
  essay?: { name: string; minutes: number; url: string } | null;
  /** `kind` none or pass_fail: there is no number to log or estimate. `shown`: how a result is reported, and what we may say. */
  scale?: { kind?: 'points' | 'pass_fail' | 'none'; min?: number; max?: number; pass?: number; unit?: string; shown?: string };
  /** docs/EXAMS.md explains the rest. */
  group?: string;
  family?: { id: string; name: string; order?: number } | null;
  aliases?: string[];
  status?: 'ready' | 'starter' | 'outline';
  edition?: { year: string; checked: string; from?: string; until?: string; next?: string } | null;
  body?: { name: string; url: string } | null;
  links?: { name: string; what: string; url: string; free?: boolean; account?: boolean }[];
  question_formats?: { name: string; share?: string; here: 'yes' | 'partly' | 'no'; note?: string }[];
  missing?: string[];
  /** What changes how someone sits it: one line each, and where its makers say so. */
  know?: { text: string; url: string; /** The day it was checked there. */ read?: string }[];
  /** The day itself, in order. */
  test_day_timer?: { kind: 'section' | 'break' | 'pause'; label: string; minutes: number }[];
  /** `guessed`: what its outline did not give, so ours is a stand-in and is never shown as a fact. */
  own?: { guessed?: ('minutes' | 'questions' | 'shares')[]; made_by: string | null; at: string; from: string; written_by?: string; checked_by?: string; fresh_eyes?: boolean } | null;
  /** Word or fact cards waiting in this exam. Only on State.exam. */
  cards?: number;
}
/** One line of the exam picker. */
export interface ExamRow {
  id: ExamId;
  name: string;
  full_name: string;
  group: string;
  family: { id: string; name: string; order?: number } | null;
  aliases: string[];
  status: 'ready' | 'starter' | 'outline';
  questions: number;
  year: string | null;
  own: boolean;
  /** They have studied it, or set its date: it is one of theirs. */
  begun?: boolean;
}
export interface OwnOutline { name: string; minutes: number | null; questions: number | null; pass: string | null; areas: { name: string; percent: number | null; topics: string[] }[] }
/** `outline` is read by code alone. */
export interface OutlineRead { id: string; from: string; words: number; start: string; cut: boolean; outline: OwnOutline }
export interface Written {
  made: number; kept: number; cards: number; turned_away: string[]; areas: { id: string; name: string; kept: number; made: number }[];
  written_by: string; checked_by: string; fresh_eyes: boolean; stopped?: string;
}
export interface Settings {
  theme: 'system' | 'light' | 'dark';
  /** Extra time on timed sections. */
  time_factor: 1 | 1.25 | 1.5 | 2;
  provider: string | null;
  model: string | null;
  effort: string | null;
  chat_open: boolean;
  /** Say your own answer before you see the choices. Null until the student has been asked, once. */
  predict: 'on' | 'off' | null;
  /** Read only. Where the records are. */
  data_dir: string;
}
export interface State {
  version: string;
  name: string;
  /** Null until first run is done. */
  profile: Profile | null;
  exam: Exam | null;
  exams: ExamRow[];
  today: string;
  days_left: number | null;
  /** The made-up student is showing. */
  sample: boolean;
  settings: Settings;
  /** The command that starts the app again. Kept for when the server stops answering. */
  start?: string;
}
export interface JobState {
  id: string;
  kind: string;
  state: 'running' | 'done' | 'failed';
  done: number;
  total: number | null;
  /** What it is doing, in plain words. */
  note: string | null;
  result: unknown;
  error: { message: string; fix?: string } | null;
}

// ---------------------------------------------------------------- questions
export interface Choice { id: string; text: string }
export interface Slot { id: string; label?: string; choices?: Choice[]; before?: string; after?: string }
/** one: pick one. many: pick several (`pick` exactly, or all that apply). number: type it. blanks: `{{id}}` in the stem, each with its own choices.
    grid: rows (slots) by shared columns (choices). text: written, not graded. */
export type Response =
  | { kind: 'one'; in_passage?: boolean }
  | { kind: 'many'; pick?: number | null }
  | { kind: 'number'; form?: 'decimal' | 'fraction'; before?: string; after?: string }
  | { kind: 'blanks'; slots: Slot[] }
  | { kind: 'grid'; slots: Slot[] }
  /** Rows that are each typed or picked from a menu. */
  | { kind: 'form'; slots: Slot[] }
  | { kind: 'text' };
/** one: "B". many: ["A","C"]. number: "3/4". blanks and grid: { i: "A", ii: "D" }. */
export type Given = string | string[] | Record<string, string>;
export type Key = Given | { value: string; accept?: string[]; tolerance?: number };
/** Drawn by chatkit. Its types are in chatkit/types.ts. */
export type FigureSpec = { kind: string; [k: string]: unknown };
export interface Source { name: string; url?: string; licence?: string; origin: 'original' | 'official' | 'generated' | 'logged'; ref?: string; /** The year the rules in it are for. */ rule_year?: string }
export interface Passage {
  id: string;
  kind: 'prose' | 'paired' | 'tabs';
  title?: string | null;
  /** Markdown and TeX. `[words]{#m1}` marks a span a question's `focus` points to. */
  body: string;
  parts: { id: string; label: string; body: string; figure?: FigureSpec }[];
  figure?: FigureSpec | null;
  source: Source;
}
/** What the page gets before an answer is checked. Never has the key. */
export interface Question {
  id: string;
  exam: ExamId;
  section: string;
  type: string;
  subtype?: string | null;
  topic_name: string;
  /** The choices wait until the student has said what they expect. */
  predict?: true;
  difficulty: number;
  difficulty_basis: 'guess' | 'model' | 'students' | 'publisher';
  response: Response;
  directions?: string | null;
  stem: string;
  passage?: Passage | null;
  focus?: string | null;
  figure?: FigureSpec | null;
  choices: Choice[];
  source: Source;
}
export interface Reveal {
  key: Key;
  explanation: { key_step?: string; trap?: string; full?: string; per_choice?: Record<string, string>; /** Where each fact was checked, and the day. */ refs?: { name: string; url: string; read: string }[] };
  key_origin: { method: 'computed' | 'blind_solves' | 'publisher' | 'site' | 'model' | 'student'; detail: string };
}

// ---------------------------------------------------------------- sets
/** new: never shown. redo: missed, two days rested. again: any already done. variant: a kind already met, with new numbers.
    first: the 15 minute mixed first set. pick: these ids. test: a whole official or own section. */
export type Intent = 'new' | 'redo' | 'again' | 'variant' | 'first' | 'pick' | 'test' | 'level';
/** A maths topic that keeps going wrong (`over`), and the one it rests on. */
export interface Under { scope: Scope; name: string; over: Scope; over_name: string; missed: number; tried: number; n: number }
/** Where a section's answers say to start, 1 to 4. A guess from `n` answers. */
export interface StartLevel { scope: Scope; name: string; level: number; n: number }
export interface StartSet {
  intent: Intent;
  scope?: Scope;
  n?: number;
  /** For pick. */
  ids?: string[];
  /** Made once per tap. The same id returns the same set, so a double tap is safe. */
  request: string;
}
export interface StartSection {
  section: string;
  /** Leave out for a section built from new questions. */
  test_id?: string;
  test_section?: string;
  request: string;
}
/** What to offer when questions run short. Each needs a tap; nothing is topped up quietly. */
export interface NextStep {
  /** source: official questions to get in Sources. tutor: ask the tutor to write some, unchecked and not counted. */
  do: 'new' | 'variant' | 'redo' | 'again' | 'open_test' | 'make' | 'source' | 'tutor';
  scope: Scope;
  /** "33 new in Algebra" */
  label: string;
  n: number | null;
}
/** `same: false`: one like it, with other numbers. */
export interface Met { at: string; correct: boolean | null; same?: boolean }
export interface Mark { where: 'stem' | 'passage'; part?: string; start: number; end: number }
export interface Card {
  pos: number;
  question: Question;
  state: 'waiting' | 'shown' | 'answered';
  /** Seen before this set. The card says when. */
  met: Met | null;
  passage_met: boolean;
  /** Untimed and not checked yet: what is picked or typed so far. */
  given: Given | null;
  /** Null until checked. During a timed section it stays null for every card. */
  /** Which rows of a simulation, or blanks, were right. */
  parts?: Record<string, boolean>;
  correct: boolean | null;
  reveal: Reveal | null;
  flagged: boolean;
  struck: string[];
  marks: Mark[];
  seconds: number;
  /** Once answered: the id `PATCH /api/review/:id` takes when it was missed. */
  answer_id?: string | null;
  /** Blind review: the answer given with no clock. Kept apart from `given`. Left out until they give one. */
  blind_given?: Given | null;
  guide?: Guide;
}
export interface Section {
  id: string;
  section: string;
  name: string;
  state: 'ready' | 'running' | 'blind' | 'done';
  seconds: number;
  /** The server owns the clock: left = deadline_at - now, then count down locally. */
  now: string;
  deadline_at: string | null;
  tools: ('calculator' | 'graphing')[];
  /** The real section this one copies. `full`: this one holds as many questions. Null for a set they built and for an official test. */
  real?: { questions: number; minutes: number; says: string | null; unlike: string[]; full: boolean } | null;
}
export interface PracticeSet {
  id: string;
  title: string;
  scope: Scope | null;
  intent: Intent;
  /** How it began, when not as a plain set. */
  way?: 'lesson' | 'build' | null;
  opened_at: string;
  closed_at: string | null;
  cards: Card[];
  /** Asked for minus dealt. */
  short: number;
  next: NextStep[];
  section: Section | null;
}
export interface OpenSet { id: string; title: string; left: number; total: number; opened_at: string; timed: boolean }
/** `PATCH /api/sets/:id/cards/:pos`. `seconds` and `given` are for untimed cards not checked yet, so leaving loses nothing: `given` is what is picked or typed so far. */
export type CardPatch = Partial<Pick<Card, 'flagged' | 'struck' | 'marks' | 'seconds' | 'given'>>;
/** Without `given` only the time is saved. In a section a blank changes nothing unless `clear`: another tab may hold the answer. */
export interface SendAnswer { pos: number; given?: Given | null; clear?: boolean; seconds: number; confidence?: 'sure' | 'unsure' | 'guess'; request: string }
/** Timed: only `saved`, nothing about right or wrong. */
/** `given` is the answer on record: another tab may have checked it first. */
export interface Checked { saved: true; answer_id: string; given?: Given | null; correct: boolean | null; parts: Record<string, boolean>; reveal: Reveal | null; left: number }
/** Simulations, marked row by row: `right` of `of` rows, and `credit` out of `n` simulations. */
export interface Sims { n: number; right: number; of: number; credit: number }
export interface Result {
  under?: Under | null;
  levels?: StartLevel[];
  set: { id: string; title: string; scope: Scope | null; intent: Intent; way?: 'lesson' | 'build' | null; closed_at: string | null };
  right: number;
  answered: number;
  total: number;
  seconds: number;
  /** Timed sections: the score on the clock and after blind review. */
  /** `looked_again`, `fixed`: in blind review. `rushed`: left blank or answered in the last two minutes. */
  timed: { right: number; blind_right: number | null; allowed: number; used?: number | null; looked_again?: number; fixed?: number; rushed?: number } | null;
  sims?: Sims | null;
  topics: { scope: Scope; name: string; right: number; answered: number }[];
  /** `rows`: a simulation's rows right, and how many it has. */
  cards: { pos: number; question_id: string; correct: boolean | null; blind_correct?: boolean | null; rows?: [number, number]; seconds: number; flagged: boolean; answer_id: string | null }[];
  /** The main button: "10 more new, Algebra (23 left)". Null when none are left; then `next` says what is. */
  more: { scope: Scope; n: number; left: number; label: string } | null;
  next: NextStep[];
  /** After the first set: the same main row Today shows. */
  today?: Action | null;
  /** Answers given with help: a lesson's guided ones, or after the tutor. They do not count toward the record. */
  helped?: number;
  alone?: { right: number; answered: number };
  /** The next section of the same test. */
  next_part?: { test_id: string; test_section: string; section: string; name: string; minutes: number; test: string; /** Minutes the real test gives before it. */ break?: number | null } | null;
  /** The whole test, once its last section is done. */
  test?: WholeTest | null;
}

// ---------------------------------------------------------------- practice, today
export interface Topic {
  scope: Scope;
  name: string;
  section: string;
  /** Exactly what a new set can deal now. */
  new: number;
  /** New ones waiting in a set already open. */
  open?: number;
  variant: number;
  redo: number;
  again: number;
  right: number;
  answered: number;
  /** "Make 5 new ones" works here. `instant` needs no AI. */
  make: 'instant' | 'ai' | null;
  /** The two or three that suit it, best first, then any others with `also`. */
  ways: WayOffer[];
  children: Topic[];
}
/** cards: recall. lesson: worked, then faded, then alone. spot: quick rounds of telling kinds apart. tutor: talked through. timed: the test's pace. */
export type Way = 'cards' | 'lesson' | 'spot' | 'tutor' | 'timed';
export interface CardCounts { total: number; due: number; new: number; learning: number; known: number }
export interface SpotBest { right: number; of: number; /** Average for one. */ ms: number; at: string }
export interface WayOffer { way: Way; /** There too, but not one of the two or three that suit it. */ also?: boolean; cards?: CardCounts; done_at?: string | null; /** lesson, spot: where the one it opens belongs. */ scope?: Scope; /** That place's name, when it is not the page's own: its topic, or on a topic the sub-topic to take next. */ of?: string; best?: SpotBest | null }
export interface StudyCard { id: string; scope: Scope; topic_name: string; kind: 'rule' | 'formula' | 'pattern' | 'trap'; front: string; back: string; example: string | null; state: 'new' | 'learning' | 'known'; due_at: string | null; due: boolean }
export interface StudyCards { scope: Scope; name: string; counts: CardCounts; cards: StudyCard[]; next_due: string | null }
/** Its own short texts, never a question from the bank. `met`: seen in an earlier round. */
export interface SpotRound { round: string; scope: Scope; name: string; ask: string; options: { id: string; name: string }[]; best: SpotBest | null; items: { id: string; text: string; met: string | null }[] }
export interface SpotChecked { correct: boolean; answer: string; why: string; best: SpotBest | null }
/** On a lesson's guided cards. worked: every step told. last: only the last is asked. all: every one is asked. `answer` and `say` come once a step is tried. */
export interface Guide { how: 'worked' | 'last' | 'all'; idea: string; steps: { name: string; ask?: string; options?: string[]; given?: number; answer?: number; say?: string }[] }
/** A mix of topics, levels and states. */
export interface BuildSet { scopes: Scope[]; levels: number[]; intent: 'new' | 'redo' | 'again'; n: number; timed: boolean }
/** Can a full test be built from questions never met? `short` names what runs out. */
export interface TestOffer { sections: number; questions: number; minutes: number; short: { name: string; left: number; need: number; /** What the real section holds. */ of?: string | null }[]; breaks?: { after: number; minutes: number }[]; says?: string | null }
/** new. open: in a set not finished. saved: in a saved test. timed: kept for a timed section. seen: shown, not answered. due, missed: a miss, ready to redo or resting. right. */
export type QuestionState = 'new' | 'open' | 'saved' | 'timed' | 'seen' | 'due' | 'missed' | 'right';
export interface LessonRow { scope: Scope; name: string; done_at: string | null; open: { id: string; left: number; total: number } | null; next: boolean }
export interface TopicPage {
  groups?: Groups;
  topic: Topic;
  about: string | null;
  method: string[];
  /** A topic with lessons for its sub-topics: every one, the whole topic's first. `open`: left part way. `next`: the one to take now. Empty anywhere else. */
  lessons: LessonRow[];
  parent: { scope: Scope; name: string } | null;
  section_name: string;
  siblings: { scope: Scope; name: string }[];
  /** `title` is null until it has been met: reading it here would use it up. */
  questions: { id: string; scope: Scope; name: string; level: number; state: QuestionState; title: string | null; passage: string | null; official: boolean; at: string | null; seconds: number | null; timed: boolean; helped: boolean; answer_id: string | null }[];
  /** First looks without help, oldest first, the last 120. */
  looks: { at: string; correct: boolean; seconds: number | null; timed: boolean }[];
  pace: { yours: number; test: number } | null;
  traps: { cause: string; label: string; n: number }[];
  trap_cards: { front: string; back: string }[];
}
export type Groups = Record<string, { name: string; scopes: Scope[] }[]>;
export interface Practice { /** Headings for a section's topics or a topic's kinds, by its scope. */ groups?: Groups; sections: { id: string; name: string; topics: Topic[] }[]; open: OpenSet[]; cards: CardCounts;
  /** The topics that cost the most on a test, worst first, three at most. Only those with enough answers to say. */
  /** The easiest simulation not met yet, and how many can be done before those the full test needs. Null when the exam has none. */
  sims?: { left: number; next: string | null } | null;
  costs?: { scope: Scope; name: string; misses: number }[];
  /** The sub-topic lesson that would save the most, not begun: `missed` of `tried` lately in the sub-topic `where`. */
  learn?: { scope: Scope; name: string; missed: number; tried: number; where: string } | null; under?: Under | null; /** Sections with too few answers to know a level. */ unplaced?: string[] }
export interface WholeTest {
  id: string;
  name: string;
  source: Source;
  /** Built here from new questions, not a published test. */
  ours: boolean;
  /** `taken_at`, `right`: the first try. `again`: the latest run after it, of questions already seen. `open`: the set to go on with, begun and not finished. */
  sections: { id: string; section: string; name: string; minutes: number; questions: number; taken_at: string | null; right: number | null; again?: { at: string; right: number } | null; open?: string | null; /** Told only once every section is done. */ unscored?: boolean; sims?: Sims }[];
  /** The simulations' part of the real score, such as .5. Only where the makers say. */
  sims_share?: number | null;
  /** From the publisher's own table, once every section it needs is done. ACT also scores each section. Null when the file has no table. */
  /** `low` and `high` are the ends of the publisher's scale, not a range the score is likely to be in. */
  score?: { total: number | null; sections: Record<string, number>; low: number; high: number } | null;
}
/** One row on Today. Exactly one of `start`, `section`, `to` or `href` says what the button does. */
export interface Action {
  id: string;
  kind: 'set' | 'continue' | 'section' | 'redo' | 'words' | 'import' | 'source' | 'review';
  title: string;
  /** "about 15 min, untimed" */
  meta: string;
  button: string;
  why?: string;
  done: boolean;
  start?: Omit<StartSet, 'request'>;
  section?: Omit<StartSection, 'request'>;
  to?: string;
  href?: string;
}
export interface Today {
  date: string;
  days_left: number | null;
  main: Action;
  /** One line. */
  why: string;
  /** At most four. */
  more: Action[];
  week: { answered: number; right: number; days: { date: string; answered: number }[] };
}
export interface Plan {
  test_date: string | null;
  weeks: { start: string; title: string; now: boolean; items: { text: string; done: boolean }[] }[];
}

// ---------------------------------------------------------------- review
export interface Miss {
  /** The answer's id. */
  id: string;
  question_id: string;
  scope: Scope;
  topic_name: string;
  /** First words of the question, or what was logged. */
  title: string;
  missed_at: string;
  times: number;
  /** prove: redone right, and still needs a different question on the same idea right on a later day. */
  /** clock: missed in a timed section, right in its blind review. A new one like it, right on the clock on a later day, closes it. */
  state: 'due' | 'resting' | 'prove' | 'clock' | 'closed';
  due_at: string | null;
  closed_at?: string | null;
  /** A cause id from exam.causes, "unsure" when it cannot be told, null when not looked at. */
  cause: string | null;
  cause_label: string | null;
  note: string | null;
  /** False: logged from another site without its text. Then `url` may open it there. */
  playable: boolean;
  url: string | null;
  /** Where a logged one came from, what they picked and what was right. */
  logged?: { site: string | null; test: string | null; section: string | null; number: string | null; given: string | null; key: string | null; seconds: number | null } | null;
}
export interface Review { due: number; resting: number; /** Redone right; closes on a new one like it. */ prove?: number; closed: number; /** Missed on another site, without the text to redo here. Listed with `state=elsewhere`, newest first. */ elsewhere?: number; misses: Miss[]; patterns: { cause: string; label: string; n: number }[] }
/** One answer, as a row: [id, question id, scope, day, right, seconds, timed, difficulty 1 to 4, first try without help, no day of its own]. The last is for totals typed in and lists without dates: `day` is then only when they were brought in. */
export type AnswerRow = [id: string, question: string, scope: Scope, day: string, right: 0 | 1, seconds: number | null, timed: 0 | 1, level: number | null, first: 0 | 1, undated: 0 | 1];
export interface MissRow {
  id: string; question_id: string; scope: Scope; day: string; state: Miss['state']; closed_on: string | null; due_on: string | null; times: number; cause: string | null;
  /** Its text is here. Otherwise it was logged from another site. */
  here: boolean;
  /** Can be dealt for a redo now. */
  redo: boolean;
  /** The open set where its redo, or the new question that would close it, waits. */
  set: string | null;
}
/** Every answer, oldest first, and every miss. `new`: new questions here on each idea with an open miss. `enough`: answers needed before a rate is claimed. */
export interface Everything { answers: AnswerRow[]; misses: MissRow[]; new: Record<Scope, number>; enough: number }
/** What a mark stands for, in words. `state` is null when it is not a miss. */
export type NamedAnswer = Omit<Miss, 'state'> & { state: Miss['state'] | null; correct: boolean; seconds: number | null; timed: boolean; /** Nothing in `given` or `answer` while its redo is still to come. `said` is for one with no letters. */ sheet?: { letters: string[]; given: string[]; answer: string[]; said: string | null } };
/** Key, old pick and explanation stay hidden (`reveal` and `history.given` null) while a redo is due. */
export interface QuestionPage {
  question: Question;
  reveal: Reveal | null;
  history: { answer_id: string; at: string; given: Given | null; correct: boolean | null; seconds: number | null; timed: boolean }[];
  notes: Note[];
  /** Why it is hidden, when it is. */
  hidden: 'not_tried' | 'redo_due' | null;
}

// ---------------------------------------------------------------- progress
export interface TopicProgress {
  scope: Scope;
  name: string;
  section: string;
  right: number;
  answered: number;
  /** Null until there are enough answers. `need` says how many more. */
  accuracy: Range | null;
  misses_a_test: Range | null;
  need: number;
  /** Median seconds, and the test's own pace. */
  pace: { yours: number; test: number } | null;
  state: 'new' | 'open' | 'secure' | 'due';
  /** "Closes with 2 new ones right on 2 days, one timed." */
  closes: string | null;
  open_misses: number;
  /** Of the misses its rate counts: right without the clock. */
  clock_misses?: number;
  /** New ones here now. */
  left?: number;
  /** One line when too few are left here to say more or to close the gap, with where the rest are. */
  short?: string | null;
  /** The whole record, not only the recent answers the rates use. */
  all?: { right: number; answered: number };
  /** Right and answered by month, oldest first. */
  months?: { month: string; right: number; answered: number }[];
}
export interface Progress {
  answered: number;
  need: number;
  /** Which sections the missing answers are in: "5 more Quant answers". */
  needs?: { section: string; name: string; need: number; left: number }[];
  /** The answers the rates are made of. Fewer than `answered` once a record is older than the window. */
  recent?: { days: number; answered: number; older?: number };
  /** What stands out in the whole record, against the student's own average and tested against luck. */
  look?: { answers: number; need?: number; compared?: number; findings: { kind: string; what: string; weak: boolean; wrong: number; of: number; rest_wrong: number; rest_of: number; says: string; extra_misses: number; luck: string; ids: string[] }[] };
  misses_a_test: Range | null;
  topics: TopicProgress[];
  weeks: { start: string; answered: number; right: number }[];
  scores: Score[];
  /** The closing rule in one line. */
  rule: string;
}
export interface Score { id: string; date: string; name: string; total: number | null; sections: Record<string, number> }

// ---------------------------------------------------------------- words
export interface Word {
  id: string;
  word: string;
  pos: string | null;
  meaning: string | null;
  examples: string[];
  near: string[];
  list: string | null;
  origin: 'pack' | 'you' | 'chat';
  state: 'new' | 'learning' | 'known';
  due_at: string | null;
}
export interface Words { counts: { due: number; new: number; learning: number; known: number }; lists: { name: string; total: number; known: number }[]; words: Word[]; total: number }

// ---------------------------------------------------------------- notes, feedback
export interface Note {
  id: string;
  /** learned: what the tutor picked up about the student. They can see and delete every one. */
  kind: 'note' | 'learned';
  text: string;
  /** "you", "tutor", or the app it came from: "Claude". */
  by: string;
  question_id: string | null;
  answer_id: string | null;
  topic: Scope | null;
  thread_id: string | null;
  created_at: string;
}
export interface Feedback { id: string; kind: 'question' | 'app'; text: string; question_id: string | null; created_at: string; /** Ready-filled GitHub issue. Opens only if they tap it. */ issue_url: string }

// ---------------------------------------------------------------- bringing a record in
export interface LogOne { site: string; scope: Scope; correct: boolean; given?: string; key?: string; difficulty?: number; seconds?: number; timed?: boolean; at?: string; url?: string; note?: string; cause?: string }
/** What each of our fields is called in their file. Values: how their words map to ours, such as { type: { "Flaw": "lr.flaw" } }. */
export interface Mapping { columns: Partial<Record<'type' | 'correct' | 'given' | 'key' | 'at' | 'seconds' | 'difficulty' | 'timed' | 'id' | 'url' | 'note' | 'set' | 'section' | 'wrong', string>>; values: Record<string, Record<string, string>>; day_first?: boolean;
  /** The day and the test, when the rows do not say. */
  fixed?: { at?: string; set?: string };
  /** They did these questions a second time. False: they said it is the same list. Unset: nobody has said. */
  again?: boolean;
  /** Their answer to "3 missed, 1 right. Is that correct?", for that column. `flip`: it is the other way round. */
  result?: { column: string; flip: boolean };
  /** Their answer to a `key` question, for that column. */
  correct_is?: { column: string; as: 'key' | 'mark' };
  /** They said which of day and month comes first. */
  dates_sure?: boolean;
  /** Rows to leave out, and results put right, by row number from 1. */
  skip?: number[]; fix?: Record<string, 'true' | 'false'> }
/** What has to be answered before anything is saved. */
export type ImportAsk =
  | { kind: 'result'; column: string; missed: number; right: number; /** Empty cells read as the other side. */ empty: number; /** What the cells were taken to mean, so an even split can be told apart. */ reads?: { missed?: string[]; right?: string[] } }
  /** "Correct" in the same words as the answers: the right answer (`key`), or whether they were right (`mark`)? Rows of their own, and the counts, under each. */
  | { kind: 'key'; column: string; given: string; rows: { given: string; correct: string; key: boolean | null; mark: boolean | null }[]; key: { right: number; missed: number }; mark: { right: number; missed: number } }
  | { kind: 'dates'; example: string; month: string; day: string }
  | { kind: 'repeat'; rows: number; of: number; at: string }
  | { kind: 'exam'; exam: string };
export interface ImportDraft {
  id: string;
  name: string;
  state: 'draft' | 'saved' | 'undone';
  created_at: string;
  rows: number;
  columns: string[];
  sample: Record<string, string>[];
  mapping: Mapping;
  /** "42 answers, 9 missed, 2 unclear". */
  ready: number;
  missed: number;
  already: number;
  /** The first rows that will be left out, as a sample. `unclear_rows` counts them all. */
  unclear: { row: number; field: string; value: string; why: string }[];
  unclear_rows?: number;
  /** Every distinct topic word in the file and what we take it for. `to` null: not known, so its rows are left out. `sure` false: it could mean something else. */
  words?: { field: 'type' | 'correct'; value: string; to: string | null; rows: number; sure?: boolean }[];
  /** First and last day read, and rows with no date. */
  dates?: { from: string; to: string; undated: number } | null;
  /** The same file, brought in before. */
  before?: { id: string; added: number; at: string } | null;
  added: number;
  /** The site or file they came from. */
  source?: string;
  /** Not empty: `ready` is 0 and saving is refused until each is answered in the mapping. `waiting` rows are held back by it. */
  asks?: ImportAsk[];
  waiting?: number;
  /** How a column that had to be asked about is read now. */
  result?: { column: string; missed: number; right: number; asked: boolean; flip: boolean } | null;
  /** Every row that is not ready and not here already, by reason. Rows that never made it into `rows` are in it too. */
  left_out?: { why: string; rows: number }[];
  /** For `table`: each row's result as it will be saved. "" when it cannot be told. */
  reads?: ('true' | 'false' | '')[] | null;
  /** After a replace: answers read again, new ones, and ones this reading could not place, which stay as they were. */
  replaced?: { changed: number; added: number; kept: number };
  /** The rows carry no date of their own. */
  undated?: boolean;
  /** Cells of question text that were not kept. */
  left_behind?: number;
  /** An AI read these off a picture. Then `table` has every row, to be checked against it. */
  read_by?: string | null;
  table?: Record<string, string>[] | null;
}
/** Right and total by topic, off a progress page. `scope` null: we do not know the topic. */
export interface TopicTotal { topic: string; scope: Scope | null; right: number; n: number }
/** What a paste or a picture turned out to hold. */
export interface Brought { draft?: ImportDraft; totals?: TopicTotal[]; look?: boolean }
export type BringWay = 'file' | 'paste' | 'shots' | 'extension' | 'type';
export interface PrepSite {
  id: string; name: string; url: string;
  /** The ways its terms allow, best first. */
  ways: BringWay[];
  why: string | null; steps: string[]; comes: string[]; missing: string[]; terms_url: string | null;
  /** Someone has used these steps with a real account. */
  tried: boolean;
  listed: boolean; last_at: string | null; answers: number;
  /** The newest answer that came in. */
  upto: string | null;
}
export interface PrepSites { sites: PrepSite[]; checked: string }

// ---------------------------------------------------------------- sources, connect
export interface OfficialSource {
  id: string;
  exam: ExamId;
  name: string;
  publisher: string;
  /** "78 questions with keys" */
  what: string;
  how: 'fetch' | 'link';
  url: string;
  terms_url: string | null;
  state: 'none' | 'fetching' | 'ready' | 'failed';
  job: string | null;
  questions: number;
  error: { message: string; fix?: string } | null;
  /** When in the plan to use it. */
  when: string | null;
  /** Names to log a score under with POST /api/scores, for tests taken on the publisher's site. */
  log?: string[];
  /** Questions in the file that could not be read, with why. */
  dropped?: { question: string; why: string }[];
}
export interface Sources { official: OfficialSource[]; sites: { name: string; url: string; note: string }[] }
export interface Client {
  id: 'claude-code' | 'codex' | 'claude-desktop' | 'chatgpt' | 'antigravity';
  name: string;
  installed: boolean;
  connected: boolean;
  last_used_at: string | null;
  steps: { text: string; command?: string; file?: string }[];
  /** One honest line, such as "Works while the Claude app is open." */
  note?: string;
}
/** `ask` is a message to paste into any coding agent so it sets this up for them. */
export interface Connect { clients: Client[]; chats: { id?: string; source: string; threads: number; imported_at: string }[]; ask?: string }
/** What a chat export holds, before anything is saved. `study`: looks like studying, so tick it for them. `have`: already saved here. */
export interface ChatExport { id: string; source: 'Claude' | 'ChatGPT'; chats: { id: string; title: string; at: string | null; messages: number; first: string; study: boolean; have: boolean }[]; skipped: number }

/** The student's own changes to the app. */
export interface MyChange { id: string; say: string; state: 'draft' | 'trying' | 'kept' | 'undone'; at: string }
export interface Mine { live: string[]; changes: MyChange[]; trying: MyChange | null; draft: MyChange | null }
