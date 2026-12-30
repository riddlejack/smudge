"""Reads a PDF by position: every character with its place, size and font, the thin rules drawn on the page, and crops of the page as pictures.

Uses pypdfium2, the engine Chrome reads PDFs with. It ships ready-built for Mac, Windows and Linux and needs nothing else.
The engine is not safe to use from two threads at once, so all use goes through `opened()`, which holds a lock.
"""
from __future__ import annotations

import ctypes
import re
import struct
import threading
import zlib
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Iterator

LOCK = threading.Lock()
Box = tuple[float, float, float, float]         # left, top, right, bottom, in points from the top left


class NoReader(RuntimeError):
    pass


class NotPdf(ValueError):
    pass


@dataclass
class Glyph:
    c: str
    x0: float
    y0: float
    x1: float
    y1: float
    base: float                                 # the baseline
    size: float
    font: str
    gap: bool = False                           # the file has a space before it

    @property
    def bold(self) -> bool:
        return bool(re.search(r"bold|black|heavy|semi|-bd|-md|demi", self.font, re.I))

    @property
    def italic(self) -> bool:
        return bool(re.search(r"ital|obliq|-it\b", self.font, re.I))


@dataclass
class Line:
    glyphs: list[Glyph]
    page: int = 0
    column: int = 0

    @property
    def text(self) -> str:
        return join(self.glyphs)

    @property
    def base(self) -> float:
        big = max(self.glyphs, key=lambda g: g.size)
        return big.base

    @property
    def x0(self) -> float:
        return min(g.x0 for g in self.glyphs)

    @property
    def x1(self) -> float:
        return max(g.x1 for g in self.glyphs)

    @property
    def top(self) -> float:
        return min(g.y0 for g in self.glyphs)

    @property
    def bottom(self) -> float:
        return max(g.y1 for g in self.glyphs)

    @property
    def size(self) -> float:
        return max(g.size for g in self.glyphs)


@dataclass
class Page:
    number: int
    width: float
    height: float
    glyphs: list[Glyph]
    rules: list[Box] = field(default_factory=list)          # thin horizontal lines: underlines, fraction bars
    marks: list[Box] = field(default_factory=list)          # every other drawing or picture

    def lines(self, box: Box | None = None, column: int = 0, slack: float = 2.0) -> list[Line]:
        """Text lines inside box, top to bottom. Characters whose baselines are within `slack` points share a line."""
        x0, y0, x1, y1 = box or (0, 0, self.width, self.height)
        inside = [g for g in self.glyphs if x0 <= (g.x0 + g.x1) / 2 <= x1 and y0 <= g.base <= y1]
        rows: list[list[Glyph]] = []
        for g in sorted(inside, key=lambda g: g.base):
            if rows and abs(rows[-1][-1].base - g.base) <= slack:
                rows[-1].append(g)
            else:
                rows.append([g])
        return [Line(sorted(r, key=lambda g: g.x0), self.number, column) for r in rows]


def join(glyphs: list[Glyph]) -> str:
    """Characters to words. A space is where the file has one, or where the gap is wider than half the type size."""
    out, last = "", None
    for g in glyphs:
        if last and (g.gap and g.x0 > last.x1 - 1 or g.x0 - last.x1 > 0.5 * max(g.size, last.size)):
            out += " "
        out += g.c
        last = g
    return out.strip()


def png(raw: bytes, width: int, height: int, stride: int, channels: int) -> bytes:
    """Bitmap rows to a PNG, without an imaging library. Grey when the picture has no colour."""
    rows = [raw[y * stride:y * stride + width * channels] for y in range(height)]
    if channels == 1:
        kind, data = 0, b"".join(b"\0" + r for r in rows)
    else:
        planes = [(r[2::channels], r[1::channels], r[0::channels]) for r in rows]           # stored as BGR
        if all(a == b == c for a, b, c in planes):
            kind, data = 0, b"".join(b"\0" + p[0] for p in planes)
        else:
            out = bytearray()
            for r, g, b in planes:
                line = bytearray(width * 3)
                line[0::3], line[1::3], line[2::3] = r, g, b
                out += b"\0" + line
            kind, data = 2, bytes(out)

    def chunk(tag: bytes, body: bytes) -> bytes:
        return struct.pack(">I", len(body)) + tag + body + struct.pack(">I", zlib.crc32(tag + body))
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, kind, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(data, 9)) + chunk(b"IEND", b"")


