import { useCallback, useEffect, useId, useLayoutEffect, useMemo, useRef, useState, type ReactNode } from 'react';
import type { Attachment, Provider, Skill } from '../types';
import { keep, kept } from '../core/drafts';
import type { Choice, Draft } from '../core/store';
import { Hint } from './Hint';
import { Icon } from './Icon';
import { Menu } from './Menu';
import { composing, FileChip } from './Transcript';

/** A slash command of the kit or the host. */
export interface Slash { name: string; hint?: string; run: (rest: string) => void }

export interface ComposerProps {
  onSend: (text: string, attachments: Attachment[]) => void;
  onStop?: (() => void) | undefined;
  running?: boolean;
  /** The reply waits for an answer that can be typed here. */
  answering?: boolean;
  queue?: Draft[];
  onUnqueue?: ((id: string) => void) | undefined;
  /** Send what waits now, shown when nothing is running. */
  onFlush?: (() => void) | undefined;
  upload?: ((f: File) => Promise<Attachment>) | undefined;
  providers?: Provider[];
  provider?: string;
  model?: string;
  effort?: string | undefined;
  onModel?: ((c: Choice) => void) | undefined;
  skills?: Skill[];
  skillsOn?: string[];
  onSkills?: ((ids: string[]) => void) | undefined;
  commands?: Slash[];
  placeholder?: string;
  disabled?: string | undefined;
  context?: ReactNode;
  note?: string | undefined;
  autoFocus?: boolean;
  /** Keeps a half-written message per chat. */
  draftKey?: string;
  /** Where the browser keeps those messages, so a reload does not lose them. Without it they last as long as the page. */
  keepIn?: string;
}

/** Half-written messages with their files, by chat. A file that finishes uploading while another chat is open finds its place here. */
interface Box { text: string; files: Up[]; tell?: () => void }
const drafts = new Map<string, Box>();
const MAX = 25 * 1024 * 1024;
const READS = /^(image\/(png|jpeg|gif|webp)|application\/(pdf|json|xml|x-yaml|javascript)|text\/)/;
const TEXTY = /\.(md|txt|csv|tsv|json|jsonl|ya?ml|toml|xml|html?|css|jsx?|tsx?|mjs|py|rb|go|rs|java|kt|swift|c|h|cpp|cs|php|sh|sql|log|diff|patch|tex)$/i;

interface Up { key: string; name: string; type: string; url?: string; done?: Attachment; error?: string }

