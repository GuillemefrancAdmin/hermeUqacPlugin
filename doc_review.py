"""What the UQAC Projets page reads in a Word deliverable (its text, what is still « À préciser », its solutions,
its milestones), and the requests the user makes there.

A request (values given, a correction asked for, an approval) is a Markdown file of the phase's ``userreference/``,
« <AAAAMMJJ>_<code>_Demande-page_<n>.md », bound to one version of the document by its SHA-256. The page writes
it; the agent reads it with « resume » and closes it with « page_request_done ». Nothing here changes a document.
"""
from __future__ import annotations

import hashlib
import re
import time
from pathlib import Path
from typing import Any

MISSING = re.compile(r"À préciser|À attribuer", re.I)
HYPOTHESIS = re.compile(r"hypothèses? à confirmer|estimations? à confirmer", re.I)
# Rows and columns the plugin computes: the user never fills them.
_COMPUTED_ROW = re.compile(r"^(grand total|sous-total|total\b|ratios?\b)", re.I)
_COMPUTED_COLUMN = re.compile(r"^(total\b|%$)", re.I)
_NUMBER_COLUMN = re.compile(r"^(n°|numéro)", re.I)
_CLAUSE = re.compile(r"(?<=[.;])\s+|\s/\s|\n")
_KINDS = (
    ("people", re.compile(r"\bnoms?\b|courriel|approuvé par|responsables?\b|promot|mandataire|initiat(eur|rice)|nombre de personnes", re.I)),
    ("costs", re.compile(r"coût|budget|k\$|financ|montant|rémunération|dépense|investissement|amortissement|récurrence|réserve|subvention|\bfonds\b|\bprix\b", re.I)),
    ("dates", re.compile(r"\bdates?\b|durée|échéanc|\bdébut|\bfin\b|jalon|approuvé le|calendrier", re.I)),
    ("efforts", re.compile(r"\befforts?\b|\(j-p\)|jours-personnes|ressources externes", re.I)),
)

REQUEST_KINDS = {"values": "Valeurs fournies", "correction": "Correction demandée", "approval": "Approbation"}
REQUEST_FOLDER = "userreference"
REQUEST_NAME = re.compile(r"^\d{8}_([A-Z]+(?:-[A-Z]+)*)_Demande-page_(\d+)\.md$")
OPEN_STATUS = "à traiter"
MAX_ITEMS = 200
MAX_VALUE = 4000


# --- The document -------------------------------------------------------------------------------------------

def blocks(report: str) -> list[dict[str, Any]]:
    """The document's text (``fiche_docx.read``) as headings, paragraphs, list items and tables, in order."""
    text = report.split("## Texte actuel du document", 1)[-1]
    end = text.rfind("\n## Commentaires (")
    out: list[dict[str, Any]] = []
    for line in (text[:end] if end >= 0 else text).splitlines():
        if not line.strip():
            continue
        if line.startswith("| ") and line.endswith(" |"):
            cells = [c.strip() for c in line[2:-2].split(" | ")]
            if out and out[-1]["type"] == "table" and len(out[-1]["rows"][0]) == len(cells):
                out[-1]["rows"].append(cells)
            else:
                out.append({"type": "table", "rows": [cells]})
        elif m := re.match(r"(#{1,6}) (.+)", line):
            out.append({"type": "heading", "level": len(m.group(1)), "text": m.group(2).strip()})
        elif line.lstrip().startswith("• "):
            out.append({"type": "item", "text": line.lstrip()[2:].strip()})
        else:
            out.append({"type": "text", "text": line.strip()})
    for index, block in enumerate(out):
        block["id"] = index
        if block["type"] == "table":
            block["header"] = _has_header(block["rows"])
    return out


def _has_header(rows: list[list[str]]) -> bool:
    """A table of three columns or more has a header row; one of two columns only when it is not label and value."""
    first = rows[0]
    if len(rows) < 2 or any(not c or MISSING.search(c) for c in first):
        return False
    return len(first) >= 3 or first[0].lower() in ("phase", "sigle", "catégorie", "critère")


def _sections(doc: list[dict[str, Any]]):
    """Each block that is not a heading, with the title of its section."""
    section = ""
    for block in doc:
        if block["type"] == "heading":
            section = block["text"]
        else:
            yield section, block


def _kind(*texts: str) -> str:
    joined = " ".join(texts)
    return next((name for name, pattern in _KINDS if pattern.search(joined)), "other")


def _short(text: str, limit: int = 220) -> str:
    return text if len(text) <= limit else text[:limit - 1].rstrip() + "…"


