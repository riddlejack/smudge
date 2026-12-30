/* The contract between a server and the chat kit. Backends differ, these do not. */

// ---------------------------------------------------------------- events

/** One event. Sent over SSE and stored, so a reload replays the thread. */
export type Ev =
  /** What the person sent. Written by the server before the turn starts. */
  | { t: 'user'; id: string; text: string; attachments?: Attachment[]; at?: string }
  /** A reply begins. */
  | { t: 'turn'; id: string; thread: string; provider: string; model: string; at?: string }
  /** Reasoning. Text may be empty: the row then reads "Thought for 6 s". */
  | { t: 'think'; id: string; delta?: string; done?: boolean; ms?: number }
  | { t: 'text'; id: string; delta: string }
  /** Sent again with the same id to update. `label` is plain words: "Read question 14". */
  | { t: 'tool'; id: string; name: string; label: string; input?: unknown; state: ToolState; output?: unknown; ms?: number }
  | { t: 'show'; id: string; spec: Figure; title?: string }
  /** Answered with POST /threads/:id/answer. */
  | { t: 'ask'; id: string; kind: 'approve' | 'question'; title: string; detail?: string; options?: AskOption[]; multi?: boolean; free?: boolean }
  /** The ask was answered here or elsewhere. `value` is an option id, several ids, or free text. */
  | { t: 'answered'; id: string; value: AskValue }
  /** Drop the message with this id and everything after it. Sent before a retry or an edit in place. */
  | { t: 'rewind'; id: string }
  | { t: 'title'; text: string }
  | { t: 'usage'; prompt: number; cached: number; output: number; window?: number }
  | { t: 'end'; why: 'done' | 'stopped' | 'error'; error?: { message: string; fix?: string } };

/** `seq` is the SSE `id:`. It only goes up within a thread. Gaps are fine. */
export interface StoredEv { seq: number; ev: Ev }

export type ToolState = 'running' | 'ok' | 'failed';
export type AskOption = string | { id: string; label: string; hint?: string };
export type AskValue = string | string[];

// ---------------------------------------------------------------- threads

export type ThreadStatus = 'idle' | 'running' | 'needs-you' | 'error';

export interface Thread {
  id: string;
  title: string;
  provider: string;
  model: string;
  effort?: string;
  status: ThreadStatus;
  /** ISO time of the last event. */
  updated: string;
  unread?: boolean;
  archived?: boolean;
  /** One line under the title in the list, such as what the agent is doing now. */
  preview?: string;
  /** Skill ids that are on for this chat. Off by default. */
  skills?: string[];
  /** The message this side chat was started from. */
  side_of?: { thread: string; message_id: string; quote?: string };
  /** A thread that lives in another app. `url` opens it there. */
  source?: { name: string; url?: string };
  /** False hides the composer (read only). Default true. */
  can_reply?: boolean;
  /** False hides the model picker, retry and edit. Default true. Use for threads from another app. */
  can_change?: boolean;
}

export interface NewThread {
  provider: string;
  model: string;
  effort?: string;
  title?: string;
  /** What this chat is about, such as a question id. Free form, host defined. */
  about?: unknown;
  side_of?: Thread['side_of'];
  skills?: string[];
}

export type ThreadPatch = Partial<Pick<Thread, 'title' | 'archived' | 'provider' | 'model' | 'effort' | 'skills' | 'unread'>>;

// ---------------------------------------------------------------- messages (what the reducer builds from events)

export type Part =
  | { type: 'text'; id: string; text: string }
  | { type: 'think'; id: string; text: string; done: boolean; ms?: number }
  | { type: 'tool'; id: string; name: string; label: string; input?: unknown; output?: unknown; state: ToolState | 'stopped'; ms?: number }
  | { type: 'show'; id: string; spec: Figure; title?: string }
  | { type: 'ask'; id: string; kind: 'approve' | 'question'; title: string; detail?: string; options: { id: string; label: string; hint?: string }[]; multi: boolean; free: boolean; answer?: AskValue; closed?: boolean };

