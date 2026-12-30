"""Is a question too close to a real one? Compares it with official tests kept on this computer, never in the repo.

Two checks: a run of 8 words found in an official test (copied), and the closest passage by weighted words in common (reworded).
Neither sees a real question retold with a new topic. The writer must work without real questions in view.
"""
from __future__ import annotations

import json
import math
import re
import shutil
import subprocess
import zipfile
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

RUN = 8
CLOSE = 0.40
WINDOW, STEP = 120, 60
# Lines a test maker prints on question after question. Ours must use them too, so they are taken out before a question is compared: what is left is what somebody wrote.
FIXED = re.compile(r"quantity a is greater|quantity b is greater|the two quantities are equal|the relationship cannot be determined from the information given|quantity a quantity b"
                   r"|which of the following could be the value of|indicate all such values")


def words(text: str) -> list[str]:
    text = re.sub(r"-\s*\n\s*(?=[a-z])", "", str(text).lower())
    return re.findall(r"[a-z0-9]+", re.sub(r"[\u2019']", "", text))


def _stem(w: str) -> str:
    return re.sub(r"(ings?|edly|ed|es|s|ly)$", "", w) if len(w) > 4 else w


def texts_in(path: Path) -> list[str]:
    """The separate texts in one official file. A PDF or Word file is one long text; a .json or .jsonl file is one per question."""
    kind = path.suffix.lower()
    if kind == ".pdf":
        if not shutil.which("pdftotext"):
            raise SystemExit("Reading PDFs needs pdftotext. Install poppler, then run this again.")
        return [subprocess.run(["pdftotext", "-q", str(path), "-"], capture_output=True, text=True).stdout]
    if kind == ".docx":
        with zipfile.ZipFile(path) as z:
            xml = z.read("word/document.xml").decode("utf-8", "replace")
        return [re.sub(r"<[^>]+>", "", re.sub(r"</w:p>", "\n", xml))]
    if kind in (".json", ".jsonl"):
        raw = path.read_text(encoding="utf-8")
        rows = json.loads(raw) if kind == ".json" else [json.loads(x) for x in raw.splitlines() if x.strip()]

        def strings(v: Any) -> list[str]:
            return [v] if isinstance(v, str) else [s for x in (v.values() if isinstance(v, dict) else v if isinstance(v, list) else []) for s in strings(x)]
        return [" ".join(strings(r)) for r in rows]
    return []


class Official:
    def __init__(self, folders: list[Path]):
        self.files: list[str] = []
        self.windows: list[tuple[str, list[str]]] = []
        self.runs: dict[tuple[str, ...], str] = {}
        seen: Counter[tuple[str, ...]] = Counter()
        for path in sorted({f for d in folders for f in ([d] if d.is_file() else d.rglob("*")) if f.suffix.lower() in (".pdf", ".docx", ".json", ".jsonl")}):
            texts = [w for t in texts_in(path) if len(w := words(t)) >= RUN]
            if not texts:
                continue
            self.files.append(path.name)
            for w in texts:
                self.windows += [(path.name, w[i:i + WINDOW]) for i in range(0, max(1, len(w) - STEP), STEP)]
                for g in (tuple(w[i:i + RUN]) for i in range(len(w) - RUN + 1)):
                    seen[g] += 1
                    self.runs[g] = path.name
        self.stock = {g for g, n in seen.items() if n > 5}  # wording every test shares, such as question lines
        df = Counter(t for _, w in self.windows for t in {_stem(x) for x in w})
        n = len(self.windows)
        self.idf = {t: math.log(n / k) for t, k in df.items()}
        self.top = math.log(n) if n else 0
        self.index: dict[str, list[tuple[int, float]]] = defaultdict(list)
        for i, (_, w) in enumerate(self.windows):
            for t, v in self._vector(w).items():
                if self.idf.get(t, 0) > 1.5:  # common words cost time and say nothing
                    self.index[t].append((i, v))

    def _vector(self, w: list[str]) -> dict[str, float]:
        v = {t: (1 + math.log(k)) * self.idf.get(t, self.top) for t, k in Counter(map(_stem, w)).items()}
        size = math.sqrt(sum(x * x for x in v.values())) or 1
        return {t: x / size for t, x in v.items()}

    def copied(self, text: str) -> tuple[str, str] | None:
        """(the longest shared run of words, file), when it is 8 words or more."""
        w, best, i = words(text), (0, 0, ""), 0
        while i <= len(w) - RUN:
            g = tuple(w[i:i + RUN])
            if g in self.runs and g not in self.stock:
                j = i + 1
                while tuple(w[j:j + RUN]) in self.runs and j <= len(w) - RUN:
                    j += 1
                if j - i + RUN - 1 > best[1] - best[0]:
                    best = (i, j + RUN - 1, self.runs[g])
                i = j
            i += 1
        return (" ".join(w[best[0]:best[1]]), best[2]) if best[1] else None

    def nearest(self, text: str) -> tuple[float, str, str]:
        """(0 to 1, file, the official words) for the closest window."""
        w, best = words(text), (0.0, -1)
        for part in [w[i:i + WINDOW] for i in range(0, max(1, len(w) - STEP), STEP)]:
            score: dict[int, float] = defaultdict(float)
            for t, x in self._vector(part).items():
                for i, y in self.index.get(t, ()):
                    score[i] += x * y
            best = max(best, max(((s, i) for i, s in score.items()), default=best))
        return (best[0], self.windows[best[1]][0], " ".join(self.windows[best[1]][1])) if best[1] >= 0 else (0.0, "", "")

    def problems(self, text: str) -> list[str]:
        text, out = FIXED.sub(" ", " ".join(words(text))), []
        if hit := self.copied(text):
            out.append(f"Shares {len(hit[0].split())} words in a row with {hit[1]}: \"{hit[0][:160]}\"")
        score, name, near = self.nearest(text)
        if score >= CLOSE and len(words(text)) >= 25:  # a handful of choices is too little to judge
            out.append(f"Reads like a passage in {name} ({score:.2f}, limit {CLOSE}): \"{near[:200]}\"")
        return out
