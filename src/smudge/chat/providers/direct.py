"""Direct API keys: Anthropic, OpenAI, Gemini. Plain HTTPS and server-sent events, no SDK.

They keep nothing, so every message carries the whole chat. The tool loop runs here.
Keys live in one file only this person can read, or in the usual environment variables.
"""
from __future__ import annotations

import base64
import json
import os
import re
import threading
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Iterator

from .base import Ask, Done, File, Provider, ProviderError, Turn, explain

ROUNDS = 12                 # tool rounds in one reply


class Direct(Provider):
    env = ""
    base = ""

    def __init__(self, keys: Path):
        self.keys = keys
        self.open: dict[str, Any] = {}

    # ---- the key ----
    def _saved(self) -> dict[str, str]:
        try:
            return json.loads(self.keys.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    def key(self) -> str | None:
        return self._saved().get(self.id) or os.environ.get(self.env)

    def set_key(self, key: str | None) -> None:
        all_ = self._saved()
        all_.pop(self.id, None)
        if key and key.strip():
            all_[self.id] = key.strip()
        fd = os.open(self.keys, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(all_, f)

    # ---- http ----
    def headers(self, key: str) -> dict[str, str]:
        return {"Authorization": f"Bearer {key}"}

    def _http(self, path: str, body: dict[str, Any] | None = None, timeout: float = 300) -> Any:
        key = self.key()
        if not key:
            raise ProviderError(f"{self.name} has no API key yet.", "Add one in Settings.", "signin")
        req = urllib.request.Request(self.base + path, json.dumps(body).encode() if body is not None else None, {"Content-Type": "application/json", **self.headers(key)})
        try:
            return urllib.request.urlopen(req, timeout=timeout)
        except urllib.error.HTTPError as e:
            raw = e.read().decode("utf-8", "replace")
            try:
                found = json.loads(raw)
                err = (found[0] if isinstance(found, list) else found)["error"]
                raw = f"{err.get('type') or err.get('status') or ''} {err.get('message') or ''}"
            except (ValueError, KeyError, TypeError, AttributeError):
                pass
            raise explain(self.name, f"{e.code} {raw}", "Check the API key in Settings.") from None
        except (OSError, urllib.error.URLError) as e:
            raise ProviderError(f"{self.name} could not be reached.", f"Check the connection and retry. ({getattr(e, 'reason', e)})"[:200]) from None

    def _events(self, ask: Ask, path: str, body: dict[str, Any], turn: Turn) -> Iterator[dict[str, Any]]:
        r = self.open[ask.thread] = self._http(path, body)
        try:
            for line in r:
                if turn.stopping.is_set():
                    return
                if line.startswith(b"data:") and line[5:].strip() not in (b"", b"[DONE]"):
                    yield json.loads(line[5:])
        except (OSError, ValueError, AttributeError) as e:                  # AttributeError: closed under us by stop()
            if not turn.stopping.is_set():
                raise ProviderError(f"The connection to {self.name} dropped.", f"Retry. ({type(e).__name__})") from None
        finally:
            self.open.pop(ask.thread, None)
            r.close()

    def stop(self, thread: str) -> None:
        r = self.open.get(thread)
        if r:
            threading.Thread(target=r.close, daemon=True).start()

    # ---- one message ----
    def run(self, ask: Ask, turn: Turn) -> Done:
        messages = self.begin(ask)
        total = {"prompt": 0, "cached": 0, "output": 0, "window": 0}
        for _ in range(ROUNDS):
            calls = self.round(ask, messages, turn, total)
            if turn.stopping.is_set():
                return Done("stopped", None, total if total["prompt"] else None, f"POST {self.base}")
            if not calls:
                return Done("done", None, total, f"POST {self.base}")
            self.results(messages, [(c, *turn.call(c["name"], c["args"], c["id"])) for c in calls])
        raise ProviderError("The model kept using tools without answering.", "Retry, or ask for one thing at a time.")

    def begin(self, ask: Ask) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for m in ask.past:
            note = "".join(f"\n[attached {n}]" for n in m.get("names") or [])
            out.append(self.said(m["role"], [{"text": (m["text"] + note).strip()}]))
        side = [{"text": ask.history}] if ask.history and not ask.past else []
        out.append(self.said("user", [*side, *({"text": f'<file name="{f.name}">\n{f.text}\n</file>'} if f.text is not None else {"file": f} for f in ask.files), {"text": ask.text}]))
        return out

    def said(self, role: str, parts: list[dict[str, Any]]) -> dict[str, Any]: raise NotImplementedError
    def round(self, ask: Ask, messages: list[dict[str, Any]], turn: Turn, total: dict[str, int]) -> list[dict[str, Any]]: raise NotImplementedError
    def results(self, messages: list[dict[str, Any]], done: list[tuple[dict[str, Any], str, bool]]) -> None: raise NotImplementedError
    def models(self) -> list[dict[str, Any]]: raise NotImplementedError

    def status(self) -> dict[str, Any]:
        out: dict[str, Any] = {"id": self.id, "name": self.name, "installed": True, "signed_in": False, "models": [], "note": "Runs on your API key and is billed to it. This chat is saved here."}
        if not self.key():
            return out | {"installed": False, "fix": "Add an API key in Settings."}
        try:
            out["models"] = self.models()
        except ProviderError as e:
            return out | {"fix": "That key was not accepted. Check it and save it again." if e.kind == "signin" else " ".join(x for x in (e.message, e.fix) if x)}
        return out | {"signed_in": True, "default": self.pick(out["models"])}

    def pick(self, models: list[dict[str, Any]]) -> str | None:
        return models[0]["id"] if models else None


def b64(f: File) -> str:
    return base64.b64encode(f.path.read_bytes()).decode()


def parsed(text: str) -> dict[str, Any]:
    try:
        v = json.loads(text or "{}")
        return v if isinstance(v, dict) else {}
    except ValueError:
        return {}


class Anthropic(Direct):
    id, name, env, base = "anthropic", "Claude API", "ANTHROPIC_API_KEY", "https://api.anthropic.com/v1"

    def headers(self, key: str) -> dict[str, str]:
        return {"x-api-key": key, "anthropic-version": "2023-06-01"}

    def models(self) -> list[dict[str, Any]]:
        out = []
        for m in json.load(self._http("/models?limit=100", timeout=20))["data"]:
            effort = (m.get("capabilities") or {}).get("effort") or {}
            levels = [k for k in ("low", "medium", "high", "xhigh", "max") if (effort.get(k) or {}).get("supported")]
            out.append({"id": m["id"], "name": m.get("display_name") or m["id"], **({"efforts": levels, "default_effort": "medium"} if levels else {})})
        return out

    def pick(self, models: list[dict[str, Any]]) -> str | None:
        return next((m["id"] for m in models if "sonnet" in m["id"]), None) or super().pick(models)

    def said(self, role: str, parts: list[dict[str, Any]]) -> dict[str, Any]:
        return {"role": role, "content": [{"type": "document" if p["file"].type == "application/pdf" else "image", "source": {"type": "base64", "media_type": p["file"].type, "data": b64(p["file"])}}
                                          if "file" in p else {"type": "text", "text": p["text"]} for p in parts]}

    def round(self, ask: Ask, messages: list[dict[str, Any]], turn: Turn, total: dict[str, int]) -> list[dict[str, Any]]:
        body: dict[str, Any] = {"model": ask.model, "max_tokens": 16000, "stream": True, "messages": messages, "cache_control": {"type": "ephemeral"}, "system": ask.system,
                                "tools": [{"name": t["name"], "description": t["description"], "input_schema": t["schema"]} for t in ask.tools]}
        if ask.effort:
            body |= {"thinking": {"type": "adaptive", "display": "summarized"}, "output_config": {"effort": ask.effort}}
        blocks: dict[int, dict[str, Any]] = {}
        for e in self._events(ask, "/messages", body, turn):
            t = e["type"]
            if t == "message_start":
                u = e["message"]["usage"]
                cached = u.get("cache_read_input_tokens") or 0
                total["prompt"] += (u.get("input_tokens") or 0) + cached + (u.get("cache_creation_input_tokens") or 0)
                total["cached"] += cached
            elif t == "content_block_start":
                b = blocks[e["index"]] = dict(e["content_block"])
                if b["type"] == "tool_use":
                    b["json"] = ""
                    turn.tool_start(b["id"], b["name"])
                elif b["type"] == "thinking":
                    turn.think()
            elif t == "content_block_delta":
                b, d = blocks[e["index"]], e["delta"]
                if d["type"] == "text_delta":
                    b["text"] += d["text"]
                    turn.text(d["text"])
                elif d["type"] == "thinking_delta":
                    b["thinking"] = b.get("thinking", "") + d["thinking"]
                    turn.think(d["thinking"])
                elif d["type"] == "signature_delta":
                    b["signature"] = d["signature"]
                elif d["type"] == "input_json_delta":
                    b["json"] += d["partial_json"]
            elif t == "message_delta":
                total["output"] += (e.get("usage") or {}).get("output_tokens") or 0
            elif t == "error":
                raise explain(self.name, f"{e['error'].get('type')} {e['error'].get('message')}", "Check the API key in Settings.")
        for b in blocks.values():
            if b["type"] == "tool_use":
                b["input"] = parsed(b.pop("json"))
        messages.append({"role": "assistant", "content": list(blocks.values())})            # thinking goes back as it came
        return [{"id": b["id"], "name": b["name"], "args": b["input"]} for b in blocks.values() if b["type"] == "tool_use"]

    def results(self, messages: list[dict[str, Any]], done: list[tuple[dict[str, Any], str, bool]]) -> None:
        messages.append({"role": "user", "content": [{"type": "tool_result", "tool_use_id": c["id"], "content": text, "is_error": failed} for c, text, failed in done]})


class OpenAI(Direct):
    id, name, env, base = "openai", "OpenAI API", "OPENAI_API_KEY", "https://api.openai.com/v1"

    def models(self) -> list[dict[str, Any]]:
        found = sorted(json.load(self._http("/models", timeout=20))["data"], key=lambda m: m.get("created") or 0, reverse=True)
        keep = [m["id"] for m in found if re.match(r"gpt-\d", m["id"]) and not re.search(r"audio|realtime|image|search|transcribe|tts|instruct|\d{4}-\d\d-\d\d|codex", m["id"])]
        return [{"id": m, "name": m, "efforts": ["low", "medium", "high"], "default_effort": "low"} for m in keep[:20]]

    def said(self, role: str, parts: list[dict[str, Any]]) -> dict[str, Any]:
        def one(p: dict[str, Any]) -> dict[str, Any]:
            if "file" not in p:
                return {"type": "input_text" if role == "user" else "output_text", "text": p["text"]}
            data = f"data:{p['file'].type};base64,{b64(p['file'])}"
            return {"type": "input_file", "filename": p["file"].name, "file_data": data} if p["file"].type == "application/pdf" else {"type": "input_image", "image_url": data}
        return {"role": role, "content": [one(p) for p in parts]}

    def round(self, ask: Ask, messages: list[dict[str, Any]], turn: Turn, total: dict[str, int]) -> list[dict[str, Any]]:
        body: dict[str, Any] = {"model": ask.model, "instructions": ask.system, "input": messages, "stream": True, "store": False, "include": ["reasoning.encrypted_content"],
                                "tools": [{"type": "function", "name": t["name"], "description": t["description"], "parameters": t["schema"], "strict": False} for t in ask.tools]}
        if ask.effort:
            body["reasoning"] = {"effort": ask.effort, "summary": "auto"}
        items: list[dict[str, Any]] = []
        for e in self._events(ask, "/responses", body, turn):
            t = e.get("type")
            if t == "response.output_text.delta":
                turn.text(e["delta"])
            elif t == "response.reasoning_summary_text.delta":
                turn.think(e["delta"])
            elif t == "response.output_item.added":
                if e["item"]["type"] == "function_call":
                    turn.tool_start(e["item"]["call_id"], e["item"]["name"])
                elif e["item"]["type"] == "reasoning":
                    turn.think()
            elif t == "response.output_item.done":
                items.append(e["item"])
            elif t in ("response.completed", "response.incomplete"):
                u = e["response"].get("usage") or {}
                total["prompt"] += u.get("input_tokens") or 0
                total["cached"] += (u.get("input_tokens_details") or {}).get("cached_tokens") or 0
                total["output"] += u.get("output_tokens") or 0
            elif t in ("response.failed", "error"):
                err = e.get("error") or (e.get("response") or {}).get("error") or e
                raise explain(self.name, f"{err.get('code')} {err.get('message')}", "Check the API key in Settings.")
        messages += items
        return [{"id": i["call_id"], "name": i["name"], "args": parsed(i["arguments"])} for i in items if i["type"] == "function_call"]

    def results(self, messages: list[dict[str, Any]], done: list[tuple[dict[str, Any], str, bool]]) -> None:
        messages += [{"type": "function_call_output", "call_id": c["id"], "output": text} for c, text, _ in done]


class Gemini(Direct):
    id, name, env, base = "gemini", "Gemini API", "GEMINI_API_KEY", "https://generativelanguage.googleapis.com/v1beta"

    def headers(self, key: str) -> dict[str, str]:
        return {"x-goog-api-key": key}

    def models(self) -> list[dict[str, Any]]:
        return [{"id": m["name"].removeprefix("models/"), "name": m.get("displayName") or m["name"]} for m in json.load(self._http("/models?pageSize=200", timeout=20))["models"]
                if "generateContent" in m.get("supportedGenerationMethods", []) and "gemini" in m["name"] and not re.search(r"image|tts|audio|embedding|live|robotics|computer", m["name"])]

    def said(self, role: str, parts: list[dict[str, Any]]) -> dict[str, Any]:
        return {"role": "user" if role == "user" else "model",
                "parts": [{"inlineData": {"mimeType": p["file"].type, "data": b64(p["file"])}} if "file" in p else {"text": p["text"]} for p in parts]}

    def round(self, ask: Ask, messages: list[dict[str, Any]], turn: Turn, total: dict[str, int]) -> list[dict[str, Any]]:
        body = {"systemInstruction": {"parts": [{"text": ask.system}]}, "contents": messages, "generationConfig": {"thinkingConfig": {"includeThoughts": True}},
                "tools": [{"functionDeclarations": [{"name": t["name"], "description": t["description"], "parametersJsonSchema": t["schema"]} for t in ask.tools]}]}
        parts: list[dict[str, Any]] = []
        calls: list[dict[str, Any]] = []
        used: dict[str, Any] = {}
        for e in self._events(ask, f"/models/{ask.model}:streamGenerateContent?alt=sse", body, turn):
            if "error" in e:
                raise explain(self.name, f"{e['error'].get('status')} {e['error'].get('message')}", "Check the API key in Settings.")
            used = e.get("usageMetadata") or used
            for p in ((e.get("candidates") or [{}])[0].get("content") or {}).get("parts") or []:
                parts.append(p)                                                                     # goes back as it came: it can carry a signature
                if "functionCall" in p:
                    c = p["functionCall"]
                    calls.append({"id": c.get("id") or f"call{len(messages)}.{len(calls)}", "name": c["name"], "args": c.get("args") or {}, "own": c.get("id")})
                    turn.tool_start(calls[-1]["id"], c["name"], calls[-1]["args"])
                elif p.get("thought"):
                    turn.think(p.get("text") or "")
                elif p.get("text"):
                    turn.text(p["text"])
        total["prompt"] += used.get("promptTokenCount") or 0
        total["cached"] += used.get("cachedContentTokenCount") or 0
        total["output"] += (used.get("candidatesTokenCount") or 0) + (used.get("thoughtsTokenCount") or 0)
        messages.append({"role": "model", "parts": parts})
        return calls

    def results(self, messages: list[dict[str, Any]], done: list[tuple[dict[str, Any], str, bool]]) -> None:
        messages.append({"role": "user", "parts": [{"functionResponse": {"name": c["name"], **({"id": c["own"]} if c["own"] else {}), "response": {"error" if failed else "result": text}}}
                                                   for c, text, failed in done]})


def direct(keys: Path) -> list[Provider]:
    return [Anthropic(keys), OpenAI(keys), Gemini(keys)]
