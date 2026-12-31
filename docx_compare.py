"""The comparison copy: what changed between two versions of a deliverable, as Word tracked changes.

``compare(old, new, out)`` writes a copy of the *new* document in which what was added since *old* is a tracked
insertion and what was removed a tracked deletion: accepting them all gives the new version, refusing them all the old
one. The versions themselves are only read. The copy is for reading: a header on each page says so, and names the
official document. ``read(copy, new)`` tells what the user wrote in the copy: comments, their own edits.

Only the text is compared, not its formatting. Tracked changes already in a version count as accepted, and its comments
are left out of the copy. Standard library only: a Word library in the Python of Hermes can conflict with another plugin's.
"""

from __future__ import annotations

import io
import re
import zipfile
from collections import Counter
from copy import deepcopy
from datetime import datetime, timezone
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any, Callable
from xml.etree import ElementTree as ET

from . import fiche_docx as fd

FOLDER = "comparaisons"
AUTHOR = "Comparaison"  # then « V1 → V2 »: the author of the copy's own changes
_W = f"{{{fd.W_NS}}}"
_R = f"{{{fd.R_NS}}}"
_MC = "{http://schemas.openxmlformats.org/markup-compatibility/2006}"
_XML_SPACE = "{http://www.w3.org/XML/1998/namespace}space"
_WORD_EXTRA = re.compile(r"^\{http://schemas\.microsoft\.com/office/word/20")  # w14:paraId…: ids of the original
_VERSION = re.compile(r"_V(\d+)\.docx$", re.I)
_COPY = re.compile(r"_Comparaison-V(\d+)-V(\d+)\.docx$", re.I)
_WORDS = re.compile(r"\w+|\s+|[^\w\s]")
# around a run: read through it; or leave it out
_THROUGH = {"ins", "moveTo", "hyperlink", "smartTag", "sdt", "sdtContent", "customXml", "fldSimple", "dir", "bdo"}
_MARKS = {"commentReference", "annotationRef", "lastRenderedPageBreak"}
SAME_PARAGRAPH = 0.35  # under this likeness (0 to 1), one paragraph is removed and another added
SAME_ROW = 0.4
KEEP_WORDS = 0.3  # under this one, a paragraph's text is replaced whole rather than word by word


# --- Names ------------------------------------------------------------------------------------------------------

def versions(folder: Path, code: str) -> dict[int, Path]:
    """The deliverable's versions in the phase folder: number → file (Word's lock files left out)."""
    found: dict[int, Path] = {}
    for f in sorted(folder.glob(f"{code}_*_V*.docx")) if folder.is_dir() else []:
        m = _VERSION.search(f.name)
        if m and not f.name.startswith("~$"):
            found[int(m.group(1))] = f
    return found


def copy_path(old: Path, new: Path) -> Path:
    """<phase>/comparaisons/<code>_<date>_<titre>_Comparaison-V1-V2.docx (never taken for a version)."""
    a, b = (_VERSION.search(p.name) for p in (old, new))
    if not a or not b:
        raise ValueError(f"{old.name}, {new.name}: not versions of a deliverable")
    return new.parent / FOLDER / f"{new.name[:b.start()]}_Comparaison-V{a.group(1)}-V{b.group(1)}.docx"


def copies(new: Path) -> list[Path]:
    """The comparison copies made for this version."""
    m = _VERSION.search(new.name)
    folder = new.parent / FOLDER
    return [f for f in sorted(folder.glob(f"{new.name.split('_')[0]}_*_Comparaison-V*.docx")) if not f.name.startswith("~$")
            and (c := _COPY.search(f.name)) and c.group(2) == m.group(1)] if m and folder.is_dir() else []


def previous(new: Path) -> Path | None:
    """The version of the deliverable just before *new* in its folder, or None."""
    m = _VERSION.search(new.name)
    older = {n: f for n, f in versions(new.parent, new.name.split("_")[0]).items() if m and n < int(m.group(1))}
    return older[max(older)] if older else None


# --- Reading the two documents ----------------------------------------------------------------------------------

def _name(el: ET.Element) -> str:
    return el.tag[len(_W):] if isinstance(el.tag, str) and el.tag.startswith(_W) else ""