class Pdf:
    def __init__(self, raw: bytes, engine: object):
        self.k = engine
        try:
            self.doc = engine.PdfDocument(raw)                                               # type: ignore[attr-defined]
        except Exception as e:
            raise NotPdf("not a PDF") from e
        self.cache: dict[int, Page] = {}

    def __len__(self) -> int:
        return len(self.doc)

    def page(self, n: int) -> Page:
        """Page n, counted from 0."""
        if n not in self.cache:
            self.cache[n] = self._read(n)
        return self.cache[n]

    def _read(self, n: int) -> Page:
        r = self.k.raw                                                                       # type: ignore[attr-defined]
        page = self.doc[n]
        w, h = page.get_size()
        tp = page.get_textpage()
        glyphs: list[Glyph] = []
        box, x, y, flags, name = [ctypes.c_double() for _ in range(4)], ctypes.c_double(), ctypes.c_double(), ctypes.c_int(), ctypes.create_string_buffer(128)
        m, gap = r.FS_MATRIX(), False
        for i in range(tp.count_chars()):
            c = r.FPDFText_GetUnicode(tp, i)
            if c == 2 or c in (0xAD, 0xFFFE, 0xFFFF):
                c = 0xAD                                                                     # a hyphen that only breaks a word at the end of a line
            elif c <= 32 or c in (0xA0, 0x2002, 0x2003, 0x2009):
                gap = True
                continue
            r.FPDFText_GetCharBox(tp, i, box[0], box[1], box[2], box[3])
            r.FPDFText_GetCharOrigin(tp, i, x, y)
            r.FPDFText_GetMatrix(tp, i, m)
            size = r.FPDFText_GetFontInfo(tp, i, name, 128, flags)
            left, right, low, high = (b.value for b in box)
            glyphs.append(Glyph(chr(c), left, h - high, right, h - low, h - y.value, r.FPDFText_GetFontSize(tp, i) * (abs(m.d) or abs(m.b) or 1), name.raw[:max(0, size - 1)].decode("utf-8", "replace") if 0 < size <= 128 else "", gap))
            gap = False
        rules, marks = [], []
        for o in page.get_objects(max_depth=4):
            if o.type not in (r.FPDF_PAGEOBJ_PATH, r.FPDF_PAGEOBJ_IMAGE, r.FPDF_PAGEOBJ_SHADING):
                continue
            left, low, right, high = o.get_bounds()
            b = (left, h - high, right, h - low)
            (rules if b[3] - b[1] < 1.6 and b[2] - b[0] > 2 else marks).append(b)
        tp.close()
        page.close()
        return Page(n, w, h, glyphs, rules, marks)

    def crop(self, n: int, box: Box, scale: float = 2.0) -> bytes:
        """That part of the page as a PNG, at twice the printed size so it is sharp."""
        page = self.doc[n]
        w, h = page.get_size()
        x0, y0, x1, y1 = max(0, box[0]), max(0, box[1]), min(w, box[2]), min(h, box[3])
        bmp = page.render(scale=scale, crop=(x0, h - y1, w - x1, y0))
        out = png(bytes(bmp.buffer), bmp.width, bmp.height, bmp.stride, bmp.n_channels)
        bmp.close()
        page.close()
        return out

    def close(self) -> None:
        self.doc.close()


@contextmanager
def opened(raw: bytes) -> Iterator[Pdf]:
    try:
        import pypdfium2
    except ImportError as e:
        raise NoReader("The PDF reader is not installed.") from e
    with LOCK:
        pdf = Pdf(raw, pypdfium2)
        try:
            yield pdf
        finally:
            pdf.close()