export interface UserMessage {
  role: 'user';
  id: string;
  text: string;
  attachments: Attachment[];
  at?: string;
  /** Shown before the server confirmed it. */
  pending?: boolean;
  /** It left the queue by itself, so the page does not move for it. */
  auto?: boolean;
}

export interface AssistantMessage {
  role: 'assistant';
  id: string;
  provider: string;
  model: string;
  parts: Part[];
  status: 'running' | 'done' | 'stopped' | 'error';
  error?: { message: string; fix?: string };
  usage?: Usage;
  at?: string;
}

export type Message = UserMessage | AssistantMessage;

export interface Usage { prompt: number; cached: number; output: number; window?: number }

export interface Attachment {
  id: string;
  name: string;
  /** MIME type. */
  type: string;
  size: number;
  /** Same-origin or data: URL for a preview. */
  url?: string;
}

// ---------------------------------------------------------------- providers, skills

export interface Provider {
  id: string;
  /** "Claude Code", "Codex", "Antigravity" */
  name: string;
  installed: boolean;
  signed_in: boolean;
  models: Model[];
  /** Model id used for a new chat. */
  default?: string;
  /** What to do when it is not ready: "Run `claude` once and sign in". */
  fix?: string;
  /** One line under the composer: "Runs on your Claude plan. Saved here, not in the Claude app." */
  note?: string;
}

export interface Model { id: string; name: string; efforts?: string[]; default_effort?: string; hint?: string }

/** One of the person's own skills. */
export interface Skill { id: string; name: string; description?: string }

/** Exactly what the model was sent for one reply. */
export interface Sent {
  parts: { name: string; text: string; tokens?: number }[];
  /** Total prompt tokens as the provider counted them. */
  prompt?: number;
  cached?: number;
  /** The command that ran, without secrets. */
  command?: string;
}

// ---------------------------------------------------------------- figures

export type Figure =
  | { kind: 'mermaid'; source: string }
  | GeometryFigure
  | PlotFigure
  | ChartFigure
  | { kind: 'table'; columns: string[]; rows: (string | number | null)[][]; caption?: string; /** index of the row or column to stress */ highlight?: { row?: number; column?: number } }
  | NumberLineFigure
  | VennFigure
  | { kind: 'argument'; premises: string[]; gap?: string; conclusion: string }
  | { kind: 'steps'; items: (string | { title: string; detail?: string })[] }
  | { kind: 'question'; question_id?: string; question?: QuestionSpec }
  | { kind: 'svg'; source: string }
  | { kind: 'html'; source: string; height?: number }
  /** A host's own kind, drawn by its renderer. */
  | { kind: `x-${string}`; [key: string]: unknown };

/** A point is given exactly or by what must be true of it. Units are the figure's own; y goes up. Angles in degrees. */
export type PointSpec =
  | [number, number]
  /** A step from a point: `angle` turns counterclockwise from +x, or from the ray `from`->`toward`. */
  | { from: string; dist: number; angle: number; toward?: string }
  /** Known distances from two points. `side` picks which of the two answers, seen walking first to second. */
  | { dist: Record<string, number>; side?: 'left' | 'right' }
  /** Known angles at two points: ASA. { angles: { A: 40, B: 60 } } */
  | { angles: Record<string, number>; side?: 'left' | 'right' }
  /** A share of the way along: { on: ['A','B'], at: 0.4 }. Default the middle. */
  | { on: [string, string]; at?: number }
  /** Foot of the perpendicular from `foot` to the line. */
  | { foot: string; on: [string, string] }
  /** Where two lines cross. */
  | { meet: [[string, string], [string, string]] }
  /** On a named circle, at an angle from +x. */
  | { circle: string; at: number };