def _load(path: Path) -> tuple[dict[str, bytes], ET.Element]:
    with zipfile.ZipFile(path) as z:
        parts = {i.filename: z.read(i.filename) for i in z.infolist()}
    xml = parts["word/document.xml"]
    for _event, (prefix, uri) in ET.iterparse(io.BytesIO(xml), events=("start-ns",)):
        if prefix and not re.fullmatch(r"ns\d+", prefix):  # keep Word's own prefixes
            ET.register_namespace(prefix, uri)
    root = ET.fromstring(xml)
    root.attrib.pop(f"{_MC}Ignorable", None)  # it names prefixes the copy may no longer declare
    _simplify(root)
    return parts, root


def _simplify(el: ET.Element) -> None:
    """Leave out what the copy cannot keep: Word's extra ids and effects; of two drawings of the same thing, the
    simple one."""
    for name in [n for n in el.attrib if _WORD_EXTRA.match(n)]:
        del el.attrib[name]
    children = []
    for child in list(el):
        if child.tag == f"{_MC}AlternateContent":
            fallback = child.find(f"{_MC}Fallback")
            children += list(fallback) if fallback is not None else []
        elif not (isinstance(child.tag, str) and _WORD_EXTRA.match(child.tag)):
            children.append(child)
    el[:] = children
    for child in children:
        _simplify(child)


def _blocks(parent: ET.Element) -> list[ET.Element]:
    """The paragraphs and tables of the body or of a cell."""
    out: list[ET.Element] = []
    for child in parent:
        if _name(child) in ("p", "tbl"):
            out.append(child)
        elif _name(child) in ("sdt", "sdtContent", "customXml", "ins", "moveTo"):
            out += _blocks(child)
    return out


class _Token:
    """A word, a space, a sign, or something that is not text (a break, a drawing), with its run's formatting."""
    __slots__ = ("key", "text", "rpr", "other")

    def __init__(self, key: str, text: str, rpr: ET.Element | None, other: ET.Element | None = None) -> None:
        self.key, self.text, self.rpr, self.other = key, text, rpr, other


def _tokens(p: ET.Element) -> list[_Token]:
    out: list[_Token] = []

    def walk(el: ET.Element) -> None:
        for child in el:
            name = _name(child)
            if name in _THROUGH:
                walk(child)
            elif name == "r":
                rpr = child.find(f"{_W}rPr")
                for item in child:
                    kind = _name(item)
                    if kind == "t":
                        out.extend(_Token(w.replace("\u00a0", " ").replace("\u202f", " "), w, rpr)
                                   for w in _WORDS.findall(item.text or ""))
                    elif kind == "rPr" or kind in _MARKS or kind in ("delText", "delInstrText"):
                        continue
                    else:
                        out.append(_Token(f"\x00{kind or 'objet'}", "", rpr, item))
    walk(p)
    return out


def _text(el: ET.Element) -> str:
    return "".join(t.key for p in el.iter(f"{_W}p") for t in _tokens(p) if not t.other)


def _rows(tbl: ET.Element) -> list[ET.Element]:
    return [r for r in tbl.iter(f"{_W}tr")]


def _cells(row: ET.Element) -> list[ET.Element]:
    return [c for c in row.iter(f"{_W}tc")]


def _shape(row: ET.Element) -> list[str]:
    """How many columns each cell of the row covers: rows of another shape are not compared cell by cell."""
    return [(s.get(f"{_W}val") or "1") if (s := c.find(f"{_W}tcPr/{_W}gridSpan")) is not None else "1" for c in _cells(row)]


# --- Which paragraph, which row became which --------------------------------------------------------------------

def _bag(text: str) -> Counter:
    return Counter(w.lower() for w in _WORDS.findall(text) if w.strip())


def _alike(a: Counter, b: Counter) -> float:
    total = sum(a.values()) + sum(b.values())
    return 2 * sum((a & b).values()) / total if total else 1.0


def _align(old: list[Any], new: list[Any], score: Callable[[Any, Any], float]) -> list[tuple[Any, Any]]:
    """Pairs in reading order, (old, new), (old, None) or (None, new), of the greatest total likeness.
    *score*: 0 when the two cannot be the same."""
    n, m = len(old), len(new)
    best = [[0.0] * (m + 1) for _ in range(n + 1)]
    got = [[0.0] * m for _ in range(n)]
    for i in range(n - 1, -1, -1):
        for j in range(m - 1, -1, -1):
            s = got[i][j] = score(old[i], new[j])
            best[i][j] = max(best[i + 1][j], best[i][j + 1], best[i + 1][j + 1] + s if s else 0.0)
    out: list[tuple[Any, Any]] = []
    i = j = 0
    while i < n or j < m:
        if i < n and j < m and got[i][j] and best[i][j] == best[i + 1][j + 1] + got[i][j]:
            out.append((old[i], new[j]))
            i, j = i + 1, j + 1
        elif i < n and (j == m or best[i][j] == best[i + 1][j]):
            out.append((old[i], None))
            i += 1
        else:
            out.append((None, new[j]))
            j += 1
    return out