export function Composer(p: ComposerProps) {
  const { queue = [], skills = [], skillsOn = [], commands = [], running = false, upload } = p;
  const key = p.draftKey ?? '';
  const [box] = useState<Box>(() => { const here = drafts.get(key), k = here ? undefined : kept(p.keepIn, key); return here ?? { text: k?.text ?? '', files: k?.files.map((done) => ({ key: done.id, name: done.name, type: done.type, ...(done.url ? { url: done.url } : {}), done })) ?? [] }; });
  const [text, setText] = useState(box.text);
  const [files, showFiles] = useState<Up[]>(box.files);
  const setFiles = useCallback((f: Up[] | ((s: Up[]) => Up[])) => { box.files = typeof f === 'function' ? f(box.files) : f; box.tell?.(); }, [box]);
  useEffect(() => { box.tell = () => showFiles(box.files); box.tell(); return () => { delete box.tell; }; }, [box]);
  const [warn, setWarn] = useState<string | null>(null);
  const [over, setOver] = useState(false);
  const [pick, setPick] = useState(0);
  const [shut, setShut] = useState(false);
  const area = useRef<HTMLTextAreaElement>(null);
  const file = useRef<HTMLInputElement>(null);
  const listId = useId();

  useEffect(() => {
    box.text = text;
    if (p.draftKey === undefined) return;
    if (text || files.length) drafts.set(key, box); else drafts.delete(key);
    const done = files.flatMap((f) => f.done ?? []);
    keep(p.keepIn, key, text || done.length ? { text, files: done } : null);
  }, [key, text, files, box, p.draftKey, p.keepIn]);
  const oldKey = useRef(key);
  useEffect(() => { if (oldKey.current !== key) { drafts.delete(oldKey.current); keep(p.keepIn, oldKey.current, null); oldKey.current = key; } }, [key, p.keepIn]); // a new chat got its id
  useLayoutEffect(() => {
    const a = area.current;
    if (!a) return;
    a.style.height = 'auto';
    a.style.height = `${Math.min(a.scrollHeight, Math.max(160, innerHeight * 0.32))}px`;
  }, [text]);
  useEffect(() => { if (p.autoFocus && !matchMedia('(pointer: coarse)').matches) area.current?.focus({ preventScroll: true }); }, [p.autoFocus, key]);

  const add = useCallback((list: File[]) => {
    if (!upload || !list.length) return;
    setWarn(null);
    for (const f of list) {
      if (!READS.test(f.type) && !TEXTY.test(f.name)) { setWarn(`${f.name} cannot be read here. Use an image, a PDF or a text file.`); continue; }
      if (f.size > MAX) { setWarn(`${f.name} is over 25 MB.`); continue; }
      const k = `${f.name}${Math.random()}`;
      setFiles((s) => [...s, { key: k, name: f.name, type: f.type, ...(f.type.startsWith('image/') ? { url: URL.createObjectURL(f) } : {}) }]);
      upload(f).then((done) => setFiles((s) => s.map((x) => (x.key === k ? { ...x, done } : x))), (e) => { setFiles((s) => s.filter((x) => x.key !== k)); setWarn(`${f.name} did not upload. ${e instanceof Error ? e.message : ''}`); });
    }
  }, [upload, setFiles]);

  // ---- slash menu
  const slash = shut || p.disabled ? null : /^\/([^\s]*)$/.exec(text);
  const found = useMemo(() => {
    if (!slash) return [];
    const q = slash[1]!.toLowerCase();
    const hit = (s: string) => s.toLowerCase().includes(q);
    return [
      ...commands.filter((c) => hit(c.name)).map((c) => ({ id: `c${c.name}`, name: c.name, hint: c.hint, on: undefined as boolean | undefined, skill: false, go: () => c.run('') })),
      ...(p.onSkills ? skills.filter((s) => hit(s.name)).slice(0, 40).map((s) => ({ id: `s${s.id}`, name: s.name, hint: s.description, on: skillsOn.includes(s.id), skill: true, go: () => p.onSkills!(skillsOn.includes(s.id) ? skillsOn.filter((x) => x !== s.id) : [...skillsOn, s.id]) })) : []),
    ];
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [slash?.[1], commands, skills, skillsOn, p.onSkills]);
  const at = Math.min(pick, Math.max(0, found.length - 1));
  const choose = (i: number) => { const f = found[i]; if (!f) return; setText(''); setPick(0); f.go(); area.current?.focus(); };
  useEffect(() => { if (slash) document.getElementById(`${listId}-${at}`)?.scrollIntoView({ block: 'nearest' }); }, [at, slash, listId]);

  const busy = files.some((f) => !f.done);
  const ready = (text.trim() !== '' || files.length > 0) && !busy && !p.disabled;
  const send = () => {
    if (!ready) return;
    const m = /^\/(\S+)\s+([\s\S]+)$/.exec(text.trim()), c = m && commands.find((x) => x.name === m[1]);
    if (c) c.run(m[2]!); else p.onSend(text.trim(), files.flatMap((f) => (f.done ? [{ ...f.done, ...(f.url && !f.done.url ? { url: f.url } : {}) }] : [])));
    setText(''); setFiles([]); setWarn(null);
  };

  const onKey = (e: React.KeyboardEvent) => {
    if (composing(e)) return;
    if (slash && found.length) {
      if (e.key === 'ArrowDown' || e.key === 'ArrowUp') { e.preventDefault(); setPick((at + (e.key === 'ArrowDown' ? 1 : -1) + found.length) % found.length); return; }
      if (e.key === 'Enter' || e.key === 'Tab') { e.preventDefault(); choose(at); return; }
      if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); setShut(true); return; }
    }
    if (e.key === 'Enter' && !e.shiftKey && !matchMedia('(pointer: coarse)').matches) { e.preventDefault(); send(); }
    else if (e.key === 'Escape' && running && p.onStop) { e.preventDefault(); e.stopPropagation(); p.onStop(); }
  };
  const onPaste = (e: React.ClipboardEvent) => {
    const got = [...e.clipboardData.files];
    const t = e.clipboardData.getData('text/plain');
    if (got.length && upload && !t.trim()) { e.preventDefault(); add(got.map((f) => (/^image\.\w+$/.test(f.name) ? new File([f], `Pasted image.${f.type.split('/')[1]}`, { type: f.type }) : f))); return; }
    if (t.length > 6000 && upload) { e.preventDefault(); add([new File([t], 'Pasted text.txt', { type: 'text/plain' })]); }
  };

  const onSkills = skills.filter((s) => skillsOn.includes(s.id));
  return (
    <div className="ck-composer" data-over={over || undefined}
      onDragOver={(e) => { if (upload && [...e.dataTransfer.types].includes('Files')) { e.preventDefault(); setOver(true); } }}
      onDragLeave={(e) => { if (!e.currentTarget.contains(e.relatedTarget as Node)) setOver(false); }}
      onDrop={(e) => { setOver(false); if (upload && e.dataTransfer.files.length) { e.preventDefault(); add([...e.dataTransfer.files]); } }}>
      {queue.length ? (
        <ul className="ck-queue" aria-label="Waiting to go out">{queue.map((d, i) => (
          <li key={d.id} data-failed={d.error ? true : undefined}>
            <span className="ck-queuetext">{d.text || d.attachments.map((a) => a.name).join(', ')}{d.error ? <small>Not sent. {d.error}</small> : null}</span>
            {(!running || (p.answering && d.error)) && i === 0 && p.onFlush ? <button type="button" className="ck-link" onClick={p.onFlush}>{d.error ? 'Try again' : 'Send now'}</button> : running && i === 0 ? <span className="ck-rowmeta">Next</span> : null}
            {p.onUnqueue ? <button type="button" className="ck-iconbtn" aria-label="Take back" title="Take back to edit" onClick={() => { p.onUnqueue!(d.id); setText((t) => (t ? `${t}\n${d.text}` : d.text)); setFiles((f) => [...f, ...d.attachments.map((a) => ({ key: a.id, name: a.name, type: a.type, ...(a.url ? { url: a.url } : {}), done: a }))]); area.current?.focus(); }}><Icon name="edit" size={14} /></button> : null}
          </li>
        ))}</ul>
      ) : null}
      {warn ? <p className="ck-warn" role="alert">{warn}</p> : null}
      <div className="ck-field" data-off={p.disabled ? true : undefined}>
        {slash && found.length ? (
          <div className="ck-pop ck-slash" data-up role="listbox" id={listId} aria-label="Commands and skills">
            {found.map((f, i) => (
              <button key={f.id} id={`${listId}-${i}`} type="button" role="option" tabIndex={-1} aria-selected={i === at} onPointerMove={() => setPick(i)} onMouseDown={(e) => e.preventDefault()} onClick={() => choose(i)}>
                <span className="ck-slashname">/{f.name}</span><span className="ck-slashhint">{f.hint}</span>{f.skill ? <span className="ck-switch" data-on={f.on || undefined}>{f.on ? 'On' : 'Off'}</span> : null}
              </button>
            ))}
          </div>
        ) : null}
        {files.length || onSkills.length ? (
          <div className="ck-chips">
            {onSkills.map((s) => <span key={s.id} className="ck-chip">/{s.name}<button type="button" aria-label={`Turn off ${s.name}`} onClick={() => p.onSkills?.(skillsOn.filter((x) => x !== s.id))}><Icon name="close" size={11} /></button></span>)}
            {files.map((f) => <FileChip key={f.key} a={{ id: f.key, name: f.name, type: f.type, size: 0, ...(f.url ? { url: f.url } : {}) }} busy={!f.done} onRemove={() => setFiles((s) => s.filter((x) => x.key !== f.key))} />)}
          </div>
        ) : null}
        <textarea ref={area} rows={1} value={text} disabled={!!p.disabled} placeholder={p.disabled ?? p.placeholder ?? 'Ask anything'} aria-label="Message" aria-controls={slash ? listId : undefined} aria-activedescendant={slash && found.length ? `${listId}-${at}` : undefined}
          onChange={(e) => { setText(e.target.value); setShut(false); setPick(0); }} onKeyDown={onKey} onPaste={onPaste} enterKeyHint="enter" />
        <div className="ck-bar">
          {upload ? <><button type="button" className="ck-iconbtn" aria-label="Add a file" title="Add a file" disabled={!!p.disabled} onClick={() => file.current?.click()}><Icon name="clip" /></button><input ref={file} type="file" multiple hidden onChange={(e) => { add([...(e.target.files ?? [])]); e.target.value = ''; }} /></> : null}
          {p.context}
          {p.onModel && p.providers?.length ? <ModelPicker providers={p.providers} choice={{ provider: p.provider ?? '', model: p.model ?? '', ...(p.effort ? { effort: p.effort } : {}) }} onChange={p.onModel} /> : null}
          <span className="ck-spacer" />
          {running && p.onStop ? <button type="button" className="ck-stop" aria-label="Stop" title="Stop (Esc)" onClick={p.onStop}><i /></button> : null}
          {!running || p.answering || text.trim() || files.length ? <button type="button" className="ck-send" aria-label={p.answering ? 'Send answer' : running ? 'Send next' : 'Send'} title={running && !p.answering ? 'Send when this reply ends' : 'Send'} disabled={!ready} onClick={send}><Icon name="up" size={17} /></button> : null}
        </div>
      </div>
      {p.note ? <p className="ck-note">{p.note}</p> : null}
    </div>
  );
}

