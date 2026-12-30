"""What every provider does, and the pipe the command line ones share."""
from __future__ import annotations

import json
import os
import re
import shutil
import signal
import subprocess
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Protocol

KEEP_ENV = ("HOME", "PATH", "USER", "LOGNAME", "TMPDIR", "TEMP", "TMP", "LANG", "LC_ALL", "SHELL", "CLAUDE_CONFIG_DIR", "CODEX_HOME", "XDG_CONFIG_HOME", "XDG_DATA_HOME",
            "HTTPS_PROXY", "HTTP_PROXY", "NO_PROXY", "https_proxy", "http_proxy", "no_proxy", "SSL_CERT_FILE", "NODE_EXTRA_CA_CERTS",
            "XDG_RUNTIME_DIR", "DBUS_SESSION_BUS_ADDRESS",         # where Linux keeps a sign-in
            "SYSTEMROOT", "SystemRoot", "SYSTEMDRIVE", "APPDATA", "LOCALAPPDATA", "PROGRAMDATA", "USERPROFILE", "USERNAME", "PATHEXT", "COMSPEC", "ProgramFiles", "ProgramFiles(x86)",
            "HOMEDRIVE", "HOMEPATH", "CLAUDE_CODE_GIT_BASH_PATH")
MORE_PATHS = ("~/.local/bin", "~/.claude/local", "/opt/homebrew/bin", "/usr/local/bin", "~/.npm-global/bin", "~/.bun/bin", "~/bin", "~/AppData/Roaming/npm")


class ProviderError(Exception):
    """kind: limit (out of usage), signin, lost (the saved session is gone), size (too long), other."""

    def __init__(self, message: str, fix: str | None = None, kind: str = "other"):
        super().__init__(message)
        self.message, self.fix, self.kind = message, fix, kind


@dataclass
class File:
    name: str
    type: str
    path: Path
    text: str | None = None         # the words, for a type the model cannot open itself


@dataclass
class Ask:
    """One message to a model."""
    thread: str
    model: str
    effort: str | None
    system: str
    tools: list[dict[str, Any]]     # {name, description, schema}
    ref: str | None                 # the provider's own id for this conversation, if it has one
    history: str                    # the chat so far, only when there is no ref
    text: str
    files: list[File] = field(default_factory=list)
    title: str = ""
    past: list[dict[str, Any]] = field(default_factory=list)     # {role, text, files}: for a provider that keeps nothing itself


@dataclass
class Done:
    why: str = "done"               # done | stopped
    ref: str | None = None
    usage: dict[str, int] | None = None     # prompt, cached, output, window
    command: str = ""


class Turn(Protocol):
    """What a provider reports to while it runs. The engine gives the events ids, times and storage."""
    stopping: threading.Event

    def think(self, delta: str = "") -> None: ...
    def text(self, delta: str) -> None: ...
    def tool_start(self, call_id: str, name: str, args: Any = None) -> None: ...
    def tool_end(self, call_id: str, failed: bool, output: str = "") -> None: ...
    def call(self, name: str, args: dict[str, Any], call_id: str | None = None) -> tuple[str, bool]: ...
    def title(self, text: str) -> None: ...


class Provider:
    id = ""
    name = ""

    def status(self) -> dict[str, Any]:
        """The chatkit Provider shape. May take a second or two: the engine keeps the answer."""
        raise NotImplementedError

    def run(self, ask: Ask, turn: Turn) -> Done:
        """Send one message and report until the reply is over. Raises ProviderError."""
        raise NotImplementedError

    def stop(self, thread: str) -> None:
        """Interrupt the running reply. run() then returns why='stopped'."""

    def forget(self, thread: str) -> None:
        """Close what is held open for a thread. The saved session stays."""

    def rest(self, seconds: float) -> None:
        """Close processes not used for this long."""

    def close(self) -> None:
        self.rest(0)


# ---- command line tools ----
def find(binary: str) -> str | None:
    """Also where installers put it, for an app that was not started from a terminal."""
    return shutil.which(binary) or shutil.which(binary, path=os.pathsep.join(os.path.expanduser(p) for p in MORE_PATHS))


def clean_env(binary: str) -> dict[str, str]:
    """No API keys and nothing from the program that started us, so the tool runs on the person's own plan with its own defaults."""
    env = {k: os.environ[k] for k in KEEP_ENV if k in os.environ}
    env["PATH"] = os.pathsep.join([str(Path(binary).parent), env.get("PATH", ""), *(os.path.expanduser(p) for p in MORE_PATHS)])
    return env


def real(cmd: list[str]) -> list[str]:
    """On Windows npm installs a .cmd file, and cmd.exe would cut our long arguments at the first new line. This starts the program it points to."""
    if not cmd[0].lower().endswith(".cmd"):
        return cmd
    try:
        text = Path(cmd[0]).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return cmd
    m = next((x for x in re.findall(r'"%(?:~dp0|dp0%)[\\/]?([^"]+\.(?:exe|[cm]?js))"', text, re.I) if x.lower() != "node.exe"), None)
    if not m:
        return cmd
    folder = Path(cmd[0]).parent
    target = str(folder.joinpath(*re.split(r"[\\/]", m)))
    if target.lower().endswith(".exe"):
        return [target, *cmd[1:]]
    node = next((str(p) for p in (folder / "node.exe",) if p.is_file()), None) or find("node")
    return [node, target, *cmd[1:]] if node else cmd