class _Item:
    __slots__ = ("el", "kind", "text", "bag", "shape", "first")

    def __init__(self, el: ET.Element) -> None:
        self.el, self.kind, self.text = el, _name(el), _text(el)
        self.bag = _bag(self.text)
        self.shape = _shape(el) if self.kind == "tr" else []
        # what names it: the first cell of a row, the header row of a table
        head = next(iter(_cells(el) if self.kind == "tr" else _rows(el) if self.kind == "tbl" else []), None)
        self.first = _text(head).strip() if head is not None else ""


def _score(a: _Item, b: _Item) -> float:
    if a.kind != b.kind or a.shape != b.shape:
        return 0.0
    if not a.bag or not b.bag:  # an empty paragraph is a weak landmark, and never became a text
        return 0.05 if not a.bag and not b.bag else 0.0
    like = 1.0 if a.text == b.text else _alike(a.bag, b.bag)
    if a.first and a.first == b.first:  # a line of figures keeps its name, a table its columns
        like = max(like, 0.6)
    if like < (SAME_PARAGRAPH if a.kind == "p" else SAME_ROW if a.kind == "tr" else 0.15):
        return 0.0
    return like * (1 + min(sum(b.bag.values()), 40) / 40)


# --- Writing the copy -------------------------------------------------------------------------------------------