const cap = (s: string) => (s === 'xhigh' ? 'Extra high' : s.charAt(0).toUpperCase() + s.slice(1));

export function ModelPicker({ providers, choice, onChange }: { providers: Provider[]; choice: Choice; onChange: (c: Choice) => void }) {
  const model = providers.find((p) => p.id === choice.provider)?.models.find((m) => m.id === choice.model);
  const efforts = model?.efforts ?? [], effort = choice.effort ?? model?.default_effort;
  return (
    <Menu up name={`Model: ${model?.name ?? (choice.model || 'none chosen')}${effort && efforts.length ? `, ${cap(effort)}` : ''}`} className="ck-modelbtn" label={<><span>{model?.name ?? (choice.model || 'Choose a model')}</span>{effort && efforts.length ? <span className="ck-dim">{cap(effort)}</span> : null}<Icon name="down" size={12} /></>}>
      {(close) => (
        <div className="ck-models">
          {providers.map((p) => {
            const ready = p.installed && p.signed_in;
            return (
              <section key={p.id}>
                <h4>{p.name}{ready && p.note ? <small>{p.note}</small> : null}</h4>
                {ready ? p.models.map((m) => {
                  const on = p.id === choice.provider && m.id === choice.model;
                  return <button key={m.id} type="button" role="menuitemradio" aria-checked={on} onClick={() => { const keep = choice.effort && m.efforts?.includes(choice.effort) ? choice.effort : m.default_effort; onChange({ provider: p.id, model: m.id, ...(keep ? { effort: keep } : {}) }); close(); }}><span>{m.name}{m.hint ? <small>{m.hint}</small> : null}</span>{on ? <Icon name="check" size={14} /> : null}</button>;
                }) : <p className="ck-fix"><Hint>{p.fix ?? (p.installed ? 'Not signed in.' : 'Not installed.')}</Hint></p>}
              </section>
            );
          })}
          {efforts.length > 1 ? (
            <section><h4>Thinking</h4><div className="ck-seg" role="group" aria-label="Thinking">{efforts.map((e) => <button key={e} type="button" role="menuitemradio" aria-checked={e === effort} onClick={() => onChange({ ...choice, effort: e })}>{cap(e)}</button>)}</div></section>
          ) : null}
        </div>
      )}
    </Menu>
  );
}