def quick(cmd: list[str], cwd: Path, timeout: float = 20) -> tuple[int, str]:
    try:
        r = subprocess.run(real(cmd), cwd=cwd, env=clean_env(cmd[0]), capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout, stdin=subprocess.DEVNULL)
        return r.returncode, r.stdout + r.stderr
    except (OSError, subprocess.TimeoutExpired) as e:
        return 1, str(e)


class Pipe:
    """One long-lived process that speaks JSON lines. `on` gets every message, then None when the process is gone."""

    def __init__(self, cmd: list[str], cwd: Path, on: Callable[[dict[str, Any] | None], None]):
        self.cmd, self.on, self.used, self.errors = cmd, on, time.monotonic(), ""
        self._write = threading.Lock()
        self.p = subprocess.Popen(real(cmd), cwd=cwd, env=clean_env(cmd[0]), stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                  text=True, encoding="utf-8", errors="replace", bufsize=1, start_new_session=os.name != "nt")
        threading.Thread(target=self._read, daemon=True, name=f"{Path(cmd[0]).name}-out").start()
        threading.Thread(target=self._read_errors, daemon=True, name=f"{Path(cmd[0]).name}-err").start()

    def _read(self) -> None:
        for line in self.p.stdout:                  # type: ignore[union-attr]
            try:
                m = json.loads(line)
            except ValueError:
                continue
            if isinstance(m, dict):
                self.on(m)
        self.p.wait()
        self.on(None)

    def _read_errors(self) -> None:
        for line in self.p.stderr:                  # type: ignore[union-attr]
            self.errors = (self.errors + line)[-4000:]

    @property
    def alive(self) -> bool:
        return self.p.poll() is None

    def send(self, m: dict[str, Any]) -> None:
        self.used = time.monotonic()
        try:
            with self._write:
                self.p.stdin.write(json.dumps(m, ensure_ascii=False) + "\n")        # type: ignore[union-attr]
                self.p.stdin.flush()                                                # type: ignore[union-attr]
        except (OSError, ValueError):
            pass                                    # the reader reports that it is gone

    def close(self) -> None:
        try:
            self.p.stdin.close()                    # type: ignore[union-attr]
        except OSError:
            pass
        try:
            self.p.wait(2)
        except subprocess.TimeoutExpired:
            for sig in (signal.SIGTERM, getattr(signal, "SIGKILL", signal.SIGTERM)):
                try:
                    if os.name == "nt":                     # an AI's command there is a small starter: stopping only that leaves the real program running, with our pipe open
                        subprocess.run(["taskkill", "/T", "/F", "/PID", str(self.p.pid)], capture_output=True, timeout=10)
                    else:
                        os.killpg(self.p.pid, sig)
                    self.p.wait(2)
                    break
                except subprocess.TimeoutExpired:
                    continue
                except (ProcessLookupError, PermissionError):
                    break


# ---- errors in plain words ----
LIMIT = re.compile(r"hit your .{0,30}limit|usage limit|limit reached|out of (extra )?usage|quota|resource.?exhausted|credit balance|insufficient_quota|spend limit|too many requests|\b429\b", re.I)
SIGNIN = re.compile(r"not logged in|please run /login|log ?in again|sign ?in|unauthori[sz]ed|authenticat|(invalid|incorrect) (x-)?api.?key|api key not valid|\b401\b", re.I)
LOST = re.compile(r"no conversation found|session not found|resource not found|thread not found|no rollout found|trajectory not found|unknown session", re.I)
SIZE = re.compile(r"prompt is too long|context.{0,20}(exceed|too long|length)|too many tokens", re.I)
RESET = re.compile(r"(?:resets?|try again|available again)\s+(?:at |in |on )?([^.\n|]{2,40})", re.I)


def explain(name: str, raw: str, signin: str, resets: float | None = None) -> ProviderError:
    """The provider's own error as one line that says what happened and what to do."""
    raw = re.sub(r"\s+", " ", raw or "").strip()
    if LOST.search(raw):
        return ProviderError(f"{name} no longer has this chat.", kind="lost")
    if LIMIT.search(raw):
        stamp = re.search(r"\|(\d{10})\b", raw)
        resets = resets or (float(stamp[1]) if stamp else None)
        said = RESET.search(raw)
        when = re.sub(r" 0(?=\d)", " ", time.strftime(" until %I:%M %p" if resets - time.time() < 86400 else " until %b %d", time.localtime(resets))) if resets else ""
        note = f" It resets {said[1].strip()}." if said and not when else ""
        return ProviderError(f"{name} is out of usage{when}.{note}", "Carry on with another provider, or wait.", "limit")
    if SIGNIN.search(raw):
        return ProviderError(f"{name} is not signed in.", signin, "signin")
    if SIZE.search(raw):
        return ProviderError("This chat is too long for the model.", "Start a new chat, or pick a model with more room.", "size")
    return ProviderError(f"{name} stopped with an error.", raw[:300] or "Try again.")