def _topics(text: str) -> list[str]:
    """What is unknown in a text: « Coût annuel actuel : À préciser » gives « Coût annuel actuel »."""
    topics = []
    for clause in _CLAUSE.split(text):
        if not MISSING.search(clause) or "« À préciser »" in clause:  # it speaks of the words, nothing is missing
            continue
        topic = MISSING.split(clause)[0]
        if "(" in topic and ")" not in topic[topic.rfind("("):]:  # « Direction du STI (nom À préciser) »
            at = topic.rfind("(")
            topic = topic[:at] + "— " + topic[at + 1:]
        topic = re.sub(r"\s+", " ", topic).strip(" :;,.()/—-•")
        topics.append(topic or re.sub(r"\s+", " ", MISSING.sub("", clause)).strip(" :;,.()/k$—-•"))
    return list(dict.fromkeys(topics))


def missing(doc: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """What the document still leaves « À préciser », one entry for a table row or a sentence; the totals the plugin
    computes are left out. ``fields``: the row's empty columns; ``context``: where it is read."""
    out: list[dict[str, Any]] = []
    seen: set[tuple] = set()

    def add(section: str, label: str, fields: list[str], context: str, block: int) -> None:
        label = _short(label or section, 160)
        key = (section, label, tuple(fields))
        if key in seen:
            return
        seen.add(key)
        # the label says what is asked; the section only decides when it does not
        kind = _kind(label, *fields)
        out.append({"id": hashlib.sha1(repr(key).encode()).hexdigest()[:12], "section": section, "label": label,
                    "fields": fields, "context": _short(context), "block": block,
                    "kind": kind if kind != "other" else _kind(section)})

    for section, block in _sections(doc):
        if block["type"] != "table":
            if MISSING.search(block["text"]):
                for topic in _topics(block["text"]):
                    add(section, topic, [], block["text"], block["id"])
            continue
        rows = block["rows"]
        head = rows[0] if block["header"] else None
        group = ""
        for cells in rows[1:] if head else rows:
            if len(cells) > 2 and cells[0] and not any(cells[1:]):
                group = cells[0]
                continue
            if _COMPUTED_ROW.match(cells[0]) or not any(MISSING.search(c) for c in cells):
                continue
            numbered = bool(head and _NUMBER_COLUMN.match(head[0]) and len(cells) > 2)
            name = cells[1] if numbered else cells[0]
            label = re.sub(r"\s*\([^()]*…[^()]*\)|^\d+\.\s+", "", MISSING.sub("…", name)).strip()
            if group:
                label = f"{re.sub(r'^Étape de réalisation — ', '', group)} · {label}"
            fields: list[str] = []
            for i, cell in enumerate(cells):
                if not MISSING.search(cell) or (head and _COMPUTED_COLUMN.match(head[i])):
                    continue
                column = head[i] if head else ""
                if not MISSING.split(cell)[0].strip():  # « À préciser », « À préciser (hypothèse…) »
                    fields.append(column)
                else:
                    fields += [t.rsplit(" — ", 1)[-1] for t in _topics(cell)]
            fields = [f for f in dict.fromkeys(fields) if f and f != name]
            if fields or not head:
                add(section, label, fields, " · ".join(c for c in cells if c), block["id"])
    return out


_LEVELS = (("élevée", 3), ("bonne", 2), ("partielle", 1), ("faible", 0))


def solutions(doc: list[dict[str, Any]]) -> dict[str, Any] | None:
    """The solutions the document compares, as it states them: the dossier d'affaires (« Solutions envisagées ») or
    the dossier d'opportunité (« scénarios de solution »). No score is made up; None when it compares none."""
    table = next(((s, b) for s, b in _sections(doc) if b["type"] == "table" and b["header"] and
                  (s.startswith("Solutions envisagées") or "scénarios de solution" in s)), None)
    if table is None:
        return None
    rows = table[1]["rows"]
    numbered = bool(_NUMBER_COLUMN.match(rows[0][0]))
    options: list[dict[str, Any]] = []
    criteria: list[str] = []
    for cells in rows[1:]:
        name = cells[1] if numbered else re.sub(r"^\d+\.\s*", "", cells[0])
        recommended = "(recommandée)" in name
        name = name.replace("(recommandée)", "").strip()
        values: dict[str, str] = {}
        for column, cell in list(zip(rows[0], cells))[2 if numbered else 1:]:
            parts = [p.partition(" : ") for p in cell.split(" / ")]
            if column.startswith("Éléments") and all(sep for _k, sep, _v in parts):
                values.update({k.strip(): re.sub(r"(À préciser|S\. O\.) k\$", r"\1", v.strip()) for k, _sep, v in parts})
            else:
                values[column] = cell
        criteria += [c for c in values if c not in criteria]
        fit = next((v for k, v in values.items() if k.startswith("Adéquation")), "").lower()
        level = next((n for word, n in _LEVELS if fit.startswith(word)), None)
        kept = next((v for k, v in values.items() if k.startswith("Retenu")), "")
        options.append({"name": name, "recommended": recommended, "fallback": False, "level": level,
                        "excluded": kept.lower().startswith("non"), "values": values})
    for _section, block in _sections(doc):
        m = re.match(r"Solution de rechange\s*:\s*(.+)", block.get("text") or "")
        if m:
            code = re.match(r"S\d+(-\w+)?\b", m.group(1))
            for option in options:
                option["fallback"] = not option["recommended"] and (
                    bool(code) and re.match(rf"{re.escape(code.group(0))}(?![\w-])", option["name"]) is not None
                    or not code and m.group(1).lower().startswith(option["name"].lower()))
    risks = []
    for section, block in _sections(doc):
        if block["type"] == "table" and block["header"] and "Titre du risque" in block["rows"][0]:
            head = block["rows"][0]
            at = {name: i for i, name in enumerate(head)}
            for cells in block["rows"][1:]:
                risks.append({"title": cells[at["Titre du risque"]],
                              "before": cells[at["Gravité initiale"]] if "Gravité initiale" in at else "",
                              "after": cells[at["Gravité résiduelle"]] if "Gravité résiduelle" in at else ""})
    return {"options": options, "criteria": criteria, "risks": risks,
            "decided": any(o["recommended"] for o in options)}


def deadline(doc: list[dict[str, Any]]) -> str:
    """The last date of the document's milestones (AAAA-MM-JJ), "" when they have none."""
    dates = [d for section, block in _sections(doc) if block["type"] == "table" and "jalon" in " ".join(
             [section, *block["rows"][0]]).lower() for cells in block["rows"] for c in cells
             for d in re.findall(r"\b20\d\d-[01]\d-[0-3]\d\b", c)]
    return max(dates, default="")


def hypotheses(doc: list[dict[str, Any]]) -> int:
    texts = [c for b in doc for c in ([b["text"]] if "text" in b else [c for row in b["rows"] for c in row])]
    return sum(len(HYPOTHESIS.findall(t)) for t in texts)


# The fiche's three roles: its row, the role on the page, and what the form says the person does.
FICHE_ROLES = (
    ("Personne promotrice", "Personne promotrice", "Porte l'initiative au nom de son service"),
    ("Personne mandataire", "Personne mandataire", "Mène le travail"),
    ("Personne initiatrice", "Personne initiatrice", "A soumis l'idée"),
)
_TO_CONFIRM = re.compile(r"\s*\(hypothèses? à confirmer\)|\s*[;,]\s*hypothèses? à confirmer(?=\s*[);]|$)", re.I)

_DUTY = re.compile(r"\s+—\s+responsabilités?\s*:\s*", re.I)  # a dash alone may be part of the name
_NO_NAME = re.compile(r"\s*\(noms? à préciser\)", re.I)


def _person(name: str, group: str, roles: list[str], duties: list[str], email: str = "", service: str = "") -> dict[str, Any]:
    texts = [name, service, *duties]
    known = [_TO_CONFIRM.sub("", t).strip() for t in texts]
    shown = _NO_NAME.sub("", known[0])
    return {"name": shown, "unknown": not shown or shown != known[0] or shown.lower().startswith("à préciser"),
            "to_confirm": known != [t.strip() for t in texts], "group": group, "roles": roles,
            "responsibilities": [d for d in known[2:] if d], "service": known[1],
            "email": email if "@" in email else ""}


def people(fiche_rows: list, fiche_texts: dict[str, list[str]], affaires_rows: list) -> list[dict[str, Any]]:
    """Who the project concerns and what each one does in it: the fiche's three roles (one entry for a person who
    has several), the groups it says benefit (« <groupe> — responsabilité : <…> »), then the dossier d'affaires' table
    of who carries the project out."""
    out: list[dict[str, Any]] = []
    cells = [c for heading, c in fiche_rows if heading.startswith("Personne promotrice")]
    service = next((c[1] for c in cells if c[0].startswith("Service de la personne promotrice") and len(c) > 1), "")
    for label, role, duty in FICHE_ROLES:
        row = next((c for c in cells if c[0].startswith(label) and len(c) > 1), None)
        if row is None:
            continue
        new = _person(row[1], "roles", [role], [duty], row[2] if len(row) > 2 else "", service if role == FICHE_ROLES[0][1] else "")
        same = next((p for p in out if not new["unknown"] and p["name"].lower() == new["name"].lower()), None)
        if same:
            same["roles"] += new["roles"]
            same["responsibilities"] += new["responsibilities"]
            same["email"] = same["email"] or new["email"]
        else:
            out.append(new)
    for heading, lines in fiche_texts.items():
        if heading.startswith("Partie(s) prenante(s)"):
            for line in lines:
                name, duty = (_DUTY.split(line.lstrip("•- "), maxsplit=1) + [""])[:2]
                if name.strip():
                    out.append(_person(name, "beneficiaries", [], [duty or "Bénéficie du projet"]))
    inside = ""
    for heading, row in affaires_rows:
        if row and row[0].startswith("Parties prenantes à la réalisation"):
            inside = heading
        elif inside and heading != inside:
            break
        elif inside and len(row) > 1 and row[0] and row[0] != "À préciser":
            out.append(_person(row[0], "execution", [], [d.strip(" •") for d in re.split(r"\s*/\s*(?=•)", row[1])]))
    return out


def fingerprint(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


# --- The user's requests --------------------------------------------------------------------------------------

def _line(value: Any, limit: int = MAX_VALUE) -> str:
    """The user's text on one line, so that it can never look like a heading or a field of the file."""
    return re.sub(r"\s+", " ", str(value or "")).strip()[:limit]


def write_request(phase_folder: Path, code: str, kind: str, document: str, sha: str,
                  items: list[dict[str, Any]]) -> Path:
    """Save a request in its own new file; ``items``: section, label and the value or correction."""
    folder = phase_folder / REQUEST_FOLDER
    folder.mkdir(parents=True, exist_ok=True)
    taken = [int(m.group(2)) for f in folder.iterdir() if (m := REQUEST_NAME.match(f.name))]
    lines = ["# Demande faite dans la page UQAC Projets", "", f"Statut : {OPEN_STATUS}",
             f"Nature : {REQUEST_KINDS[kind]}", f"Document : {document}", f"Empreinte : {sha}",
             f"Faite le : {time.strftime('%Y-%m-%d %H:%M')}"]
    section = None
    for item in items:
        if _line(item.get("section")) != section:
            section = _line(item.get("section"))
            lines += ["", f"## {section or 'Document'}"]
        lines.append(f"- {_line(item.get('label'), 300) or 'Remarque'} → {_line(item.get('value'))}")
    number = max(taken, default=0) + 1
    while True:
        path = folder / f"{time.strftime('%Y%m%d')}_{code}_Demande-page_{number}.md"
        try:
            with path.open("x", encoding="utf-8") as out:  # never over another request
                out.write("\n".join(lines) + "\n")
            return path
        except FileExistsError:
            number += 1


def read_request(path: Path) -> dict[str, Any]:
    text = path.read_text(encoding="utf-8")
    head = text.split("\n## ", 1)[0]

    def field(name: str) -> str:
        m = re.search(rf"(?m)^{name}\s*:\s*(.+)$", head)
        return m.group(1).strip() if m else ""
    status = field("Statut")
    label = field("Nature")
    return {"name": path.name, "kind": next((k for k, v in REQUEST_KINDS.items() if v == label), ""), "label": label,
            "open": status == OPEN_STATUS, "status": status, "document": field("Document"), "sha": field("Empreinte"),
            "made": field("Faite le"), "result": field("Résultat"), "count": len(re.findall(r"(?m)^- ", text)),
            "text": text}


def requests(root: Path, phase_folders: tuple[str, ...]) -> list[dict[str, Any]]:
    """Every request of the project, oldest first, each with its ``path`` from the project folder."""
    out = []
    for number, name in enumerate(phase_folders, 1):
        folder = root / name / REQUEST_FOLDER
        for f in folder.glob("*_Demande-page_*.md") if folder.is_dir() else []:
            if REQUEST_NAME.match(f.name):
                out.append({**read_request(f), "phase": number, "path": f.relative_to(root).as_posix()})
    return sorted(out, key=lambda r: (r["made"], int(REQUEST_NAME.match(r["name"]).group(2))))


def close_request(path: Path, status: str, result: str = "") -> None:
    """Replace « Statut : à traiter »; the rest of the request stays as the user made it."""
    text = path.read_text(encoding="utf-8")
    line = f"Statut : {status} le {time.strftime('%Y-%m-%d %H:%M')}" + (f"\nRésultat : {_line(result, 1000)}" if result else "")
    path.write_text(re.sub(r"(?m)^Statut : .*$", lambda _m: line, text, count=1), encoding="utf-8")
