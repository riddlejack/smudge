"""Files the person attaches. Images, PDF, text and Word. Photo metadata is taken out. Nothing is run."""
from __future__ import annotations

import html
import io
import re
import shutil
import struct
import subprocess
import tempfile
import zipfile
from pathlib import Path

MAX_FILE = 30_000_000
MAX_IMAGE = 5_000_000           # what the providers take
MAX_TEXT = 200_000              # characters in one message
IMAGES = {"image/png", "image/jpeg", "image/gif", "image/webp"}


class IntakeError(Exception):
    def __init__(self, message: str, fix: str | None = None):
        super().__init__(message)
        self.message, self.fix = message, fix


def sniff(data: bytes) -> str | None:
    """The type from the bytes. The name and the browser's claim are not trusted."""
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data[:6] in (b"GIF87a", b"GIF89a"):
        return "image/gif"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    if data[4:8] == b"ftyp" and data[8:12] in (b"heic", b"heix", b"mif1", b"msf1", b"hevc", b"heim"):
        return "image/heic"
    if data[:1024].lstrip().startswith(b"%PDF-"):
        return "application/pdf"
    if data.startswith(b"PK\x03\x04"):
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                return "application/vnd.openxmlformats-officedocument.wordprocessingml.document" if "word/document.xml" in z.namelist() else None
        except zipfile.BadZipFile:
            return None
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return None
    return None if re.search(r"[\x00-\x08\x0e-\x1a]", text[:4000]) else "text/plain"


def accept(data: bytes, name: str) -> tuple[bytes, str]:
    """(bytes to keep, type). Raises IntakeError in words the person can act on."""
    if not data:
        raise IntakeError(f"{name} is empty.")
    if len(data) > MAX_FILE:
        raise IntakeError(f"{name} is over 30 MB.", "Attach a smaller file, or only the pages you need.")
    kind = sniff(data)
    if kind == "image/heic" or (kind in IMAGES and len(data) > MAX_IMAGE):
        data, kind = _shrink(data, name)
    if kind is None:
        raise IntakeError(f"{name} is not a kind of file the tutor can read.", "Attach an image, a PDF, a Word file or plain text.")
    if kind == "image/jpeg":
        data = strip_jpeg(data)
    elif kind == "image/png":
        data = strip_png(data)
    return data, kind


def _shrink(data: bytes, name: str) -> tuple[bytes, str]:
    if not shutil.which("sips"):                        # macOS only
        raise IntakeError(f"{name} is too large or in a format the tutor cannot read.", "Save it as a JPEG or PNG under 5 MB and attach that.")
    with tempfile.TemporaryDirectory() as d:
        src, out = Path(d, "in"), Path(d, "out.jpg")
        src.write_bytes(data)
        done = subprocess.run(["sips", "-s", "format", "jpeg", "-s", "formatOptions", "85", "-Z", "2400", str(src), "--out", str(out)], capture_output=True, timeout=60)
        if done.returncode or not out.exists():
            raise IntakeError(f"{name} could not be opened.", "Save it as a JPEG or PNG and attach that.")
        return out.read_bytes(), "image/jpeg"


def strip_jpeg(data: bytes) -> bytes:
    """Without the EXIF, XMP and comment blocks, which can say where a photo was taken. Orientation is kept."""
    out, i, turn = [b"\xff\xd8"], 2, 1
    while i + 4 <= len(data) and data[i] == 0xFF:
        mark, size = data[i + 1], struct.unpack(">H", data[i + 2:i + 4])[0]
        if mark == 0xDA:
            break
        block = data[i:i + 2 + size]
        if mark == 0xE1 and block[4:10] == b"Exif\0\0":
            turn = _orientation(block[10:]) or turn
        if mark not in (0xE1, 0xED, 0xFE):
            out.append(block)
        i += 2 + size
    else:
        return data                                     # not the shape we know: leave it alone
    if turn != 1:
        tiff = b"MM\0*\0\0\0\x08\0\x01\x01\x12\0\x03\0\0\0\x01" + struct.pack(">H", turn) + b"\0\0\0\0\0\0"
        out.insert(1, b"\xff\xe1" + struct.pack(">H", len(tiff) + 8) + b"Exif\0\0" + tiff)
    return b"".join(out) + data[i:]


def _orientation(tiff: bytes) -> int | None:
    try:
        e = {b"II": "<", b"MM": ">"}[tiff[:2]]
        at = struct.unpack(e + "I", tiff[4:8])[0]
        for k in range(struct.unpack(e + "H", tiff[at:at + 2])[0]):
            row = tiff[at + 2 + 12 * k:at + 14 + 12 * k]
            if struct.unpack(e + "H", row[:2])[0] == 0x0112:
                v = struct.unpack(e + "H", row[8:10])[0]
                return v if 1 <= v <= 8 else None
    except (KeyError, struct.error):
        pass
    return None


def strip_png(data: bytes) -> bytes:
    out, i = [data[:8]], 8
    while i + 12 <= len(data):
        size, kind = struct.unpack(">I", data[i:i + 4])[0], data[i + 4:i + 8]
        if kind not in (b"eXIf", b"tEXt", b"iTXt", b"zTXt", b"tIME"):
            out.append(data[i:i + 12 + size])
        i += 12 + size
        if kind == b"IEND":
            return b"".join(out)
    return data


def text_of(path: Path, kind: str) -> str | None:
    """The words in a text or Word file, or in a PDF when this computer can read one. None when it cannot be done here."""
    if kind == "text/plain":
        return path.read_text(encoding="utf-8-sig")
    if kind.endswith("wordprocessingml.document"):
        with zipfile.ZipFile(path) as z:
            if z.getinfo("word/document.xml").file_size > 50_000_000:
                return None
            xml = z.read("word/document.xml").decode("utf-8", "replace")
        xml = re.sub(r"<w:tab/>", "\t", re.sub(r"</w:p>|<w:br[^>]*/>", "\n", xml))
        return html.unescape(re.sub(r"<[^>]+>", "", xml)).strip()
    if kind == "application/pdf" and shutil.which("pdftotext"):
        done = subprocess.run(["pdftotext", "-layout", str(path), "-"], capture_output=True, timeout=60)
        return done.stdout.decode("utf-8", "replace").strip() or None
    return None
