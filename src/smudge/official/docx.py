"""Reads a Word file with the standard library: paragraphs, list items, run formatting, pictures and equations.

A Word file is a zip of XML. Only what the parsers need is kept; everything else is dropped.
"""
from __future__ import annotations

import io
import posixpath
import re
import zipfile
from dataclasses import dataclass, field
from xml.etree import ElementTree

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
MAX_XML = 40_000_000            # a zip can claim to be small and unpack to gigabytes


class NotWord(ValueError):
    pass


@dataclass
class Run:
    text: str = ""
    look: frozenset[str] = frozenset()      # u, i, b, sup, sub, hidden, or a colour such as #538135
    image: str | None = None                # path inside the zip
    alt: str = ""
    size: tuple[int, int] = (0, 0)          # on the page, in CSS pixels


@dataclass
class Para:
    style: str = ""
    item: bool = False                      # a list item: a bullet, or a lettered choice
    runs: list[Run] = field(default_factory=list)

    @property
    def text(self) -> str:
        return re.sub(r"[ \t\u00a0]+", " ", "".join(r.text for r in self.runs)).strip()


def _local(tag: str) -> str:
    return tag.rpartition("}")[2]


def _look(pr: ElementTree.Element | None) -> frozenset[str]:
    if pr is None:
        return frozenset()
    out = set()
    for tag, name in (("u", "u"), ("i", "i"), ("b", "b"), ("vanish", "hidden")):
        e = pr.find(W + tag)
        if e is not None and e.get(W + "val") not in ("none", "0", "false"):
            out.add(name)
    c = pr.find(W + "color")
    if c is not None and re.fullmatch(r"[0-9A-Fa-f]{6}", c.get(W + "val") or "") and c.get(W + "val") != "000000":
        out.add("#" + (c.get(W + "val") or "").lower())
    v = pr.find(W + "vertAlign")
    if v is not None:
        out.add({"superscript": "sup", "subscript": "sub"}.get(v.get(W + "val") or "", ""))
    return frozenset(out - {""})


class Docx:
    def __init__(self, raw: bytes):
        try:
            self.zip = zipfile.ZipFile(io.BytesIO(raw))
            root = ElementTree.fromstring(self._part("word/document.xml"))
        except (zipfile.BadZipFile, KeyError, ElementTree.ParseError) as e:
            raise NotWord("not a Word file") from e
        self.links: dict[str, str] = {}
        try:
            for r in ElementTree.fromstring(self._part("word/_rels/document.xml.rels")):
                if r.get("TargetMode") != "External":
                    self.links[r.get("Id") or ""] = posixpath.normpath(posixpath.join("word", r.get("Target") or ""))
        except KeyError:
            pass
        self.paras = [self._para(p) for p in root.iter(W + "p")]

    def _part(self, name: str) -> bytes:
        info = self.zip.getinfo(name)
        if info.file_size > MAX_XML:
            raise NotWord("too large to be a practice test")
        return self.zip.read(info)

    def image(self, name: str) -> bytes:
        return self._part(name)

    def _para(self, p: ElementTree.Element) -> Para:
        style = p.find(f"{W}pPr/{W}pStyle")
        out = Para(style.get(W + "val") or "" if style is not None else "", p.find(f"{W}pPr/{W}numPr") is not None)
        for r in p.iter(W + "r"):
            look = _look(r.find(W + "rPr"))
            for e in r:
                tag = _local(e.tag)
                if tag == "t":
                    out.runs.append(Run(e.text or "", look))
                elif tag in ("tab", "br", "cr"):
                    out.runs.append(Run("\t" if tag == "tab" else "\n", look))
                elif tag == "noBreakHyphen":
                    out.runs.append(Run("-", look))
                elif tag == "sym":
                    out.runs.append(Run(chr(int(e.get(W + "char") or "20", 16) & 0xFF), look))
                elif tag in ("drawing", "object", "pict"):
                    pic = self._picture(e)
                    if pic:
                        out.runs.append(pic)
        return out

    def _picture(self, e: ElementTree.Element) -> Run | None:
        name, alt, size = None, "", (0, 0)
        for x in e.iter():
            tag = _local(x.tag)
            if tag == "docPr":
                alt = alt or x.get("descr") or ""
            elif tag == "extent":
                size = (int(x.get("cx") or 0) // 9525, int(x.get("cy") or 0) // 9525)
            elif tag == "shape":
                alt = alt or x.get("alt") or ""
            for k, v in x.attrib.items():
                if (tag, _local(k)) in (("blip", "embed"), ("imagedata", "id")) and v in self.links:
                    name = name or self.links[v]
        return Run(image=name, alt=alt.strip(), size=size) if name else None