class _Writer:
    def __init__(self, author: str) -> None:
        self.author, self.date = author, datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        self.next_id = 900000
        self.changed = self.added = self.removed = 0

    def mark(self, kind: str) -> ET.Element:
        self.next_id += 1
        return ET.Element(f"{_W}{kind}", {f"{_W}id": str(self.next_id), f"{_W}author": self.author, f"{_W}date": self.date})

    def _run(self, tokens: list[_Token], removed: bool) -> ET.Element | None:
        run = ET.Element(f"{_W}r")
        if tokens[0].rpr is not None:
            run.append(deepcopy(tokens[0].rpr))
        text = ""

        def flush() -> None:
            nonlocal text
            if text:
                t = ET.SubElement(run, f"{_W}{'delText' if removed else 't'}", {_XML_SPACE: "preserve"})
                t.text, text = text, ""
        for token in tokens:
            if token.other is None:
                text += token.text
            elif not removed or _name(token.other) in ("br", "tab", "cr", "noBreakHyphen"):
                flush()  # a removed drawing or note is left out: its file is not in the new document
                run.append(deepcopy(token.other))
        flush()
        return run if any(_name(c) != "rPr" for c in run) else None

    def runs(self, p: ET.Element, tokens: list[_Token], kind: str = "") -> None:
        """Add *tokens* to the paragraph, one run per formatting, as an insertion (« ins ») or a deletion (« del »)."""
        groups: list[list[_Token]] = []
        for token in tokens:
            if groups and groups[-1][0].rpr is token.rpr:
                groups[-1].append(token)
            else:
                groups.append([token])
        made = [r for g in groups if (r := self._run(g, kind == "del")) is not None]
        if made and kind:
            holder = self.mark(kind)
            holder.extend(made)
            made = [holder]
        p.extend(made)

    def paragraph(self, p: ET.Element, kinds: tuple[str, ...] = ()) -> ET.Element:
        """A paragraph with *p*'s settings and no text; with *kinds*, the paragraph itself is added or removed."""
        out = ET.Element(f"{_W}p")
        ppr = p.find(f"{_W}pPr")
        ppr = deepcopy(ppr) if ppr is not None else None
        for old in list(ppr) if ppr is not None else []:
            if _name(old) == "pPrChange" or (_name(old) == "sectPr" and "del" in kinds):
                ppr.remove(old)
        rpr = ppr.find(f"{_W}rPr") if ppr is not None else None
        for old in list(rpr) if rpr is not None else []:
            if _name(old) in ("ins", "del", "moveFrom", "moveTo", "rPrChange"):
                rpr.remove(old)
        if kinds:
            if ppr is None:
                ppr = ET.Element(f"{_W}pPr")
            if rpr is None:
                rpr = ET.Element(f"{_W}rPr")
                last = ppr.find(f"{_W}sectPr")
                ppr.insert(list(ppr).index(last) if last is not None else len(ppr), rpr)
            for i, kind in enumerate(kinds):
                rpr.insert(i, self.mark(kind))
        if ppr is not None:
            out.append(ppr)
        return out

    def whole(self, el: ET.Element, kind: str, count: bool = True) -> ET.Element:
        """A paragraph or a table that was added (« ins ») or removed (« del »)."""
        if _name(el) == "tbl":
            table = self.table_frame(el)
            table.extend(self.row(r, kind) for r in _rows(el))
            return table
        out = self.paragraph(el, (kind,))
        tokens = _tokens(el)
        self.runs(out, tokens, kind)
        if count and any(t.key.strip() for t in tokens):
            self.count(kind)
        return out

    def count(self, kind: str) -> None:
        if kind == "ins":
            self.added += 1
        else:
            self.removed += 1

    @staticmethod
    def table_frame(tbl: ET.Element) -> ET.Element:
        out = ET.Element(f"{_W}tbl")
        out.extend(deepcopy(c) for c in tbl if _name(c) in ("tblPr", "tblGrid"))
        return out

    def row_frame(self, row: ET.Element, kind: str = "") -> ET.Element:
        out = ET.Element(f"{_W}tr")
        out.extend(deepcopy(c) for c in row if _name(c) in ("tblPrEx", "trPr"))
        trpr = out.find(f"{_W}trPr")
        for old in list(trpr) if trpr is not None else []:
            if _name(old) in ("ins", "del", "trPrChange"):
                trpr.remove(old)
        if kind:
            if trpr is None:
                trpr = ET.SubElement(out, f"{_W}trPr")
            trpr.append(self.mark(kind))
        return out

    @staticmethod
    def cell_frame(cell: ET.Element) -> ET.Element:
        out = ET.Element(f"{_W}tc")
        out.extend(deepcopy(c) for c in cell if _name(c) == "tcPr")
        return out

    def row(self, row: ET.Element, kind: str) -> ET.Element:
        out = self.row_frame(row, kind)
        for cell in _cells(row):
            frame = self.cell_frame(cell)
            frame.extend(self.whole(b, kind, count=False) for b in _blocks(cell))
            out.append(frame)
        self.count(kind)
        return out

    def pair(self, old: ET.Element, new: ET.Element) -> ET.Element:
        """The same paragraph in both versions: only its changed words are marked."""
        out = self.paragraph(new)
        a, b = _tokens(old), _tokens(new)
        keys_a, keys_b = [t.key for t in a], [t.key for t in b]
        if keys_a == keys_b:
            self.runs(out, b)
            return out
        self.changed += 1
        steps = SequenceMatcher(None, keys_a, keys_b, autojunk=False).get_opcodes()
        kept = sum(len(k) for op, i1, i2, *_ in steps if op == "equal" for k in keys_a[i1:i2] if k.strip())
        total = max(sum(len(k) for k in keys if k.strip()) for keys in (keys_a, keys_b))
        if kept < KEEP_WORDS * total:
            steps = [("replace", 0, len(a), 0, len(b))]
        merged: list[list[int]] = []  # [equal, i1, i2, j1, j2]: two changes a space or a sign apart are one
        for op, i1, i2, j1, j2 in steps:
            same = op == "equal"
            if same and merged and i2 < len(a) and j2 < len(b) and not re.search(r"\w|\x00", "".join(keys_a[i1:i2])):
                same = False
            if merged and not same and not merged[-1][0]:
                merged[-1][2], merged[-1][4] = i2, j2
            else:
                merged.append([same, i1, i2, j1, j2])
        for same, i1, i2, j1, j2 in merged:
            if same:
                self.runs(out, b[j1:j2])
            else:
                self.runs(out, a[i1:i2], "del")
                self.runs(out, b[j1:j2], "ins")
        return out

    def table(self, old: ET.Element, new: ET.Element) -> ET.Element:
        out = self.table_frame(new)
        for a, b in _align([_Item(r) for r in _rows(old)], [_Item(r) for r in _rows(new)], _score):
            if b is None:
                out.append(self.row(a.el, "del"))
            elif a is None:
                out.append(self.row(b.el, "ins"))
            else:
                row = self.row_frame(b.el)
                for cell_a, cell_b in zip(_cells(a.el), _cells(b.el)):
                    cell = self.cell_frame(cell_b)
                    cell.extend(self.blocks(_blocks(cell_a), _blocks(cell_b)))
                    row.append(cell)
                out.append(row)
        return out

    def blocks(self, old: list[ET.Element], new: list[ET.Element]) -> list[ET.Element]:
        """The content of the body or of a cell. Its last paragraph is always the same one: Word cannot remove it."""
        last = bool(old and new and _name(old[-1]) == _name(new[-1]) == "p")
        a, b = [_Item(x) for x in old], [_Item(x) for x in new]
        pairs = _align(a[:-1], b[:-1], _score) + [(a[-1], b[-1])] if last else _align(a, b, _score)
        out: list[ET.Element] = []
        for x, y in pairs:
            made = (self.whole(x.el, "del") if y is None else self.whole(y.el, "ins") if x is None
                    else self.table(x.el, y.el) if y.kind == "tbl" else self.pair(x.el, y.el))
            if out and _name(out[-1]) == _name(made) == "tbl" and (x is None or y is None):
                # two tables side by side would become one: a paragraph that disappears either way keeps them apart
                out.append(self.paragraph(ET.Element(f"{_W}p"), ("ins", "del")))
            out.append(made)
        return out