export interface GeometryFigure {
  kind: 'geometry';
  points: Record<string, PointSpec>;
  segments?: ([string, string] | { ends: [string, string]; label?: string; ticks?: number; arrows?: number; dash?: boolean; /** goes on past its ends */ extend?: 'both' | 'start' | 'end'; strong?: boolean })[];
  circles?: { id?: string; center: string; radius?: number; through?: string; label?: string; fill?: boolean; dash?: boolean }[];
  polygons?: { points: string[]; fill?: boolean | 'accent' | 'quiet'; label?: string }[];
  /** `at` is the vertex, `from` and `to` lie on the two rays. Drawn on the side under 180 unless `reflex`. */
  angles?: { at: string; from: string; to: string; label?: string; right?: boolean; arcs?: number; reflex?: boolean }[];
  /** Free text at a point or coordinate. */
  labels?: { at: string | [number, number]; text: string }[];
  /** Points to dot and name. Default: all are named with their key and none are dotted. */
  marks?: { point: string; label?: string | false; dot?: boolean }[];
  /** [xmin, ymin, xmax, ymax]. Default fits everything. */
  view?: [number, number, number, number];
  /** Left out: the kit compares number labels with the drawing and says "Not drawn to scale" when they disagree. */
  to_scale?: boolean;
  caption?: string;
}

export interface AxisSpec { min?: number; max?: number; label?: string; step?: number }

export interface PlotFigure {
  kind: 'plot';
  /** `expr` in x: "x^2 - 2", "sqrt(x)", "abs(x-1)", "2sin(x)". A vertical line is "x = 3". */
  functions?: { expr: string; label?: string; domain?: [number, number]; dash?: boolean; tone?: Tone }[];
  points?: { x: number; y: number; label?: string; open?: boolean; tone?: Tone }[];
  /** Shade where the condition holds: "y > 2x - 1", or between two curves over a domain. */
  regions?: ({ where: string; label?: string } | { between: [string, string]; domain?: [number, number]; label?: string })[];
  x?: AxisSpec | [number, number];
  y?: AxisSpec | [number, number];
  /** Same scale on both axes. */
  equal?: boolean;
  caption?: string;
}

export type Tone = 'accent' | 'second' | 'missed' | 'quiet';

export interface ChartFigure {
  kind: 'chart';
  type: 'bar' | 'line' | 'scatter' | 'box';
  /** Category or x labels for bar, line and box. */
  categories?: (string | number)[];
  /** bar, line: numbers. scatter: [x, y]. box: { min, q1, median, q3, max } per category. */
  series: { name?: string; data: (number | null | [number, number] | { min: number; q1: number; median: number; q3: number; max: number; outliers?: number[] })[] }[];
  x?: AxisSpec;
  y?: AxisSpec;
  /** After each value: "%", " min". */
  unit?: string;
  stacked?: boolean;
  /** Bars run sideways. Chosen by itself when names are long. */
  horizontal?: boolean;
  caption?: string;
}

export interface NumberLineFigure {
  kind: 'numberline';
  min: number;
  max: number;
  step?: number;
  points?: { at: number; label?: string; open?: boolean }[];
  /** Leave `from` or `to` out for a ray. */
  intervals?: { from?: number; to?: number; open_from?: boolean; open_to?: boolean; label?: string }[];
  caption?: string;
}

export interface VennFigure {
  kind: 'venn';
  /** Two or three. */
  sets: { label: string }[];
  /** Keyed by set index: "0", "1", "01", "12", "012", and "none" for outside. */
  regions?: Record<string, string | number>;
  shade?: string[];
  caption?: string;
}

export interface QuestionSpec {
  id?: string;
  stem: string;
  passage?: string;
  figure?: Figure;
  choices?: { id: string; text: string }[];
  /** Pick several. */
  multi?: boolean;
  /** Left out until the person has answered. */
  key?: string | string[];
  explanation?: { key_step?: string; trap?: string; full?: string };
  /** What the person answered. With it the card opens as answered, also after a reload. */
  picked?: string | string[];
}