_COMMENT_PART = re.compile(r"^word/(?:comments\w*|people)\.xml$")


def _relationship_part(name: str) -> str:
    return re.sub(r"([^/]+)$", r"_rels/\1.rels", name)


def _package(parts: dict[str, bytes], root: ET.Element, notice: str) -> dict[str, bytes]:
    """The new document's files with the copy's text, without its comments, and with *notice* on every page."""
    parts = {n: d for n, d in parts.items() if not _COMMENT_PART.match(n)
             and n not in {_relationship_part("word/comments.xml")}}
    types = parts["[Content_Types].xml"].decode("utf-8")
    types = re.sub(r'<Override\b[^>]*PartName="/word/(?:comments\w*|people)\.xml"[^>]*?(?:/>|></Override>)', "", types)
    header = "word/headerComparaison.xml"
    types = types.replace("</Types>", f'<Override PartName="/{header}" ContentType="application/vnd.openxmlformats-'
                                      'officedocument.wordprocessingml.header+xml"/></Types>')
    rels = parts["word/_rels/document.xml.rels"].decode("utf-8")
    rels = re.sub(r'<Relationship\b[^>]*Target="/?(?:word/)?(?:comments\w*|people)\.xml"[^>]*?(?:/>|></Relationship>)', "", rels)
    rels = rels.replace("</Relationships>", f'<Relationship Id="rIdComparaison" Type="{fd.R_NS}/header" '
                                            'Target="headerComparaison.xml"/></Relationships>')
    parts["[Content_Types].xml"], parts["word/_rels/document.xml.rels"] = types.encode("utf-8"), rels.encode("utf-8")
    parts[header] = (
        f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<w:hdr xmlns:w="{fd.W_NS}"><w:p><w:pPr>'
        '<w:shd w:val="clear" w:color="auto" w:fill="FEF3C7"/><w:spacing w:before="0" w:after="0"/></w:pPr><w:r><w:rPr><w:b/>'
        f'<w:color w:val="92400E"/><w:sz w:val="16"/></w:rPr><w:t xml:space="preserve">{fd.escape(notice)}</w:t></w:r></w:p></w:hdr>'
    ).encode("utf-8")
    for sect in root.iter(f"{_W}sectPr"):
        for ref in sect.findall(f"{_W}headerReference") + sect.findall(f"{_W}titlePg"):
            sect.remove(ref)
        sect.insert(0, ET.Element(f"{_W}headerReference", {f"{_W}type": "default", f"{_R}id": "rIdComparaison"}))
    ET.register_namespace("w", fd.W_NS)
    ET.register_namespace("r", fd.R_NS)
    parts["word/document.xml"] = (b'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
                                  + ET.tostring(root, encoding="utf-8"))
    return parts


def compare(old: Path, new: Path, out: Path) -> dict[str, int]:
    """Write *out*, *new* with its changes since *old* tracked; returns how many paragraphs and table rows were
    « changed », « added » and « removed ». Nothing is written when the text is the same."""
    _parts, before = _load(old)
    parts, after = _load(new)
    a, b = (_VERSION.search(p.name) for p in (old, new))
    label = f"V{a.group(1)} → V{b.group(1)}" if a and b else f"{old.stem} → {new.stem}"
    writer = _Writer(f"{AUTHOR} {label}")
    body_old, body = before.find(f"{_W}body"), after.find(f"{_W}body")
    if body_old is None or body is None:
        raise ValueError("document without a body")
    section = body.find(f"{_W}sectPr")
    content = writer.blocks(_blocks(body_old), _blocks(body))
    body[:] = content + ([section] if section is not None else [])
    found = {"changed": writer.changed, "added": writer.added, "removed": writer.removed}
    if not any(found.values()):
        return found
    notice = (f"Copie de comparaison {label} · les changements sont en suivi des modifications · "
              f"document officiel : {new.name}")
    parts = _package(parts, after, notice)
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_name(out.name + ".tmp")
    try:
        with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
            for name, data in parts.items():
                z.writestr(name, data)
        tmp.replace(out)
        _original(out).write_text("\n".join(_plain(out)), encoding="utf-8")
    finally:
        tmp.unlink(missing_ok=True)
    return found


def summary(found: dict[str, int]) -> str:
    """« 3 passages modifiés, 1 ajouté, 2 supprimés » (a passage: a paragraph or a table row)."""
    n, a, r = found["changed"], found["added"], found["removed"]
    s = lambda k: "s" if k > 1 else ""  # noqa: E731
    return f"{n} passage{s(n)} modifié{s(n)}, {a} ajouté{s(a)}, {r} supprimé{s(r)}"


def ensure(new: Path, old: Path | None = None) -> Path | None:
    """The comparison copy of *new* with *old* (default: the version before), made if it is not there, made again when
    a version changed since; a copy the user wrote in is kept. None when there is no earlier version or the text is
    the same."""
    old = old or previous(new)
    if old is None:
        return None
    out = copy_path(old, new)
    if not out.is_file():
        compare(old, new, out)
    elif max(f.stat().st_mtime for f in (old, new)) > out.stat().st_mtime:
        found = read(out, new)
        if not found["comments"] and not found["edits"]:
            compare(old, new, out)
    return out if out.is_file() else None


# --- What the user wrote in the copy ----------------------------------------------------------------------------

def _original(copy: Path) -> Path:
    """The copy's text as it was made: what tells the user's edits, even once the official document has changed."""
    return copy.with_name(f".{copy.stem}.txt")


def _plain(path: Path) -> list[str]:
    with zipfile.ZipFile(path) as z:
        lines = fd._document_lines(z.read("word/document.xml").decode("utf-8", "replace"))[0]
    return [text for line in lines if (text := re.sub(r"\s+", " ", line).strip())]


def read(copy: Path, new: Path) -> dict[str, Any]:
    """The user's comments in the copy (« report », « comments », « unresolved ») and the lines where its text is no
    longer what the copy was made with (« edits »): they typed in it, or refused a change."""
    report = fd.read(copy)
    start, end = report.index("\n## Commentaires ("), report.index("\n## Modifications suivies (")
    comments = report[start + 1:end].strip()
    resolved = re.findall(r"(?m)^- Résolu : (.+)$", comments)
    made = _original(copy)
    official = made.read_text(encoding="utf-8").split("\n") if made.is_file() else _plain(new)
    seen = _plain(copy)
    edits = []
    for op, i1, i2, j1, j2 in SequenceMatcher(None, official, seen, autojunk=False).get_opcodes():
        if op != "equal":
            edits.append(f"« {' ⏎ '.join(official[i1:i2]) or '(rien)'} » → « {' ⏎ '.join(seen[j1:j2]) or '(rien)'} »")
    return {"report": comments, "comments": len(resolved), "edits": edits,
            "unresolved": sum(1 for r in resolved if not r.lower().startswith("oui"))}


UNREADABLE = "Copie de comparaison illisible : {} (ouverte dans Word ?) ; vos commentaires n'y sont pas lus"
_READ: dict[str, tuple[tuple, dict[str, Any]]] = {}


def notes(new: Path, unreadable: Callable[[Path, Exception], None]) -> list[tuple[Path, dict[str, Any]]]:
    """What the user wrote in the comparison copies of this version: (copy, read()), only those with something. Read
    again only when a file changes; *unreadable* is told of a copy that cannot be read."""
    out = []
    for copy in copies(new):
        try:
            key = tuple((s.st_mtime_ns, s.st_size) for s in (copy.stat(), new.stat()))
            cached = _READ.get(str(copy))
            if not cached or cached[0] != key:
                cached = _READ[str(copy)] = (key, read(copy, new))
        except Exception as exc:  # noqa: BLE001 — Word holds it, or it is damaged
            unreadable(copy, exc)
            continue
        if cached[1]["comments"] or cached[1]["edits"]:
            out.append((copy, cached[1]))
    return out
