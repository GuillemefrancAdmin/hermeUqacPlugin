"""UQAC Project Management — Cadrage (grill) management for UQAC projects.

Mounted by Hermes at /api/plugins/uqac-project-management.

Routes:
- GET /projects — projects flagged « Type : UQAC », each with its Cadrage summary.
- GET /workspace/{id}/phases — the six LGGRI phases: name, status, kanban cards and, for the current phase, the
  resume note (« ## Reprise » of AGENTS.md) (the UQAC page's tabs).
- GET /setup — « 0 · Installation » : Hermes and Hermes Desktop versions, each agent and its plugins (version, on or
  off, installed or updated when, update waiting), and the running check or update; POST /setup/check, /setup/update
  (/uqac update, in the background) and /setup/restart (Hermes Desktop and its background service).
- GET /workspace/{id}/delete-plan — what « Supprimer » removes (boards, project entries, chats, folder).
- POST /workspace/{id}/delete — delete the project everywhere in this Hermes; body {"confirm": <project name>}.
- GET /workspace/{id}/cadrage — latest Cadrage questions file, questions with lettered choices,
  saved answers, clarity report over the fixed points.
- POST /workspace/{id}/cadrage/answer — one answer (letter choice or free text), with input checks.
- POST /workspace/{id}/cadrage/round — a grill round (≤ 5 questions, lettered choices, one
  recommended letter), written into the project's next version questions file.

Grill rules (project-kickoff spec): at most 5 questions per round, numbered, in French, each with
2 to 4 lettered choices A–D and one recommended letter; keep asking until the fixed points are
clear. The plugin stores and reports the Cadrage state; the clarity judgement (vague answers,
contradictions) stays with the agent.

An error a route goes on after is given to ``_warn``: the reply's « warnings » (``_reports_warnings``) lists them,
in French, and the page shows them.
"""
from __future__ import annotations

import functools
import inspect
import json
import logging
import os
import re
import sqlite3
import time
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Body, Query, Request
from fastapi.responses import JSONResponse

log = logging.getLogger("hermes_plugins.uqac_project_management.dashboard")

router = APIRouter()

# Grill limits (project-kickoff spec): ≤ 5 questions per round, lettered choices A–D.
MAX_QUESTIONS_PER_ROUND = 5
LETTERS = ("A", "B", "C", "D")
MIN_CHOICES = 2
MAX_CHOICES = 4
ANSWER_CHAR_LIMIT = 2000

# Fixed Cadrage points (project-kickoff A0.2): each needs a clear answer from the user.
CADRAGE_POINTS = (
    "Type de projet",
    "Objectif",
    "Portée (dans)",
    "Portée (hors)",
    "Audience",
    "Contraintes",
    "Échéance",
    "Livrable attendu",
    "Sources déjà disponibles",
)

# Questions files: *CadrageQuestions*V<n>.md (latest version of each wins).
_Q_FILE_RE = re.compile(r"^(?P<base>.*CadrageQuestions.*?)V(?P<ver>\d+(?:\.\d+)*)\.md$", re.IGNORECASE)
_Q_HEAD_RE = re.compile(r"^\*\*Q(?P<num>\d+)\.\s*(?P<text>.+?)\*\*\s*(?P<note>.*)$")
_Q_CHOICE_RE = re.compile(r"^(?P<letter>[A-D])\.\s+(?P<label>.+)$")
# grill-me rounds (the uqac agent's skill): « ❓ Q1 — title: body » then « ➡️ Recommandation : … » (free text)
_Q_GRILL_RE = re.compile(r"^❓\s*Q(?P<num>\d+)\s*[—–-]\s*(?P<text>.+)$")
_Q_REC_RE = re.compile(r"Recomm[ae]ndation\s*:\s*(?P<text>.+)$")
_Q_ROW_RE = re.compile(r"^\|\s*Q(?P<num>\d+)\s*\|")
_Q_SKIP_DIRS = {".git", "node_modules", ".venv", "venv", "__pycache__", "dist", "build", ".hermes-project"}


def _warn(text: str, exc: BaseException | str | None = None) -> None:
    """Report an error this route goes on after (uqac_agent.warn): Hermes's log, and the page."""
    _uqac_agent().warn(text, exc)


def _reports_warnings(route):
    """The route's reply gets « warnings »: every error met while making it. An error nothing expected becomes an
    error reply that says what happened."""
    @functools.wraps(route)
    def wrapper(*args: Any, **kwargs: Any):
        with _uqac_agent().collecting() as found:
            try:
                reply = route(*args, **kwargs)
            except Exception as exc:  # noqa: BLE001 — told to the user, with its details in the log
                log.exception("uqac: %s failed", route.__name__)
                message = " · ".join([f"Erreur imprévue du plugin UQAC : {type(exc).__name__} : {exc}", *found])
                return JSONResponse({"error": {"code": "unexpected", "message": message}}, status_code=500)
        if isinstance(reply, dict):
            reply["warnings"] = list(found)
        return reply
    return wrapper


def _read_text(path: Path) -> str:
    """The text of a file; "" when it is not there, or (with a warning) when it cannot be read."""
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except (FileNotFoundError, NotADirectoryError):
        return ""
    except OSError as exc:
        _warn(f"Fichier illisible : {path}", exc)
        return ""


def _hermes_home() -> Path:
    try:
        from hermes_constants import get_hermes_home
        return Path(get_hermes_home())
    except Exception:
        env = os.environ.get("HERMES_HOME")
        if env:
            return Path(env)
        return Path.home() / ".hermes"


def _plugin_data_dir() -> Path:
    d = _hermes_home() / "plugin-data" / "uqac-project-management"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _project_lists() -> list[tuple[Path, dict[str, str]]]:
    """Every agent's project list, as (projects.db, ``profile`` argument to read it with): the uqac agent first
    (/uqac newProject registers the project in the agent the chat runs in), then the others, then the default agent.

    Hermes 1.1 keeps one file for all the agents and shows each agent only its own projects: it is read as each
    agent. Before, each agent has its file, read without argument."""
    from hermes_cli import projects_db as pdb
    try:
        from hermes_constants import get_default_hermes_root
        root = Path(get_default_hermes_root())
    except Exception:
        root = _hermes_home()
    profiles = sorted((d for d in (root / "profiles").glob("*") if d.is_dir() and not d.name.startswith(".")),
                      key=lambda d: (d.name != "uqac", d.name)) if (root / "profiles").is_dir() else []
    if hasattr(pdb, "shared_projects_root"):
        return [(root / "projects.db", {"profile": name}) for name in [*(d.name for d in profiles), "default"]]
    return [(d / "projects.db", {}) for d in profiles if (d / "projects.db").is_file()] + [(root / "projects.db", {})]


def _get_project(project_id: str) -> dict[str, Any] | None:
    from hermes_cli import projects_db as pdb
    for db, view in _project_lists():
        try:
            with pdb.connect_closing(db_path=db, **view) as conn:
                proj = pdb.get_project(conn, project_id, **view)
                if proj:
                    return proj.to_dict()
        except Exception as exc:
            _warn(f"Liste de projets illisible : {db}", exc)
    return None


def _list_projects() -> list[dict[str, Any]]:
    """Every agent's projects, once per folder (the first agent that has it wins)."""
    from hermes_cli import projects_db as pdb
    out: list[dict[str, Any]] = []
    seen: set[str] = set()
    for db, view in _project_lists():
        try:
            with pdb.connect_closing(db_path=db, **view) as conn:
                projects = [p.to_dict() for p in pdb.list_projects(conn, include_archived=True, **view)]
        except Exception as exc:
            _warn(f"Liste de projets illisible : {db}", exc)
            continue
        for proj in projects:
            key = os.path.normcase(os.path.normpath(str(proj.get("primary_path") or proj.get("id"))))
            if key not in seen:
                seen.add(key)
                out.append(proj)
    return out


def _known_folder(folder: str) -> bool:
    """Whether any agent of this Hermes has a project with this folder."""
    from hermes_cli import projects_db as pdb
    for db, view in _project_lists():
        try:
            with pdb.connect_closing(db_path=db, **view) as conn:
                if pdb.find_by_primary_path(conn, folder, include_archived=True, **view):
                    return True
        except Exception as exc:
            _warn(f"Liste de projets illisible : {db}", exc)
    return False


# --- A UQAC project missing from Hermes's projects comes back ----------------------------------------
# Hermes's project list can lose an entry (seen on 2026-12-21, cause unknown) while the project's folder and
# kanban boards are intact. Every card of a UQAC board records the project's folder (« Projet : <folder> »),
# so the page finds the UQAC projects through the boards and adds back those Hermes lost. The page's
# « Supprimer » removes the boards too, so a project deleted there never comes back.

_PROJECT_LINE_RE = re.compile(r"^Projet\s*:\s*(?P<path>.+?)\s*$", re.MULTILINE)
_RECOVER_EVERY_S = 30.0
_last_recover = 0.0


def _board_project_folders() -> set[str]:
    """The project folders named on the cards of every kanban board of this Hermes."""
    try:
        from hermes_constants import get_default_hermes_root
        boards = Path(get_default_hermes_root()) / "kanban" / "boards"
    except Exception:
        return set()
    folders: set[str] = set()
    for db in boards.glob("*/kanban.db"):
        try:
            conn = sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True, timeout=2)
            try:
                rows = conn.execute("SELECT body FROM tasks WHERE body LIKE '%Projet :%' LIMIT 1").fetchall()
            finally:
                conn.close()
        except sqlite3.Error as exc:
            if "no such table" not in str(exc):  # a board with no card yet
                _warn(f"Tableau kanban illisible : {db.parent.name}", exc)
            continue
        for (body,) in rows:
            match = _PROJECT_LINE_RE.search(body or "")
            if match:
                folders.add(match.group("path"))
    return folders


def _recover_projects() -> list[str]:
    """Add back to Hermes's projects each UQAC project that has a board but no entry. Returns their names."""
    global _last_recover
    if time.monotonic() - _last_recover < _RECOVER_EVERY_S:
        return []
    _last_recover = time.monotonic()
    try:
        from hermes_cli import projects_db as pdb
        from hermes_cli.sqlite_util import write_txn
    except Exception:
        return []
    added = []
    try:
        # Back into the uqac agent's projects (where /uqac newProject puts them), never a copy in another agent.
        db, view = _project_lists()[0]
        with pdb.connect_closing(db_path=db, **view) as conn:
            for folder in sorted(_board_project_folders()):
                root = Path(folder)
                agents_md = root / "AGENTS.md"
                if not agents_md.is_file() or _known_folder(folder):
                    continue
                text = agents_md.read_text(encoding="utf-8", errors="replace")
                if not re.search(r"Type\s*:\s*UQAC", text):
                    continue
                title = re.search(r"^#\s+(.+?)\s*$", text, re.MULTILINE)
                name = title.group(1) if title else root.name
                pid = pdb.create_project(conn, name=name, primary_path=folder,
                                         description="Projet UQAC (processus LGGRI)", **view)
                try:  # the agent the project belongs to (a table older Hermes versions lack)
                    with write_txn(conn):
                        conn.execute("INSERT OR IGNORE INTO project_agents (project_id, profile, added_at) "
                                     "VALUES (?, ?, ?)", (pid, view.get("profile", "uqac"), int(time.time())))
                except sqlite3.Error:
                    pass
                _warn(f"Le projet « {name} » ({folder}) manquait dans les projets de Hermes ; il a été remis")
                added.append(name)
    except Exception as exc:  # the page still lists what Hermes has
        _last_recover = 0.0  # checked again at the next refresh: the warning stays while the error does
        _warn("La recherche des projets perdus par Hermes a échoué", exc)
    return added


def _project_root(proj: dict[str, Any]) -> Path | None:
    raw = proj.get("primary_path")
    if not raw:
        folders = proj.get("folders") or []
        if folders:
            raw = folders[0].get("path")
    if not raw:
        return None
    p = Path(raw)
    return p if p.exists() and p.is_dir() else None


def _safe_rel_path(root: Path, rel: str) -> Path | None:
    try:
        target = (root / rel).resolve()
        root_res = root.resolve()
        target.relative_to(root_res)
        return target
    except Exception:
        return None


def _is_uqac(proj: dict[str, Any]) -> bool:
    """True when the project's AGENTS.md header carries « Type : UQAC »."""
    root = _project_root(proj)
    made_here = str(proj.get("description") or "").startswith("Projet UQAC") and not proj.get("archived")
    if root is None:
        if made_here:
            _warn(f"Le dossier du projet « {proj.get('name')} » est introuvable : {proj.get('primary_path')}. S'il a été "
                  "déplacé, remettez-le ; s'il a été supprimé, retirez ce projet dans Hermes")
        return False
    if made_here and not (root / "AGENTS.md").is_file():
        _warn(f"Le projet « {proj.get('name')} » n'est pas affiché : son fichier AGENTS.md manque dans {root}")
        return False
    return bool(re.search(r"Type\s*:\s*UQAC", _read_text(root / "AGENTS.md")))


def _cq_find_files(root: Path) -> list[Path]:
    """Latest version of each Cadrage questions file under root (depth <= 6, at most 5000 entries)."""
    best: dict[tuple[str, str], tuple[tuple[int, ...], Path]] = {}
    seen = 0
    stack = [(root, 0)]
    while stack and seen < 5000:
        d, depth = stack.pop()
        try:
            entries = list(d.iterdir())
        except OSError as exc:
            _warn(f"Dossier illisible : {d}", exc)
            continue
        for p in entries:
            seen += 1
            if p.is_dir():
                if p.name not in _Q_SKIP_DIRS and not p.name.startswith(".") and depth < 6:
                    stack.append((p, depth + 1))
                continue
            m = _Q_FILE_RE.match(p.name)
            if not m:
                continue
            ver = tuple(int(x) for x in m.group("ver").split("."))
            key = (str(p.parent), m.group("base"))
            if key not in best or ver > best[key][0]:
                best[key] = (ver, p)
    return sorted((v[1] for v in best.values()), key=lambda p: str(p).lower())


def _cq_parse(text: str) -> dict[str, Any]:
    """Parse a Cadrage questions file, in either format:
    - grill-me rounds: « ❓ Qn — question », then « ➡️ Recommandation : … » (a free-text recommendation);
    - earlier rounds: « **Qn. …** » with lettered choices (A–D) and « ➡️ Recommandation : B ».
    Each question keeps its section (fixed point) from the « ## » heading above it."""
    title = ""
    section = ""
    questions: list[dict[str, Any]] = []
    cur: dict[str, Any] | None = None
    for raw in text.splitlines():
        line = raw.strip()
        if line.startswith("# ") and not title:
            title = line[2:].strip()
            continue
        if line.startswith("## "):
            section = line[3:].strip()
            cur = None
            continue
        m = _Q_HEAD_RE.match(line) or _Q_GRILL_RE.match(line)
        if m:
            cur = {
                "id": f"Q{m.group('num')}",
                "section": section,
                "text": m.group("text").strip(),
                "note": (m.groupdict().get("note") or "").strip(),
                "choices": [],
                "recommended": None,
                "recommendation": "",
            }
            questions.append(cur)
            continue
        if cur is None:
            continue
        m = _Q_CHOICE_RE.match(line)
        if m:
            cur["choices"].append({"letter": m.group("letter"), "label": m.group("label").strip()})
            continue
        m = _Q_REC_RE.search(line)
        if m:
            text = m.group("text").strip()
            cur["recommendation"] = text
            letter = re.match(r"([A-D])\b", text)
            if letter and cur["choices"]:
                cur["recommended"] = letter.group(1)
    return {"title": title, "questions": questions}


def _cq_answers_target(root: Path, qfile: Path) -> tuple[Path, str]:
    """(answers folder, file name pattern without the date) for a Cadrage questions file."""
    base = _Q_FILE_RE.match(qfile.name).group("base")
    anc = qfile.parent
    root_res = root.resolve()
    while True:
        if (anc / "0Commun").is_dir():
            return anc / "0Commun" / "correspondance", "ReponsesCadrage.md"
        if anc.resolve() == root_res or anc.parent == anc:
            break
        anc = anc.parent
    return qfile.parent, f"{base}Reponses.md"


def _cq_cell(s: str) -> str:
    return " ".join(str(s).split()).replace("|", "\\|")


def _cq_read_answers(folder: Path, suffix: str, base: str) -> dict[str, dict[str, str]]:
    """Latest saved answer per question number, for one questions file."""
    out: dict[str, dict[str, str]] = {}
    if not folder.is_dir():
        return out
    for p in sorted(folder.glob(f"*{suffix}")):
        for line in _read_text(p).splitlines():
            if not _Q_ROW_RE.match(line):
                continue
            cells = [c.strip() for c in re.split(r"(?<!\\)\|", line.strip().strip("|"))]
            if len(cells) < 6 or cells[5] != base:
                continue
            out[cells[0]] = {"answer": cells[3].replace("\\|", "|"), "date": cells[4], "file": p.name}
    return out


def _cq_clarity(parsed: dict[str, Any], answers: dict[str, dict[str, str]]) -> dict[str, Any]:
    """Clarity report over the fixed points: a point is clear when every question of its
    section has an answer; open otherwise. The judgement stays with the agent."""
    by_section: dict[str, list[str]] = {}
    for q in parsed["questions"]:
        by_section.setdefault(q["section"] or "Sans section", []).append(q["id"])
    report: dict[str, Any] = {}
    for sec, ids in by_section.items():
        answered = [i for i in ids if i in answers]
        report[sec] = {
            "questions": ids,
            "answered": answered,
            "open": [i for i in ids if i not in answers],
            "status": "clair" if ids and len(answered) == len(ids) else "ouvert",
        }
    return {"points": report, "total_questions": len(parsed["questions"]),
            "answered": sum(1 for q in parsed["questions"] if q["id"] in answers)}


def _deliverables() -> list[tuple[int, str, str, str]]:
    """(phase, code, kind, label) of every Word deliverable, the furthest first (uqac_agent.DELIVERABLES)."""
    return [(d.phase, d.code, d.kind, d.label) for d in reversed(_uqac_agent().DELIVERABLES)]


_HOME_CACHE: dict[str, tuple[tuple, dict[str, Any]]] = {}


def _phase_boards(root: Path, current: int) -> dict[int, list[dict[str, Any]]]:
    """The cards of each phase that has a board, up to the current phase (never creates a board)."""
    ua = _uqac_agent()
    name = ua._project_name(root)
    boards: dict[int, list[dict[str, Any]]] = {}
    for number in range(1, max(current, 1) + 1):
        cards = _board_cards(ua._board_slug_for(name, number))
        if cards is not None:
            boards[number] = cards
    return boards


def _home_key(root: Path, current: int) -> tuple:
    """What the home card of a project depends on: AGENTS.md, the phase folders and their boards (mtimes)."""
    ua = _uqac_agent()
    paths = [root / "AGENTS.md"]
    for folder in ua.PHASE_FOLDERS:
        paths += [root / folder, root / folder / "userreference", root / folder / "userfileinput"]
    try:
        from hermes_constants import get_default_hermes_root
        boards = Path(get_default_hermes_root()) / "kanban" / "boards"
        name = ua._project_name(root)
        for number in range(1, len(ua.PHASE_FOLDERS) + 1):
            db = boards / ua._board_slug_for(name, number) / "kanban.db"
            paths += [db, db.with_name("kanban.db-wal")]
    except Exception:
        pass
    stamps = []
    for path in paths:
        try:
            stamps.append(path.stat().st_mtime_ns)
        except OSError:
            stamps.append(0)
    return (current, tuple(stamps))


def _home_card(root: Path) -> dict[str, Any]:
    """What a project's card on the home shows: its current phase and steps, what waits, its latest deliverable,
    its last activity. Cached until a file, folder or board of the project changes."""
    ua = _uqac_agent()
    current = _current_phase(root) or 1
    key = _home_key(root, current)
    cached = _HOME_CACHE.get(str(root))
    if cached and cached[0] == key:
        return cached[1]
    log.debug("uqac: home card of %s rebuilt", root)
    with ua.collecting() as found:
        card = _make_home_card(root, current)
    if not found:  # with an error, it is made again at each refresh, so the page keeps telling it
        # Reading a board writes to its WAL: the key is taken again after the reads, so the next call matches it.
        _HOME_CACHE[str(root)] = (_home_key(root, current), card)
    return card


def _make_home_card(root: Path, current: int) -> dict[str, Any]:
    ua = _uqac_agent()
    boards = _phase_boards(root, current)
    cards = boards.get(current)
    waiting = next((c for c in cards or [] if c.get("status") == "blocked"), None)
    deliverable = None
    for phase, prefix, kind, label in _deliverables():
        latest = _latest_fiche(root, phase, prefix)
        if latest is not None:
            m = re.search(r"_V(\d+)\.docx$", latest.name, re.I)
            deliverable = {"kind": kind, "label": label, "version": f"V{m.group(1)}" if m else "", "file": latest.name}
            break
    timeline = _timeline(root, boards)
    last = timeline[0]["ts"] if timeline else None
    if last is None:
        try:
            last = (root / "AGENTS.md").stat().st_mtime
        except OSError:
            last = None
    planned = len(ua._phase_cards(current))
    unknown, due = _home_document(root)
    requests = [r for r in _page_requests(root) if r["open"]]
    # What the page's banner shows too (« nextAction » of plugin.js): what waits, else the current step.
    step = waiting or next((c for c in cards or [] if c.get("current")), None) or next(
        (c for c in cards or [] if c.get("status") == "ready"), None)
    return {
        "phase_name": ua._phase_name(current),
        "steps_done": sum(1 for c in cards or [] if c.get("status") == "done"),
        "steps_total": len(cards) if cards else planned,
        "waiting": waiting is not None,
        "waiting_step": waiting.get("title") if waiting else None,
        "next_step": step.get("title") if step else None,
        # its document is to be read and approved, and the user has not decided yet
        "approve": bool(step and _approves(root, current, step.get("key") or "")
                        and not any(r["phase"] == current for r in requests)),
        "deliverable": deliverable,
        "last_activity": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(last)) if last else None,
        "last_activity_ts": last,
        "missing": unknown,
        "deadline": due,
        "phase_spans": _phase_spans(timeline),
        "requests": len(requests),
        "done": current == len(ua.PHASE_FOLDERS) and bool(cards) and all(c.get("status") == "done" for c in cards),
    }


def _home_document(root: Path) -> tuple[int, str]:
    """How much the project's latest deliverable still leaves « À préciser », and the last date of the milestones, from
    the furthest deliverable that has some."""
    unknown = None
    for phase, prefix, _kind, _label in _deliverables():
        latest = _latest_fiche(root, phase, prefix)
        if latest is not None:
            found = _document(latest)
            unknown = len(found["missing"]) if unknown is None else unknown
            if found["deadline"]:
                return unknown, found["deadline"]
    return unknown or 0, ""


def _approves(root: Path, phase: int, key: str) -> str:
    """The deliverable a step approves (its kind), when it is written; else ""."""
    ua = _uqac_agent()
    step = ua.step_key(key) if phase == ua.EXECUTION else key
    # a revision repeats the approval: « approbation-v2 »
    return next((d.kind for d in ua.DELIVERABLES if d.phase == phase and d.step and (step == d.step or step.startswith(d.step + "-"))
                 and _latest_fiche(root, phase, d.code) is not None), "")


def _phase_spans(timeline: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """When each phase was worked on: its first and last event, for the home's « Portefeuille »."""
    spans: dict[int, list[float]] = {}
    for event in timeline:
        span = spans.setdefault(event["phase"], [event["ts"], event["ts"]])
        span[0], span[1] = min(span[0], event["ts"]), max(span[1], event["ts"])
    return [{"phase": phase, "start": a, "end": b} for phase, (a, b) in sorted(spans.items())]


@router.get("/projects")
@_reports_warnings
def list_uqac_projects():
    """The UQAC projects for the page's home: id, name, folder, current phase, and what its card shows
    (``_home_card``: phase name, steps done / total, waiting step, latest deliverable, last activity, done)."""
    _recover_projects()
    projects = _list_projects()
    out: list[dict[str, Any]] = []
    for proj in projects:
        if not _is_uqac(proj):
            continue
        root = _project_root(proj)
        summary: dict[str, Any] = {"id": proj.get("id"), "slug": proj.get("slug"), "name": proj.get("name"),
                                   "folder": str(root) if root else None,
                                   "phase": _current_phase(root) if root else 0}
        if root:
            try:
                summary.update(_home_card(root))
            except Exception as exc:  # a broken project still lists, with its name and folder
                _warn(f"La carte du projet « {proj.get('name')} » est incomplète", exc)
            files = _cq_find_files(root)
            summary["questions_files"] = [
                {"path": str(f.relative_to(root.resolve())).replace("\\", "/"),
                 "version": _Q_FILE_RE.match(f.name).group("ver")}
                for f in files
            ]
            if files:
                latest = files[-1]
                parsed = _cq_parse(_read_text(latest))
                folder, suffix = _cq_answers_target(root, latest)
                base = _Q_FILE_RE.match(latest.name).group("base")
                answers = _cq_read_answers(folder, suffix, base)
                summary["questions"] = len(parsed["questions"])
                summary["answered"] = _cq_clarity(parsed, answers)["answered"]
        out.append(summary)
    return {"projects": out}


# --- LGGRI phases: the UQAC page's tabs ------------------------------------------------------------

def _uqac_agent():
    """The plugin's uqac_agent module (phase names, cards and board slugs live there)."""
    import importlib.util
    import sys
    name = "uqac_project_management_agent"
    if name not in sys.modules:
        spec = importlib.util.spec_from_file_location(name, Path(__file__).resolve().parent.parent / "uqac_agent.py")
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
    return sys.modules[name]


def _current_phase(root: Path) -> int:
    text = _read_text(root / "AGENTS.md")
    m = re.search(r"(?m)^Phase courante\s*:\s*(\d+)", text)
    return int(m.group(1)) if m else 0


def _board_cards(slug: str) -> list[dict[str, Any]] | None:
    """The cards of a kanban board, or None when the board does not exist (never creates one)."""
    try:
        from hermes_constants import get_default_hermes_root
        from hermes_cli import kanban_db as kdb
        from hermes_cli import kanban_db_connect as kdbc
    except Exception:
        return None
    if not (Path(get_default_hermes_root()) / "kanban" / "boards" / slug / "kanban.db").is_file():
        return None
    try:  # the steps in process order (uqac_kanban: the cards are chained), the current one marked
        import importlib.util, sys
        name = "uqac_project_management_kanban"
        if name not in sys.modules:
            spec = importlib.util.spec_from_file_location(name, Path(__file__).resolve().parent.parent / "uqac_kanban.py")
            module = importlib.util.module_from_spec(spec)
            sys.modules[name] = module
            spec.loader.exec_module(module)
        cards = sys.modules[name].board(slug)
    except Exception as exc:
        _warn(f"L'ordre des étapes du tableau « {slug} » est illisible", exc)
        try:
            with kdbc.connect_closing(board=slug) as conn:
                tasks = kdb.list_tasks(conn, limit=500, order_by="created")
        except Exception as exc:
            _warn(f"Tableau kanban illisible : {slug}", exc)
            return None
        return [{"id": t.id, "title": t.title, "status": t.status} for t in tasks]
    return [{"id": c["id"], "title": c["title"], "status": c["status"], "key": c["key"],
             "current": bool(c.get("current")), "result": c.get("result") or "",
             "comments": c.get("comments") or [], "completed_at": c.get("completed_at")} for c in cards]


def _merge_old_cards(cards: list[dict[str, Any]] | None, steps: list[dict[str, Any]]) -> list[dict[str, Any]] | None:
    """Show a board not yet moved to agents/phases.yaml's steps as it will be: old cards merged into one step
    (uqac_kanban.MERGED_CARDS, e.g. « nom-dossier » and « documents » → « initialisation ») become that step, with
    its title, done when all of them are done. The agent merges the board itself when it resumes the project."""
    if not cards:
        return cards
    import sys
    merged = getattr(sys.modules.get("uqac_project_management_kanban"), "MERGED_CARDS", {}) or {}
    titles = {s["key"]: s.get("title") or s["key"] for s in steps}
    keys = {c.get("key") for c in cards}
    for new, olds in merged.items():
        present = [c for c in cards if c.get("key") in olds]
        if new not in titles or new in keys or not present:
            continue
        undone = [c for c in present if c.get("status") != "done"]
        step = {**(undone[0] if undone else present[-1]), "key": new, "title": titles[new],
                "status": undone[0]["status"] if undone else "done",
                "current": any(c.get("current") for c in present),
                "result": " ".join(c.get("result") or "" for c in present).strip(),
                "comments": [m for c in present for m in (c.get("comments") or [])]}
        at = cards.index(present[0])
        cards = [c for c in cards if c not in present]
        cards.insert(at, step)
    return cards


@router.get("/workspace/{project_id}/phases")
@_reports_warnings
def get_phases(project_id: str):
    """The six LGGRI phases of a UQAC project: name, status (done, current, upcoming) and kanban cards.
    Each phase is a tab of the UQAC page; more can be added to it later."""
    proj = _get_project(project_id)
    if not proj:
        return JSONResponse({"error": {"code": "not_found", "message": "Project not found"}}, status_code=404)
    root = _project_root(proj)
    if not root or not _is_uqac(proj):
        return JSONResponse({"error": {"code": "not_uqac", "message": "Not a UQAC project"}}, status_code=400)
    ua = _uqac_agent()
    current = _current_phase(root)
    name = ua._project_name(root)
    state = ua.read_state(root)  # the « ## Reprise » note of AGENTS.md: where the user stopped
    agents_md = _read_text(root / "AGENTS.md")
    if (state.get("pending") or "").strip(" -.").lower() == "aucune":  # what save_state writes when nothing waits
        state = {k: v for k, v in state.items() if k != "pending"}
    phases = []
    for number, folder in enumerate(ua.PHASE_FOLDERS, 1):
        slug = ua._board_slug_for(name, number)
        cards = _board_cards(slug)
        if cards == [] and number > current:  # emptied by « Recommencer » on an earlier phase: not started
            cards = None
        cards = _merge_old_cards(cards, ua._phase_cards(number))
        inputs = {c["key"]: c.get("inputs") or [] for c in ua._phase_cards(number)}
        goals = {c["key"]: c.get("goal") or "" for c in ua._phase_cards(number)}
        questions = {c["key"]: c.get("questions") or [] for c in ua._phase_cards(number)}
        for old_key, new_keys in _old_card_keys().items():  # a board not yet moved to agents/phases.yaml's steps
            for spec in (inputs, questions):
                if old_key not in spec and any(k in spec for k in new_keys):
                    spec[old_key] = list(dict.fromkeys(g for k in new_keys for g in spec.get(k, [])))
        for index, card in enumerate(cards or [], 1):
            card["number"] = index
            step = ua.step_key(card.get("key") or "")  # « rapport-2 », of milestone 2, is « rapport »
            card["goal"] = goals.get(step, "")
            card["approves"] = _approves(root, number, card.get("key") or "")
            # a step's spoken and written summaries exist from step_summary on, before the user accepts the step
            audio = card.get("key") and card.get("status") != "todo" and _step_audio(root, folder, index, card["key"])
            card["audio"] = bool(audio)
            card["audio_file"] = audio.name if audio else None
            card["summary_file"] = _step_summary(root, folder, index, card.get("key") or "")
            card["inputs"] = _step_inputs(root, folder, inputs.get(step, []))
            card["questions"] = _step_questions(root, folder, questions.get(step, []), index)
        finished = (number == current == len(ua.PHASE_FOLDERS) and bool(cards)  # no later phase to start: it ends here
                    and all(c.get("status") == "done" for c in cards))
        phases.append({
            "number": number,
            "folder": folder,
            "name": ua._phase_name(number),
            "goal": ua._phase_goal(number),
            "status": "done" if number < current or finished else "current" if number == current else "upcoming",
            # the whole phase told aloud and written (uqac_agent.phase_summary)
            "audio": _step_audio(root, folder, 0, ua.PHASE_SUMMARY) is not None,
            "summary_file": _step_summary(root, folder, 0, ua.PHASE_SUMMARY),
            "board": slug,
            "board_exists": cards is not None,
            "cards": cards or [],
            "deliverables": [{"kind": d.kind, "label": d.label} for d in ua.DELIVERABLES if d.phase == number],
            "planned_cards": [c["title"] for c in ua._phase_cards(number)],
            "resume": state if number == current and state else None,
            "notebook": _phase_notebook(agents_md, number),
            "web_refs": _web_refs(root, folder, ua.PHASE_CODES[number - 1]),
            "video": _phase_video(root, number, cards),
        })
    fiche, dossier, affaires = _latest_fiche(root), _latest_dossier(root), _latest_affaires(root)
    summary = _summary(root, fiche, dossier, affaires)
    over = {p["number"] for p in phases if p["status"] == "done"}
    for d in summary["deliverables"]:  # the document stays « Brouillon »: its official approval is made in the STI's system
        item = ua.deliverable(d["kind"])
        path = root / ua.PHASE_FOLDERS[d["phase"] - 1] / d["file"]
        if item.step and (d["phase"] in over or _approved(phases[d["phase"] - 1]["cards"], d["kind"], path)):
            d["statut"] = "Approuvée par vous" if d["kind"] in ("fiche", "charte", "architecture") else "Approuvé par vous"
    return {"project": {"id": proj.get("id"), "name": name, "folder": str(root),
                        "goal": ua.project_goal(root) or summary["identity"].get("titre", ""),
                        "fiche": fiche.name if fiche else None, "dossier": dossier.name if dossier else None,
                        "affaires": affaires.name if affaires else None},
            "current": current, "phases": phases,
            "summary": {**summary,
                        "missing": _missing_counts(root), "requests": [_request_view(r) for r in _page_requests(root)],
                        "timeline": _timeline(root, {p["number"]: p["cards"] for p in phases if p["board_exists"]}),
                        "audio": _audio_list(root, phases)}}


# --- A card of a phase board, as Hermes's Kanban page works it (detail, status, description, comments) ------------
# The page may only call this plugin's own routes, so these hand each request to Hermes's own kanban routes
# (plugins/kanban/dashboard/plugin_api.py), called in this process: same rules, same events, same refusals.

_KANBAN_API: Any = None


def _hermes_kanban():
    """Hermes's kanban routes module, loaded once from Hermes's install (it imports only Hermes modules)."""
    global _KANBAN_API
    if _KANBAN_API is None:
        import importlib.util
        import sys
        import hermes_cli
        path = Path(hermes_cli.__file__).resolve().parent.parent / "plugins" / "kanban" / "dashboard" / "plugin_api.py"
        loaded = next((m for m in list(sys.modules.values())
                       if getattr(m, "__file__", None) and Path(m.__file__).resolve() == path), None)
        if loaded is None:
            spec = importlib.util.spec_from_file_location("uqac_project_management_hermes_kanban", path)
            loaded = importlib.util.module_from_spec(spec)
            sys.modules[spec.name] = loaded
            spec.loader.exec_module(loaded)
        _KANBAN_API = loaded
    return _KANBAN_API


def _card_board(project_id: str, phase: Any) -> tuple[str | None, JSONResponse | None]:
    """The kanban board of a phase of this UQAC project (never another board)."""
    root, refusal = _uqac_project_root(project_id)
    if refusal:
        return None, refusal
    try:
        number = int(phase)
    except (TypeError, ValueError):
        number = 0
    ua = _uqac_agent()
    if not 1 <= number <= len(ua.PHASE_FOLDERS):
        return None, JSONResponse({"error": {"code": "bad_phase", "message": "Phase inconnue."}}, status_code=400)
    return ua._board_slug_for(ua._project_name(root), number), None


def _kanban_call(fn):
    """Run one of Hermes's kanban routes; its HTTPException becomes this page's error shape, in French when known."""
    try:
        return fn(_hermes_kanban())
    except Exception as exc:  # noqa: BLE001 — every refusal goes back to the page
        status = getattr(exc, "status_code", 500)
        detail = getattr(exc, "detail", None) or str(exc)
        if not isinstance(detail, str):
            detail = json.dumps(detail, ensure_ascii=False)
        if status == 409 and "parent" in detail:
            detail = f"Refusé par Hermes : une étape précédente n'est pas terminée. ({detail})"
        elif status == 404:
            detail = "Cette carte n'existe plus sur le tableau."
        if status >= 500:
            log.warning("uqac card: Hermes kanban call failed", exc_info=True)
        return JSONResponse({"error": {"code": "kanban", "message": detail}}, status_code=status)


@router.get("/workspace/{project_id}/card")
def get_card(project_id: str, phase: int = Query(0), task: str = Query("")):
    """One card in full, as Hermes's Kanban drawer shows it: task, comments, events, links (with titles)."""
    slug, refusal = _card_board(project_id, phase)
    if refusal:
        return refusal
    return _kanban_call(lambda k: k.get_task(task, board=slug, run_state_type=None, run_state_name=None))


@router.post("/workspace/{project_id}/card")
def update_card(project_id: str, body: dict = Body(...)):
    """Change a card as Hermes's Kanban page does: its status (drag and drop, status menu), title or description."""
    slug, refusal = _card_board(project_id, body.get("phase"))
    if refusal:
        return refusal
    fields = {f: body[f] for f in ("status", "title", "body", "result") if isinstance(body.get(f), str)}
    if fields.get("status") == "done" and not (fields.get("result") or "").strip():
        # Hermes refuses a done card without a result (« no result or summary evidence »): say who closed it
        fields["result"] = "Étape marquée terminée à la main dans la page UQAC Projets."
    if not fields:
        return JSONResponse({"error": {"code": "empty", "message": "Rien à changer."}}, status_code=400)
    task = str(body.get("task") or "")
    return _kanban_call(lambda k: k.update_task(task, k.UpdateTaskBody(**fields), board=slug))


@router.post("/workspace/{project_id}/card/comment")
def comment_card(project_id: str, request: Request, body: dict = Body(...)):
    """A comment on a card (author « desktop », as on Hermes's Kanban page); the agent reads it on resume."""
    slug, refusal = _card_board(project_id, body.get("phase"))
    if refusal:
        return refusal
    text, task = str(body.get("body") or ""), str(body.get("task") or "")

    def add(k):  # Hermes 1.1 reads the signed-in user, if any, from the request
        more = {"request": request} if "request" in inspect.signature(k.add_comment).parameters else {}
        return k.add_comment(task, k.CommentBody(body=text, author="desktop"), board=slug, **more)
    return _kanban_call(add)


@router.post("/workspace/{project_id}/card/delete")
def delete_card(project_id: str, body: dict = Body(...)):
    """Delete a card, as Hermes's Kanban page does (the page asks first)."""
    slug, refusal = _card_board(project_id, body.get("phase"))
    if refusal:
        return refusal
    task = str(body.get("task") or "")
    return _kanban_call(lambda k: k.delete_task(task, board=slug))


# --- « 0 · Installation » : this Hermes, its agents and their plugins; the UQAC plugin update -----------

_SETUP_JOB: dict[str, Any] = {"kind": None, "running": False, "steps": [], "result": "", "started": None,
                              "finished": None, "updated": False}
_SETUP_CHECKS: dict[str, dict[str, dict[str, Any]]] = {}  # agent -> plugin -> check-updates entry (last « Vérifier »)
_SETUP_LOCK = __import__("threading").Lock()
_DESKTOP_VERSION: list[str | None] = []  # cached: Get-AppxPackage takes a second


def _iso(epoch: float | int | None) -> str | None:
    if not epoch:
        return None
    from datetime import datetime, timezone
    return datetime.fromtimestamp(float(epoch), tz=timezone.utc).isoformat()


def _hermes_version() -> dict[str, Any]:
    info: dict[str, Any] = {"version": None, "release_date": None, "commit": None, "commit_date": None,
                            "source": None, "distribution": None}
    try:
        import hermes_cli
        info["release_date"] = getattr(hermes_cli, "__release_date__", None)
    except Exception:
        pass
    try:
        from hermes_cli.version_info import get_version_info
        v = get_version_info()
        info.update(version=v.display_version, commit=(v.commit or "")[:7] or None, commit_date=_iso(v.commit_date),
                    source=v.source, distribution=v.distribution)
    except Exception:
        log.debug("setup: no Hermes version info", exc_info=True)
    return info


def _desktop_version() -> str | None:
    if _DESKTOP_VERSION:
        return _DESKTOP_VERSION[0]
    version = None
    if os.name == "nt":
        import subprocess
        try:
            out = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command",
                                  "(Get-AppxPackage NousResearchInc.HermesAgent | Select-Object -First 1).Version"],
                                 capture_output=True, text=True, timeout=30, stdin=subprocess.DEVNULL).stdout.strip()
            version = out or None
        except Exception:
            pass
    _DESKTOP_VERSION.append(version)
    return version


def _git_updated(folder: Path) -> tuple[str | None, str | None]:
    """(source URL, date the checkout last changed) of a plugin installed from git; reads .git only."""
    git = folder / ".git"
    if not git.is_dir():
        return None, None
    url = None
    try:
        m = re.search(r'\[remote "origin"\][^\[]*?url\s*=\s*(\S+)', (git / "config").read_text(encoding="utf-8", errors="replace"))
        url = m.group(1) if m else None
    except OSError:
        pass
    when = None
    try:
        last = (git / "logs" / "HEAD").read_text(encoding="utf-8", errors="replace").strip().splitlines()[-1]
        m = re.search(r">\s+(\d{9,})\s+[+-]\d{4}\t", last)  # « <old> <new> <who> <epoch> <tz>\t<what> »
        when = _iso(int(m.group(1))) if m else None
    except (OSError, IndexError):
        pass
    if when is None:
        try:
            when = _iso((git / "HEAD").stat().st_mtime)
        except OSError:
            pass
    return url, when


def _update_checks(home: Path) -> tuple[dict[str, dict[str, Any]], str | None]:
    """Hermes's last plugin update check for the agent at *home*: entries by plugin name, and when it ran."""
    folder = home / "plugin-update-checks"
    entries: dict[str, dict[str, Any]] = {}
    try:
        for e in json.loads((folder / "results.json").read_text(encoding="utf-8")):
            if isinstance(e, dict) and e.get("name"):
                entries[str(e["name"])] = e
    except FileNotFoundError:
        pass
    except (OSError, ValueError, TypeError) as exc:
        _warn("Dernière vérification des mises à jour illisible", exc)
    try:
        ran = _iso(int((folder / "last-run").read_text(encoding="utf-8").strip()))
    except (OSError, ValueError):
        ran = None
    return entries, ran


def _git_head(folder: Path) -> str:
    """The commit a plugin installed from git is at, from its last move in .git/logs; "" when unknown."""
    try:
        last = (folder / ".git" / "logs" / "HEAD").read_text(encoding="utf-8", errors="replace").strip().splitlines()[-1]
        return last.split()[1]
    except (OSError, IndexError):
        return ""


def _agent_plugins(ua, home: Path, checks: dict[str, dict[str, Any]], fresh: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    cfg = ua._read_yaml(home / "config.yaml").get("plugins") or {}
    enabled = set(cfg.get("enabled") or []) if isinstance(cfg, dict) else set()
    plugins = []
    folder = home / "plugins"
    for d in sorted(folder.iterdir() if folder.is_dir() else [], key=lambda p: p.name.lower()):
        manifest = d / "plugin.yaml"
        if not d.is_dir() or not manifest.is_file():
            continue
        meta = ua._read_yaml(manifest)
        catalog: dict[str, Any] = {}
        try:
            catalog = json.loads((d / ".hermes-catalog.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            pass
        url, git_when = _git_updated(d)
        check = fresh.get(d.name) or checks.get(d.name) or {}
        current, latest = str(check.get("current") or catalog.get("sha") or ""), str(check.get("latest") or "")
        head = "" if catalog else _git_head(d)
        if check and head and current and not head.startswith(current):  # updated since Hermes's last check
            current, check = head, {**check, "update_available": False} if latest and head.startswith(latest) else {}
        plugins.append({
            "name": d.name,
            "label": meta.get("label") or meta.get("display_name") or meta.get("name") or d.name,
            "version": str(meta.get("version") or "") or None,
            "enabled": d.name in enabled,
            "source": catalog.get("repo") or url or (check.get("checked_install") or {}).get("source"),
            "tier": catalog.get("tier"),
            "revision": current[:7] or None,
            "latest": latest[:7] or None,
            "update_available": bool(check.get("update_available")) if check else None,
            "installed_at": catalog.get("installed_at"),
            "updated_at": git_when or catalog.get("installed_at"),
            "uqac": d.name == ua.PLUGIN_NAME,
        })
    return plugins


def _setup_job_view() -> dict[str, Any]:
    with _SETUP_LOCK:
        return {k: (list(v) if isinstance(v, list) else v) for k, v in _SETUP_JOB.items()}


@router.get("/setup")
@_reports_warnings
def setup_info():
    """Everything « Versions et mises à jour » shows: Hermes and Hermes Desktop versions, each agent (the UQAC
    ones with their version) and its plugins (version, on or off, source, when installed or updated,
    whether an update is waiting), and the state of a running « Vérifier » or « Mettre à jour »."""
    import sys
    ua = _uqac_agent()
    bundled = {a.name: a for a in ua.bundled_agents()}
    agents = []
    for agent in ua.existing_agents():
        checks, ran = _update_checks(agent.home)
        b = bundled.get(agent.name)
        agents.append({
            "name": agent.name,
            "uqac": b is not None,
            "version": b.version if b else None,
            "shipped_version": str(ua._read_yaml(b.source / "distribution.yaml").get("version") or "") or None if b else None,
            "checked_at": ran,
            "plugins": _agent_plugins(ua, agent.home, checks, _SETUP_CHECKS.get(agent.name, {})),
        })
    for name, b in bundled.items():
        if not b.installed:
            agents.append({"name": name, "uqac": True, "version": None, "missing": True, "plugins": []})
    here = Path(__file__).resolve().parent.parent
    job = _setup_job_view()
    return {
        "issues": _setup_issues(ua, agents, job, ua._read_yaml(here / "plugin.yaml").get("requires_plugins")),
        "hermes": {**_hermes_version(), "desktop_version": _desktop_version(),
                   "python": ".".join(str(n) for n in sys.version_info[:3]), "home": str(ua._root_home())},
        "uqac": {"version": str(ua._read_yaml(here / "plugin.yaml").get("version") or "") or None,
                 "desktop_app": os.name == "nt"},
        "agents": agents,
        "job": job,
    }


def _setup_issues(ua, agents: list[dict[str, Any]], job: dict[str, Any], required: Any) -> list[str]:
    """What the user should do about the installation, for the home's alert: only what UQAC projects need. Another
    plugin turned off or waiting for an update is the user's business: the installation's tables show it."""
    needed = [str(r.get("id") if isinstance(r, dict) else r) for r in required or []]
    issues = []
    for agent in (a for a in agents if a["uqac"]):
        if agent.get("missing"):
            issues.append(f"L'agent « {agent['name']} » n'est pas installé : tapez /uqac init dans une conversation.")
            continue
        plugins = {p["name"]: p for p in agent["plugins"]}
        for name in (ua.PLUGIN_NAME, *needed):
            if name not in plugins:
                issues.append(f"Le plugin « {name} » manque à l'agent « {agent['name']} » : tapez /uqac init dans une conversation.")
            elif not plugins[name]["enabled"]:
                issues.append(f"Le plugin « {plugins[name]['label']} » est désactivé dans l'agent « {agent['name']} » : "
                              "activez-le dans Hermes (Plugins), ou tapez /uqac init.")
    if job.get("updated") and not job.get("running"):
        issues.append("Le plugin UQAC a été mis à jour : redémarrez Hermes Desktop pour charger la nouvelle version.")
    elif any(p["uqac"] and p["update_available"] for a in agents for p in a["plugins"]):
        issues.append("Une nouvelle version du plugin UQAC est disponible.")
    return issues


class _JobProgress:
    """Receives uqac_agent's _step/_report lines while a setup job runs."""
    def step(self, text: str) -> None:
        with _SETUP_LOCK:
            _SETUP_JOB["steps"].append(text)

    def finished(self, result: str) -> None:
        self.step(result)

    def close(self, head: str | None = None) -> None:
        pass


def _start_job(kind: str, work) -> dict[str, Any]:
    import threading
    with _SETUP_LOCK:
        if _SETUP_JOB["running"]:
            return {"error": {"code": "busy", "message": "Une vérification ou une mise à jour est déjà en cours."}}
        _SETUP_JOB.update(kind=kind, running=True, steps=[], result="", started=time.time(), finished=None, updated=False)

    def run() -> None:
        ua = _uqac_agent()
        token = ua._PROGRESS.set(_JobProgress())
        result, updated = "", False
        try:
            with ua.collecting() as found:
                result, updated = work(ua)
            result = ua.with_warnings(result, found)
        except Exception as exc:
            log.warning("setup %s failed", kind, exc_info=True)
            result = f"✗ Échec : {exc}"
        finally:
            ua._PROGRESS.reset(token)
            with _SETUP_LOCK:
                _SETUP_JOB.update(running=False, result=result, finished=time.time(), updated=updated)

    threading.Thread(target=run, name=f"uqac-setup-{kind}", daemon=True).start()
    return {"ok": True, "job": _setup_job_view()}


def _check_all(ua) -> tuple[str, bool]:
    """« Vérifier les mises à jour » : Hermes's plugin update check, in every agent."""
    lines = []
    for agent in ua.existing_agents():
        ua._step(f"Recherche de mises à jour des plugins de {agent.label}…")
        code, out = ua._run_hermes(["-p", agent.name, "plugins", "check-updates", "--json"], ua.CONFIG_TIMEOUT_S)
        start = out.find("[")
        try:
            entries = json.JSONDecoder().raw_decode(out[start:])[0] if code == 0 and start >= 0 else None
        except ValueError:
            entries = None
        if entries is None:
            lines.append(f"✗ {agent.label} : impossible de vérifier (vérifiez la connexion Internet).")
            continue
        _SETUP_CHECKS[agent.name] = {str(e["name"]): e for e in entries if isinstance(e, dict) and e.get("name")}
        waiting = [e["name"] for e in entries if isinstance(e, dict) and e.get("update_available")]
        lines.append(f"✓ {agent.label} : " + (f"mise à jour disponible pour {', '.join(waiting)}." if waiting
                                               else "tous les plugins sont à jour."))
    return "\n".join(lines), False


def _update_uqac(ua) -> tuple[str, bool]:
    result = ua.update_plugin()
    _SETUP_CHECKS.clear()  # the versions changed: show Hermes's own check again until the next « Vérifier »
    return result, ua._UPDATE_RESTART_LINE in result


@router.post("/setup/check")
def setup_check():
    return _start_job("check", _check_all)


@router.post("/setup/update")
def setup_update():
    """« Mettre à jour le plugin UQAC » : /uqac update, run here (GitHub, every agent that has the plugin,
    then the UQAC agents). The page polls GET /setup for its steps."""
    return _start_job("update", _update_uqac)


@router.post("/setup/restart")
def setup_restart():
    """« Redémarrer Hermes Desktop » (the page asks first): closes the app, restarts the background service so
    it loads the new plugin code, and opens the app again."""
    ua = _uqac_agent()
    result = ua._restart_desktop()
    if result.startswith("✗"):
        return {"error": {"code": "restart", "message": result.lstrip("✗ ")}}
    return {"ok": True, "message": result}


# --- « Tableau de bord » : the project at a glance, from its Word documents and its folders ----------------

_DOC_CACHE: dict[tuple[str, float], dict[str, Any]] = {}


def _fiche_docx():
    """The plugin's fiche_docx module (its reader also reads the dossier d'opportunité)."""
    import importlib.util
    import sys
    name = "uqac_project_management_fiche_docx"
    if name not in sys.modules:
        spec = importlib.util.spec_from_file_location(name, Path(__file__).resolve().parent.parent / "fiche_docx.py")
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
    return sys.modules[name]


def _docx_compare():
    """The plugin's docx_compare module, in a package of its own: it imports fiche_docx beside it."""
    import importlib
    import sys
    import types
    name = "uqac_project_management_documents"
    if name not in sys.modules:
        package = types.ModuleType(name)
        package.__path__ = [str(Path(__file__).resolve().parent.parent)]
        sys.modules[name] = package
    return importlib.import_module(name + ".docx_compare")


def _step_audio_module():
    """The plugin's step_audio module, with the page's own copy of uqac_agent (homes, config.yaml)."""
    import importlib.util
    import sys
    name = "uqac_project_management_step_audio"
    if name not in sys.modules:
        spec = importlib.util.spec_from_file_location(name, Path(__file__).resolve().parent.parent / "step_audio.py")
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
        module._agent_module = _uqac_agent
    return sys.modules[name]


def _phase_video_module():
    """The plugin's phase_video module, with the page's own copy of uqac_agent."""
    import importlib.util
    import sys
    name = "uqac_project_management_phase_video"
    if name not in sys.modules:
        spec = importlib.util.spec_from_file_location(name, Path(__file__).resolve().parent.parent / "phase_video.py")
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
        module._ua, module._audio = _uqac_agent, _step_audio_module
    return sys.modules[name]


def _phase_video(root: Path, number: int, cards: list[dict[str, Any]] | None) -> dict[str, Any] | None:
    """The presentation video of a finished phase; None for the others. A phase with a step reopened keeps the video it
    has (« reopened »: marked out of date, no new one can be asked for)."""
    if not cards:
        return None
    reopened = any(c.get("status") != "done" for c in cards)
    if reopened and not (root / _uqac_agent().PHASE_FOLDERS[number - 1] / "video").is_dir():
        return None
    found = {**_phase_video_module().view(root, number, cards), "reopened": reopened}
    return found if not reopened or found["file"] or found["running"] else None


@router.post("/workspace/{project_id}/phase-video")
def ask_phase_video(project_id: str, body: dict = Body(...)):
    """The video of a finished phase, from the page. « do »: « ask » (the default) keeps « Créer la vidéo » for the agent, which
    writes the text; « correct » keeps the user's « correction » of that text for it; « approve » starts the rendering of the
    text the user just read (« sha »)."""
    root, error = _uqac_project_root(project_id)
    if error:
        return error
    ua, phase = _uqac_agent(), body.get("phase")
    if not isinstance(phase, int) or isinstance(phase, bool) or not 1 <= phase <= len(ua.PHASE_FOLDERS):
        return _refuse("bad_phase", "Phase inconnue.")
    cards = _board_cards(ua._board_slug_for(ua._project_name(root), phase)) or []
    video, finished, do = _phase_video_module(), bool(cards) and all(c["status"] == "done" for c in cards), body.get("do") or "ask"
    if do not in ("ask", "correct", "approve"):
        return _refuse("bad_request", "Demande inconnue.")
    try:
        if do == "approve":
            answer = video.start(root, phase, video.APPROVE, finished=finished, sha=str(body.get("sha") or "?"))
            refused = answer.removeprefix("✗ ") if answer.startswith("✗") else ""
        else:
            refused = video.ask_from_page(root, phase, finished, str(body.get("correction") or "") if do == "correct" else None)
    except OSError as exc:
        return _refuse("not_saved", f"La demande n'a pas pu être enregistrée : {exc}", 500)
    return _refuse("no_video", refused, 409) if refused else {"ok": True}


def _comparison(path: Path) -> dict[str, Any]:
    """The version this one can be compared with (« with », "" when it is the first), and what the user wrote in its
    comparison copies."""
    dc = _docx_compare()
    old = dc.previous(path)
    notes = dc.notes(path, lambda copy, exc: _warn(dc.UNREADABLE.format(copy.name), exc))
    m = re.search(r"_V(\d+)\.docx$", old.name, re.I) if old else None
    return {"with": f"V{m.group(1)}" if m else "", "comments": sum(n["comments"] for _f, n in notes),
            "unresolved": sum(n["unresolved"] for _f, n in notes), "edits": sum(len(n["edits"]) for _f, n in notes)}


def _doc_tables(path: Path) -> dict[str, Any]:
    """A Word deliverable's tables, as rows of cells under their heading, its other lines by heading, and its count of comments.
    Read again only when the file changes; {} when Word holds it or it cannot be read."""
    try:
        key = (str(path), path.stat().st_mtime)
    except OSError:
        return {}
    if key in _DOC_CACHE:
        return _DOC_CACHE[key]
    try:
        text = _fiche_docx().read(path)
    except Exception as exc:  # Word holds it, or it is not a docx
        _warn(f"Document illisible : {path.name} (ouvert dans Word ?) ; ses chiffres manquent dans la page", exc)
        return {}
    rows: list[tuple[str, list[str]]] = []
    texts: dict[str, list[str]] = {}
    heading, comments = "", 0
    for line in text.splitlines():
        if line.startswith("#"):
            heading = line.lstrip("# ").strip()
            m = re.match(r"Commentaires \((\d+)\)", heading)
            if m:
                comments = int(m.group(1))
        elif line.startswith("|") and line.endswith("|"):
            rows.append((heading, [c.strip() for c in line.strip("|").split(" | ")]))
        elif line.strip():
            texts.setdefault(heading, []).append(line.strip())
    if len(_DOC_CACHE) > 50:
        _DOC_CACHE.clear()
    _DOC_CACHE[key] = result = {"rows": rows, "texts": texts, "comments": comments}
    return result


def _row_value(rows: list[tuple[str, list[str]]], label: str, index: int = 1) -> str:
    """The value next to the first row whose label starts with `label`; "" when none."""
    for _heading, cells in rows:
        if cells and cells[0].lower().startswith(label.lower()) and len(cells) > index:
            value = cells[index]
            return "" if value in ("À préciser", "—") else value
    return ""


def _row_in(rows: list[tuple[str, list[str]]], heading: str, label: str, index: int) -> str:
    """Like _row_value, among the rows under a heading that starts with `heading` (« 5.1. »…)."""
    return _row_value([(h, c) for h, c in rows if h.startswith(heading)], label, index)


def _history(rows: list[tuple[str, list[str]]], document: str, columns: tuple[int, int, int, int], phase: int) -> list[dict]:
    """The rows of the document's history table (version, actor, action, date), header left out, with its phase."""
    out = []
    table = [cells for heading, cells in rows if heading.startswith("Historique")]
    for cells in table[1:]:
        if len(cells) >= 4:
            v, a, t, d = (cells[i] for i in columns)
            out.append({"document": document, "version": v, "actor": a, "action": t, "date": d, "phase": phase})
    return out


def _deliverable(path: Path, phase: int, label: str, kind: str, comments: int, statut: str) -> dict:
    m = re.search(r"_V(\d+)\.docx$", path.name, re.I)
    versions = sorted(path.parent.glob(path.name.split("_")[0] + "_*_V*.docx"))
    return {"phase": phase, "label": label, "kind": kind, "file": path.name, "comparison": _comparison(path),
            "version": f"V{m.group(1)}" if m else "", "versions": len([v for v in versions if not v.name.startswith("~$")]),
            "modified": time.strftime("%Y-%m-%d %H:%M", time.localtime(path.stat().st_mtime)),
            "statut": statut, "comments": comments, "open_in_word": (path.parent / ("~$" + path.name[2:])).exists()}


def _notebook_sources(nb_id: str) -> int | None:
    """How many sources the SourceBook notebook holds, from its folder in this Hermes (any agent); None if not found."""
    try:
        from hermes_constants import get_default_hermes_root
        home = Path(get_default_hermes_root())
        for base in [home, *sorted((home / "profiles").glob("*"))]:
            sources = base / "plugin-data" / "sourcebook" / "notebooks" / nb_id / "sources"
            if sources.is_dir():
                return sum(1 for d in sources.iterdir() if d.is_dir())
    except Exception as exc:
        _warn(f"Notebook SourceBook {nb_id} illisible", exc)
    return None


def _solution_notebooks(agents_md: str) -> list[dict[str, Any]]:
    """Each proposed solution's SourceBook notebook (« Notebook SourceBook solution « <solution> » : nb_… »)."""
    return [{"solution": sol, "id": nb, "sources": _notebook_sources(nb)}
            for sol, nb in re.findall(r"(?m)^Notebook SourceBook solution « (.+?) » : (nb_[\w-]+)", agents_md)]


def _notebook(agents_md: str) -> dict[str, Any] | None:
    """The project's SourceBook notebook (« Notebook SourceBook : nb_… (« titre ») » in AGENTS.md), with its count
    of sources when its folder is found in this Hermes (any agent's SourceBook data); None when there is none."""
    m = re.search(r"(?m)^Notebook SourceBook\s*:\s*(nb_[\w-]+)\s*(?:\(« (.+?) »\))?", agents_md)
    if not m:
        return None
    return {"id": m.group(1), "title": m.group(2) or "", "sources": _notebook_sources(m.group(1))}


def _phase_notebook(agents_md: str, phase: int) -> dict[str, Any] | None:
    """The phase's own SourceBook notebook (« Notebook SourceBook phase N : nb_… (« titre ») » in AGENTS.md)."""
    m = re.search(rf"(?m)^Notebook SourceBook phase {phase}\s*:\s*(nb_[\w-]+)\s*(?:\(« (.+?) »\))?", agents_md)
    return {"id": m.group(1), "title": m.group(2) or "", "sources": _notebook_sources(m.group(1))} if m else None


def _web_refs(root: Path, folder: str, code: str) -> dict[str, Any] | None:
    """The phase's web references file (<phase>/userreference/<date>_<code>_References-web.md): its path and how
    many pages it lists."""
    found = sorted((root / folder / "userreference").glob(f"*_{code}_References-web.md"))
    if not found:
        return None
    count = len(re.findall(r"(?m)^- \[.+?\]\(https?://", _read_text(found[0])))
    return {"name": found[0].name, "path": found[0].relative_to(root).as_posix(), "count": count}


def _summary(root: Path, fiche: Path | None, dossier: Path | None, affaires: Path | None = None) -> dict[str, Any]:
    """What the « Tableau de bord » tab shows: who and what the project is (from the fiche), its deliverables
    and their latest versions, the dossier's key figures, the history of the documents, and per phase how many
    question rounds were saved and how many files the user gave."""
    ua = _uqac_agent()
    agents_md = _read_text(root / "AGENTS.md")
    created = (re.search(r"(?m)^Créé le\s*:\s*(.+)$", agents_md) or [None, ""])[1].strip()
    notebook = _notebook(agents_md)
    identity: dict[str, str] = {}
    deliverables: list[dict] = []
    history: list[dict] = []
    figures: list[list[str]] = []
    if fiche:
        doc = _doc_tables(fiche)
        rows = doc.get("rows", [])
        identity = {"numero": _row_value(rows, "Numéro"), "titre": _row_value(rows, "Titre"),
                    "promoteur": _row_value(rows, "Personne promotrice"),
                    "service": _row_value(rows, "Service de la personne promotrice"),
                    "mandataire": _row_value(rows, "Personne mandataire"), "initiateur": _row_value(rows, "Personne initiatrice")}
        deliverables.append(_deliverable(fiche, 1, "Fiche d'initiative", "fiche", doc.get("comments", 0),
                                         _row_value(rows, "Statut")))
        history += _history(rows, "Fiche d'initiative", (0, 1, 2, 3), 1)
    if dossier:
        doc = _doc_tables(dossier)
        rows = doc.get("rows", [])
        if not identity.get("titre"):
            identity["titre"] = _row_value(rows, "Projet")
        deliverables.append(_deliverable(dossier, 2, "Dossier d'opportunité", "dossier", doc.get("comments", 0),
                                         _row_value(rows, "Statut")))
        history += _history(rows, "Dossier d'opportunité", (0, 3, 1, 2), 2)
        do_figures = (("Durée globale du projet", "Durée globale"), ("Coût total prévu", "Coût total prévu"),
                      ("Phase de planification (voir 4.3)", "Budget de la planification"),
                      ("Code du projet", "Code du projet"))
        for label, name in () if affaires else do_figures:
            value = _row_value(rows, label)
            if value:
                figures.append([name, value])
    if affaires:  # the dossier d'affaires refines the DO's figures: its own replace them
        doc = _doc_tables(affaires)
        rows = doc.get("rows", [])
        if not identity.get("titre"):
            identity["titre"] = _row_value(rows, "Projet")
        deliverables.append(_deliverable(affaires, 3, "Dossier d'affaires", "affaires", doc.get("comments", 0),
                                         _row_value(rows, "Statut")))
        history += _history(rows, "Dossier d'affaires", (0, 3, 1, 2), 3)
        chosen = next((cells[0] for heading, cells in rows if heading.startswith("Solutions envisagées")
                       and cells and "(recommandée)" in cells[0]), "")
        for name, value in (
                ("Solution recommandée", re.sub(r"^\d+\.\s*|\s*\(recommandée\)$", "", chosen)),
                ("Durée totale", _row_in(rows, "1.6.", "Durée totale du projet", 1)),
                ("Coût de l'exécution", _row_in(rows, "5.1.", "Total — phase d'exécution", 5) and
                 _row_in(rows, "5.1.", "Total — phase d'exécution", 5) + " k$"),
                ("Coût total du projet", _row_in(rows, "5.1.", "Grand total", 5) and
                 _row_in(rows, "5.1.", "Grand total", 5) + " k$"),
                ("Code du projet", _row_value(rows, "Code du projet"))):
            if value:
                figures.append([name, value])
    for item in (d for d in ua.DELIVERABLES if d.phase > 3):  # made by the agent: the same history table in each
        path = _latest_fiche(root, item.phase, item.code)
        if path is not None:
            doc = _doc_tables(path)
            rows = doc.get("rows", [])
            deliverables.append(_deliverable(path, item.phase, item.label, item.kind, doc.get("comments", 0),
                                             re.split(r"\s+—\s+", _row_value(rows, "Statut"))[0]))
            history += _history(rows, item.label, (0, 3, 1, 2), item.phase)
    people = []
    if fiche:
        doc = _doc_tables(fiche)
        people = _doc_review().people(doc.get("rows", []), doc.get("texts", {}),
                                      _doc_tables(affaires).get("rows", []) if affaires else [])
    activity = []
    for number, folder in enumerate(ua.PHASE_FOLDERS, 1):
        base = root / folder
        rounds = list((base / "userreference").glob("*Questions-Reponses*.md")) if base.is_dir() else []
        given = [f for f in (base / "userfileinput").rglob("*") if f.is_file()] if (base / "userfileinput").is_dir() else []
        notes = [f for f in (base / "userreference").glob("*.md") if f not in rounds] if base.is_dir() else []
        if rounds or given or notes:
            activity.append({"phase": number, "rounds": len(rounds), "files": len(given), "notes": len(notes),
                             "themes": sorted(re.sub(r"^.*Questions-Reponses_", "", f.stem) for f in rounds)})
    return {"created": created, "notebook": notebook, "solution_notebooks": _solution_notebooks(agents_md), "identity": {k: v for k, v in identity.items() if v},
            "people": people, "deliverables": deliverables, "figures": figures, "history": history, "activity": activity}


TIMELINE_MAX = 200


def _event(ts: float, phase: int, kind: str, title: str, detail: str = "") -> dict[str, Any]:
    return {"ts": ts, "when": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(ts)), "phase": phase,
            "kind": kind, "title": title, "detail": detail}


def _timeline(root: Path, boards: dict[int, list[dict[str, Any]]]) -> list[dict[str, Any]]:
    """What happened in the project, newest first: steps done (their board), versions of the deliverables,
    question rounds saved, files given. Read from what exists; nothing is logged for it."""
    ua = _uqac_agent()
    events: list[dict[str, Any]] = []
    for phase, cards in boards.items():
        for c in cards:
            if c.get("status") == "done" and c.get("completed_at"):
                events.append(_event(float(c["completed_at"]), phase, "step", c.get("title") or "",
                                     (c.get("result") or "")[:200]))
    labels = {(phase, prefix): label for phase, prefix, _kind, label in _deliverables()}
    for number, folder in enumerate(ua.PHASE_FOLDERS, 1):
        base = root / folder
        if not base.is_dir():
            continue
        for f in base.glob("*_V*.docx"):
            m = re.match(r"^([A-Z-]+)_.*_V(\d+)\.docx$", f.name)
            if m and (number, m.group(1)) in labels:
                events.append(_event(f.stat().st_mtime, number, "version",
                                     f"{labels[number, m.group(1)]} V{m.group(2)}", f.name))
        ref = base / "userreference"
        for f in ref.glob("*Questions-Reponses*.md") if ref.is_dir() else []:
            rounds = re.findall(r"(?m)^## Ronde (\d+)", _read_text(f))
            theme = re.sub(r"^.*Questions-Reponses_", "", f.stem).replace("-", " ")
            events.append(_event(f.stat().st_mtime, number, "round",
                                 f"Questions · {theme}" + (f" · ronde {rounds[-1]}" if rounds else ""), f.name))
        given = base / "userfileinput"
        for f in given.iterdir() if given.is_dir() else []:
            if not f.name.startswith(("~$", ".")):
                events.append(_event(f.stat().st_mtime, number, "file", f.name,
                                     "dossier" if f.is_dir() else ""))
    events.sort(key=lambda e: e["ts"], reverse=True)
    return events[:TIMELINE_MAX]


AUDIO_EXTENSIONS = (".mp3", ".ogg", ".wav")
AUDIO_MAX_BYTES = 20 * 1024 * 1024


def _step_audio(root: Path, folder: str, number: int, key: str) -> Path | None:
    """The spoken summary of a finished step: <phase folder>/audio/<NN>-<key>.mp3 (step_audio.py)."""
    base = root / folder / "audio" / f"{number:02d}-{key}"
    found = next((base.with_suffix(e) for e in AUDIO_EXTENSIONS if base.with_suffix(e).is_file()), None)
    if found is None and key:  # recorded under another number (the phase's steps were renumbered): its key is unique
        found = next((p for e in AUDIO_EXTENSIONS for p in sorted(base.parent.glob(f"[0-9][0-9]-{key}{e}"))), None)
    if found is None and key:  # a step merged from older ones (uqac_kanban.MERGED_CARDS): the last one's recording
        import sys
        merged = getattr(sys.modules.get("uqac_project_management_kanban"), "MERGED_CARDS", {}).get(key, ())
        found = next((p for old in reversed(merged) for e in AUDIO_EXTENSIONS
                      for p in sorted(base.parent.glob(f"[0-9][0-9]-{old}{e}"))), None)
    return found


def _step_summary(root: Path, folder: str, number: int, key: str) -> dict[str, str] | None:
    """The written summary of a step, <phase folder>/audio/<NN>-<key>-resume.md (uqac_agent.step_summary), for
    the page: {name, path} relative to the project; None when there is none."""
    if not key:
        return None
    base = root / folder / "audio"
    found = base / f"{number:02d}-{key}-resume.md"
    if not found.is_file():  # recorded under another number (the phase's steps were renumbered)
        found = next(iter(sorted(base.glob(f"[0-9][0-9]-{key}-resume.md"))), None)
    if found is None:
        return None
    return {"name": found.name, "path": found.relative_to(root).as_posix()}


def _old_card_keys() -> dict[str, tuple[str, ...]]:
    """The cards of older boards (uqac_kanban: LEGACY_CARDS, MERGED_CARDS) and the steps that replace them. The
    agent moves a board to the new steps when it resumes the project; until then, the page shows an old card with
    the documents and questions files of its new steps."""
    import sys
    module = sys.modules.get("uqac_project_management_kanban")
    keys = {old: tuple(new) for old, new in (getattr(module, "LEGACY_CARDS", {}) or {}).items()}
    for new, olds in (getattr(module, "MERGED_CARDS", {}) or {}).items():
        for old in olds:
            keys[old] = (*keys.get(old, ()), new)
    return keys


STEP_INPUTS_MAX = 30
RUNNABLE_SUFFIXES = {".exe", ".bat", ".cmd", ".com", ".ps1", ".psm1", ".vbs", ".vbe", ".js", ".jse", ".wsf", ".wsh",
                     ".msi", ".msp", ".lnk", ".scr", ".pif", ".hta", ".jar", ".cpl", ".reg", ".url", ".appref-ms"}


def _step_inputs(root: Path, folder: str, patterns: list[str]) -> list[dict[str, Any]]:
    """The documents a step works from (« inputs » of its card in agents/phases.yaml) that exist: each glob is
    relative to the phase folder, ../ reaching another phase. Only paths inside the project; Word's ~$ lock files
    and hidden files are left out. Each: name, path (from the project folder) and whether it is a folder."""
    base, top, seen, out = root / folder, root.resolve(), set(), []
    for pattern in patterns:
        try:
            found = sorted(base.glob(pattern), key=lambda p: p.name.lower())
        except (ValueError, OSError):
            continue
        for path in found:
            try:
                rel = path.resolve().relative_to(top)
            except (ValueError, OSError):
                continue
            if rel in seen or path.name.startswith(("~$", ".")):
                continue
            seen.add(rel)
            out.append({"name": path.name, "path": rel.as_posix(), "folder": path.is_dir()})
            if len(out) >= STEP_INPUTS_MAX:
                return out
    return out


def _step_questions(root: Path, folder: str, patterns: list[str], number: int) -> list[dict[str, Any]]:
    """The questions-and-answers files of a step: those of its card's « questions » in agents/phases.yaml (globs
    from the phase folder) that exist, then the step-transition log when it holds this step's « Passer à l'étape
    suivante ? » (« ### Étape N · »). Each: name and path (from the project folder)."""
    found = _step_inputs(root, folder, patterns)
    for log in _step_inputs(root, folder, ["userreference/*_Questions-Reponses_Passages-etapes.md"]):
        text = _read_text(root / log["path"])
        if re.search(rf"^### Étape {number} ·", text, re.M):
            found.append(log)
    return [{"name": f["name"], "path": f["path"]} for f in found if not f["folder"]]


def _audio_text(path: Path) -> str:
    """The account a recording reads, without its spoken heading (« Projet … Phase … Étape … »)."""
    text = _read_text(path).strip()
    head, sep, rest = text.partition("\n\n")
    return (rest if sep and head.startswith("Projet ") else text).strip()[:4000]


def _audio_list(root: Path, phases: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Every spoken summary of the project, phase by phase in step order: the dashboard's « Résumés audio »."""
    out = []
    for p in phases:
        whole = {"number": 0, "key": _uqac_agent().PHASE_SUMMARY, "title": "Résumé de la phase", "audio": p["audio"]}
        for card in [whole, *p["cards"]]:
            if not card.get("audio"):
                continue
            file = _step_audio(root, p["folder"], card["number"], card["key"])
            if not file:
                continue
            stat = file.stat()
            out.append({"phase": p["number"], "phase_name": p["name"], "number": card["number"], "key": card["key"],
                        "title": card.get("title") or card["key"], "result": card.get("result") or "",
                        "text": _audio_text(file.with_suffix(".txt")), "file": f"{p['folder']}/audio/{file.name}",
                        "size": stat.st_size, "ts": stat.st_mtime, "when": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(stat.st_mtime))})
    return out


def _latest_fiche(root: Path, phase: int = 1, prefix: str = "FI") -> Path | None:
    """The fiche d'initiative of the highest version (FI_<date>_<titre>_V<n>.docx), or None."""
    folder = root / _uqac_agent().PHASE_FOLDERS[phase - 1]
    found = [(int(m.group(1)), f) for f in folder.glob(f"{prefix}_*_V*.docx")
             if not f.name.startswith("~$") and (m := re.search(r"_V(\d+)\.docx$", f.name, re.I))]
    return max(found, key=lambda t: (t[0], t[1].stat().st_mtime))[1] if found else None


def _latest_dossier(root: Path) -> Path | None:
    """The dossier d'opportunité of the highest version (DO_<date>_<titre>_V<n>.docx), or None."""
    return _latest_fiche(root, 2, "DO")


def _latest_affaires(root: Path) -> Path | None:
    """The dossier d'affaires of the highest version (DA_<date>_<titre>_V<n>.docx), or None."""
    return _latest_fiche(root, 3, "DA")


def _bring_to_front_later(target: Path) -> None:
    """Windows keeps a window that a background process opens behind the one in use (here Hermes), so the
    page's buttons seemed to do nothing. Wait for the new window — Word's title holds the file name, Explorer's
    starts with the folder name — and bring it to the front. Gives up after 20 s; never raises."""
    import threading

    def run() -> None:
        try:
            import ctypes
            from ctypes import wintypes
            user32, kernel32 = ctypes.windll.user32, ctypes.windll.kernel32
            folder = target.is_dir()
            key = (target.name if folder else target.stem).lower()
            proc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

            def find() -> int:
                found: list[int] = []

                def check(hwnd, _lparam):
                    if not user32.IsWindowVisible(hwnd):
                        return True
                    title = ctypes.create_unicode_buffer(512)
                    user32.GetWindowTextW(hwnd, title, 512)
                    text = title.value.lower()
                    if folder:
                        cls = ctypes.create_unicode_buffer(64)
                        user32.GetClassNameW(hwnd, cls, 64)
                        hit = cls.value == "CabinetWClass" and (text == key or text.startswith(key + " - ")  # « lims - File Explorer »
                                                             or str(target).lower() in text)
                    else:
                        hit = key in text
                    if hit:
                        found.append(hwnd)
                        return False
                    return True

                user32.EnumWindows(proc(check), 0)
                return found[0] if found else 0

            hwnd = 0
            for _ in range(80):  # Word can take several seconds to start
                hwnd = find()
                if hwnd:
                    break
                time.sleep(0.25)
            if not hwnd:
                return
            if user32.IsIconic(hwnd):
                user32.ShowWindow(hwnd, 9)  # SW_RESTORE
            me = kernel32.GetCurrentThreadId()
            for _ in range(4):  # Windows may refuse while the user is typing or clicking: try again shortly
                # Share input with the window in use, so Windows lets this process hand the focus over.
                fg_thread = user32.GetWindowThreadProcessId(user32.GetForegroundWindow(), None)
                attached = bool(fg_thread) and fg_thread != me and user32.AttachThreadInput(me, fg_thread, True)
                try:
                    user32.BringWindowToTop(hwnd)
                    user32.SetForegroundWindow(hwnd)
                finally:
                    if attached:
                        user32.AttachThreadInput(me, fg_thread, False)
                if user32.GetForegroundWindow() == hwnd:
                    return
                time.sleep(0.5)
            if user32.GetForegroundWindow() != hwnd:  # at least put it above the others
                flags = 0x0001 | 0x0002 | 0x0040  # SWP_NOSIZE | SWP_NOMOVE | SWP_SHOWWINDOW
                user32.SetWindowPos(hwnd, -1, 0, 0, 0, 0, flags)  # HWND_TOPMOST
                user32.SetWindowPos(hwnd, -2, 0, 0, 0, 0, flags)  # HWND_NOTOPMOST
        except Exception as exc:  # only a convenience: the file is open either way
            log.debug("uqac: could not bring %s to the front: %s", target, exc)

    if os.name == "nt":
        threading.Thread(target=run, name="uqac-bring-to-front", daemon=True).start()


def _requested_audio(root: Path, phase: Any, number: Any, card: Any) -> Path | None:
    """The recording of the step the page asks for, or None: phase 1–6, step number ≥ 1, a card key;
    number 0 is the summary of the whole phase."""
    try:
        phase, number = int(phase or 0), int(number or 0)
    except (TypeError, ValueError):
        return None
    key = str(card or "")
    folders = _uqac_agent().PHASE_FOLDERS
    whole = key == _uqac_agent().PHASE_SUMMARY
    if not (1 <= phase <= len(folders) and (number == 0 if whole else number > 0) and re.fullmatch(r"[a-z0-9-]+", key)):
        return None
    return _step_audio(root, folders[phase - 1], number, key)


@router.get("/workspace/{project_id}/audio")
def get_step_audio(project_id: str, phase: int = Query(0), number: int = Query(0), card: str = Query("")):
    """The spoken summary of one step, for the page's player: ``{mime, size, data}`` (base64). Over 20 MB:
    ``too_large`` (the page opens it in Windows instead)."""
    import base64
    root, error = _uqac_project_root(project_id)
    if error:
        return error
    audio = _requested_audio(root, phase, number, card)
    if audio is None:
        return JSONResponse({"error": {"code": "not_found", "message": "Pas de résumé audio pour cette étape."}},
                            status_code=404)
    size = audio.stat().st_size
    if size > AUDIO_MAX_BYTES:
        return JSONResponse({"error": {"code": "too_large", "message": "Fichier audio trop gros pour la page."}},
                            status_code=413)
    mime = {".mp3": "audio/mpeg", ".ogg": "audio/ogg", ".wav": "audio/wav"}[audio.suffix.lower()]
    return {"mime": mime, "size": size, "file": audio.name, "data": base64.b64encode(audio.read_bytes()).decode("ascii")}


def _goal_text(root: Path, phase: int, card: str) -> tuple[str, str] | None:
    """(what is said aloud, the goal) of the project (phase 0), a phase, or a step; None when it has none."""
    ua = _uqac_agent()
    if phase == 0 and not card:
        goal = ua.project_goal(root)
        fiche = None if goal else _latest_fiche(root)
        goal = goal or (_row_value(_doc_tables(fiche).get("rows", []), "Titre") if fiche else "")
        said = f"Projet {ua._project_name(root)}."
    elif 1 <= phase <= len(ua.PHASE_FOLDERS):
        said = f"Phase {phase}, {ua._phase_name(phase)}."
        goal = ua._phase_goal(phase)
        if card:
            step = next((c for c in ua._phase_cards(phase) if c["key"] == ua.step_key(card)), None)
            goal = step["goal"] if step else ""
            said += f" Étape : {step['title']}." if step else ""
    else:
        return None
    return (f"{said} Le but : {goal}", goal) if goal else None


@router.get("/workspace/{project_id}/goal-audio")
def get_goal_audio(project_id: str, phase: int = Query(0), card: str = Query("")):
    """The goal of the project (phase 0), of a phase or of a step, told aloud: ``{mime, size, data, warning}``. Recorded
    the first time it is asked for. A project's recording is kept with the project (0Commun/audio/); those of the
    phases and steps, the same for every project, in the plugin's data."""
    import base64
    root, error = _uqac_project_root(project_id)
    if error:
        return error
    found = _goal_text(root, phase, card)
    if found is None:
        return JSONResponse({"error": {"code": "not_found", "message": "Pas de but écrit ici."}}, status_code=404)
    folder = root / "0Commun" / "audio" if phase == 0 else _plugin_data_dir() / "buts"
    try:
        path, sound, problem = _step_audio_module().goal(folder, found[0])
    except OSError as exc:
        path, sound, problem = None, b"", f"Enregistrement impossible : {exc}"
    if path is None:
        return JSONResponse({"error": {"code": "no_voice", "message": problem}}, status_code=502)
    if phase == 0:  # the goal or the voice changed: the older recordings of this project go
        for old in folder.glob("but-*"):
            if old != path and old.suffix.lower() in AUDIO_EXTENSIONS:
                old.unlink(missing_ok=True)
    mime = {".mp3": "audio/mpeg", ".ogg": "audio/ogg", ".wav": "audio/wav"}[path.suffix.lower()]
    return {"mime": mime, "size": len(sound), "data": base64.b64encode(sound).decode("ascii"), "warning": problem}


DOCUMENT_SUFFIXES = {".md", ".markdown", ".txt"}
DOCUMENT_MAX_BYTES = 2 * 1024 * 1024


@router.get("/workspace/{project_id}/document")
def get_document(project_id: str, path: str = ""):
    """The text of a Markdown document of the project (« path » from the project folder, as /phases lists it),
    for the page to show it rendered in Hermes: name, path, text. Only a .md or .txt file inside the project."""
    root, error = _uqac_project_root(project_id)
    if error:
        return error
    try:
        target = (root / path).resolve()
        target.relative_to(root.resolve())
    except (ValueError, OSError):
        target = None
    if target is None or not path.strip() or not target.is_file():
        return JSONResponse({"error": {"code": "not_found", "message": "Ce document n'est plus dans le projet."}},
                            status_code=404)
    if target.suffix.lower() not in DOCUMENT_SUFFIXES:
        return JSONResponse({"error": {"code": "not_markdown", "message": "Seuls les documents Markdown s'affichent ici."}},
                            status_code=400)
    if target.stat().st_size > DOCUMENT_MAX_BYTES:
        return JSONResponse({"error": {"code": "too_large", "message": "Document trop gros pour la page : ouvrez-le dans Windows."}},
                            status_code=413)
    text = target.read_bytes().decode("utf-8", errors="replace")
    return {"name": target.name, "path": target.relative_to(root.resolve()).as_posix(), "text": text,
            "when": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(target.stat().st_mtime))}


@router.post("/workspace/{project_id}/open")
def open_in_windows(project_id: str, body: dict = Body(...)):
    """Open the project's folder (Explorer), or its latest fiche, dossier d'opportunité or dossier d'affaires
    (Word), or the spoken summary of a step (what « audio », with « phase », « number », « card »), or a document of
    a step (what « file », with « path » from the project folder), on this computer."""
    root, error = _uqac_project_root(project_id)
    if error:
        return error
    what = str(body.get("what") or "")
    if what == "audio":  # the spoken summary of one step: phase number, step number and key
        audio = _requested_audio(root, body.get("phase"), body.get("number"), body.get("card"))
        if audio is None:
            return JSONResponse({"error": {"code": "not_found", "message": "Pas de résumé audio pour cette étape."}},
                                status_code=404)
        try:
            os.startfile(str(audio)) if hasattr(os, "startfile") else None  # noqa: S606 — a file of the project
        except OSError as exc:
            return JSONResponse({"error": {"code": "open_failed", "message": f"Impossible d'ouvrir {audio.name} : {exc}"}},
                                status_code=500)
        return {"ok": True, "opened": str(audio)}
    if what == "comparison":  # what changed since the version before, as tracked changes (« kind » of deliverable)
        wanted = next(((p, prefix) for p, prefix, kind, _label in _deliverables() if kind == body.get("kind")), None)
        latest = _latest_fiche(root, *wanted) if wanted else None
        dc = _docx_compare()
        if latest is None or dc.previous(latest) is None:
            return _refuse("not_found", "Ce document n'a pas de version précédente à comparer.", 404)
        try:
            copy = dc.ensure(latest)
        except Exception as exc:  # noqa: BLE001 — Word holds a version, or it is damaged
            log.warning("uqac: comparison of %s failed", latest, exc_info=True)
            return _refuse("compare_failed", f"Impossible de comparer {latest.name} avec la version précédente (ouvert "
                                             f"dans Word ?) : {exc}", 500)
        if copy is None:
            return _refuse("same_text", "Le texte est le même que dans la version précédente.", 409)
        what, body = "file", {"path": copy.relative_to(root).as_posix()}
    if what == "file":  # a document of a step (« path » from the project folder, as /phases lists it)
        try:
            target = (root / str(body.get("path") or "")).resolve()
            target.relative_to(root.resolve())
        except (ValueError, OSError):
            target = None
        if target is None or not str(body.get("path") or "").strip() or not target.exists():
            return JSONResponse({"error": {"code": "not_found", "message": "Ce document n'est plus dans le projet."}},
                                status_code=404)
        if target.is_file() and target.suffix.lower() in RUNNABLE_SUFFIXES and hasattr(os, "startfile"):
            import subprocess  # a program is never started from the page: Explorer shows it, selected
            subprocess.Popen(["explorer", "/select,", str(target)])  # noqa: S603, S607
            return {"ok": True, "opened": str(target.parent)}
    if what != "file":
        wanted = next((d for d in _deliverables() if d[2] == what), None)
        target = root if what == "folder" else _latest_fiche(root, wanted[0], wanted[1]) if wanted else None
        if target is None:
            return JSONResponse({"error": {"code": "not_found", "message": f"« {wanted[3]} » : pas encore rédigé dans ce projet."
                                           if wanted else "Choix inconnu."}}, status_code=404)
    try:
        if hasattr(os, "startfile"):
            os.startfile(str(target))  # noqa: S606 — a path inside the project, chosen above
            _bring_to_front_later(target)
        else:
            import subprocess
            subprocess.Popen(["open" if os.uname().sysname == "Darwin" else "xdg-open", str(target)])
    except OSError as exc:
        return JSONResponse({"error": {"code": "open_failed", "message": f"Impossible d'ouvrir {target.name} : {exc}"}},
                            status_code=500)
    return {"ok": True, "opened": str(target)}


def _uqac_project_root(project_id: str) -> tuple[Path | None, JSONResponse | None]:
    proj = _get_project(project_id)
    if not proj:
        return None, JSONResponse({"error": {"code": "not_found", "message": "Project not found"}}, status_code=404)
    root = _project_root(proj)
    if not root or not _is_uqac(proj):
        return None, JSONResponse({"error": {"code": "not_uqac", "message": "Not a UQAC project"}}, status_code=400)
    return root, None


# --- Reviewing a deliverable in the page, and the user's requests to the agent --------------------------------

_REVIEW_CACHE: dict[str, tuple[tuple[int, int], dict[str, Any]]] = {}
_NO_DOCUMENT: dict[str, Any] = {"blocks": [], "missing": [], "solutions": None, "deadline": "", "hypotheses": 0,
                                "comments": 0, "unresolved": 0, "sha": "", "readable": False}


def _doc_review():
    """The plugin's doc_review module."""
    import importlib.util
    import sys
    name = "uqac_project_management_doc_review"
    if name not in sys.modules:
        spec = importlib.util.spec_from_file_location(name, Path(__file__).resolve().parent.parent / "doc_review.py")
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
    return sys.modules[name]


def _document(path: Path) -> dict[str, Any]:
    """What a deliverable says: its blocks, what is still « À préciser », its solutions, its fingerprint. Read again
    only when the file changes; with a warning and « readable » false when it cannot be read."""
    dr = _doc_review()
    try:
        stat = path.stat()
        key = (stat.st_mtime_ns, stat.st_size)
        cached = _REVIEW_CACHE.get(str(path))
        if cached and cached[0] == key:
            return cached[1]
        sha = dr.fingerprint(path)  # before the text: a file saved meanwhile no longer matches what is shown
        report = _fiche_docx().read(path)
    except Exception as exc:  # Word holds it, or it is not a docx
        _warn(f"Document illisible : {path.name} (ouvert dans Word ?)", exc)
        return _NO_DOCUMENT
    doc = dr.blocks(report)
    resolved = re.findall(r"(?m)^- Résolu : (.+)$", report)
    found = {"blocks": doc, "missing": dr.missing(doc), "solutions": dr.solutions(doc), "deadline": dr.deadline(doc),
             "hypotheses": dr.hypotheses(doc), "comments": len(resolved),
             "unresolved": sum(1 for r in resolved if not r.lower().startswith("oui")), "sha": sha, "readable": True}
    if len(_REVIEW_CACHE) > 50:
        _REVIEW_CACHE.clear()
    _REVIEW_CACHE[str(path)] = (key, found)
    return found


def _page_requests(root: Path) -> list[dict[str, Any]]:
    try:
        return _doc_review().requests(root, _uqac_agent().PHASE_FOLDERS)
    except OSError as exc:
        _warn("Les demandes faites dans la page sont illisibles", exc)
        return []


def _request_view(request: dict[str, Any]) -> dict[str, Any]:
    return {k: request[k] for k in ("path", "name", "kind", "label", "open", "status", "document", "made", "result",
                                    "count", "phase")}


def _missing_counts(root: Path) -> dict[str, int]:
    """Per deliverable (« affaires », « dossier », « fiche »), how many entries are still « À préciser »."""
    return {kind: len(_document(latest)["missing"]) for phase, prefix, kind, _label in _deliverables()
            if (latest := _latest_fiche(root, phase, prefix)) is not None}


def _approved(cards: list[dict[str, Any]], kind: str, path: Path) -> bool:
    """The step that approves this deliverable was finished after its latest version was written."""
    return any(c.get("approves") == kind and c["status"] == "done" and float(c.get("completed_at") or 0) >= path.stat().st_mtime
               for c in cards)


def _approval(root: Path, phase: int, path: Path, kind: str) -> dict[str, Any]:
    """Whether this version is approved, and whether it can be approved now (its approval step is the current one)."""
    ua = _uqac_agent()
    if not ua.deliverable(kind).step:
        return {"approved": False, "can": False, "why": "Ce document ne s'approuve pas ici : il garde des décisions déjà prises."}
    cards = _board_cards(ua._board_slug_for(ua._project_name(root), phase)) or []
    steps = [{**c, "approves": kind} for c in cards if _approves(root, phase, c.get("key") or "") == kind]
    if _approved(steps, kind, path):
        return {"approved": True, "can": False, "why": "Cette version est déjà approuvée."}
    code = path.name.split("_")[0]
    pending = [r for r in _page_requests(root) if r["open"] and r["phase"] == phase and r["document"].split("_")[0] == code]
    if any(r["kind"] == "approval" for r in pending):
        return {"approved": False, "can": False, "why": "Votre approbation attend l'agent."}
    if pending:
        return {"approved": False, "can": False, "why": "Vos autres demandes sur ce document attendent l'agent : il en "
                                                        "fera une nouvelle version à approuver."}
    if phase != _current_phase(root) or not any(c.get("current") for c in steps):
        return {"approved": False, "can": False, "why": "L'étape d'approbation de ce document n'est pas l'étape courante."}
    return {"approved": False, "can": True, "why": ""}


@router.get("/workspace/{project_id}/review")
@_reports_warnings
def get_review(project_id: str, kind: str = Query("")):
    """The latest version of a deliverable (« fiche », « dossier », « affaires »; default: the furthest one), to read,
    complete and approve in the page."""
    root, error = _uqac_project_root(project_id)
    if error:
        return error
    ua = _uqac_agent()
    found = [(k, label, phase, latest) for phase, prefix, k, label in _deliverables()
             if (latest := _latest_fiche(root, phase, prefix)) is not None]
    listed = [{"kind": k, "label": label, "phase": phase, "file": f.name} for k, label, phase, f in found]
    chosen = next((d for d in found if not kind or d[0] == kind), None)
    if chosen is None:
        return {"documents": listed, "document": None, "requests": [_request_view(r) for r in _page_requests(root)]}
    k, label, phase, path = chosen
    doc = _document(path)
    m = re.search(r"_V(\d+)\.docx$", path.name, re.I)
    approval = _approval(root, phase, path, k)
    comparison = _comparison(path)
    if not doc["readable"]:
        approval = {**approval, "can": False, "why": "Le document est illisible : fermez-le dans Word."}
    return {"documents": listed, "requests": [_request_view(r) for r in _page_requests(root)],
            "document": {**{key: doc[key] for key in ("blocks", "missing", "solutions", "deadline", "hypotheses",
                                                      "comments", "unresolved", "sha", "readable")},
                         "comments": doc["comments"] + comparison["comments"], "comparison": comparison,
                         "unresolved": doc["unresolved"] + comparison["unresolved"] + comparison["edits"],
                         "kind": k, "label": label, "phase": phase, "phase_name": ua._phase_name(phase),
                         "file": path.name, "version": f"V{m.group(1)}" if m else "",
                         "modified": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(path.stat().st_mtime)),
                         "open_in_word": (path.parent / ("~$" + path.name[2:])).exists(), "approval": approval}}


def _refuse(code: str, message: str, status: int = 400) -> JSONResponse:
    return JSONResponse({"error": {"code": code, "message": message}}, status_code=status)


@router.post("/workspace/{project_id}/request")
@_reports_warnings
def make_request(project_id: str, body: dict = Body(...)):
    """Save what the user asks of the agent about one version of a deliverable: « values » (what was « À préciser »),
    « correction » or « approval ». « file » and « sha » are those the page showed: any other version is refused."""
    root, error = _uqac_project_root(project_id)
    if error:
        return error
    ua, dr = _uqac_agent(), _doc_review()
    kind = str(body.get("kind") or "")
    if kind not in dr.REQUEST_KINDS:
        return _refuse("bad_kind", "Demande inconnue.")
    chosen = next(((phase, prefix) for phase, prefix, k, _label in _deliverables() if k == body.get("document")), None)
    path = _latest_fiche(root, *chosen) if chosen else None
    if path is None:
        return _refuse("not_found", "Ce document n'est plus dans le projet.", 404)
    phase, prefix = chosen
    try:
        same = path.name == body.get("file") and dr.fingerprint(path) == body.get("sha")
    except OSError as exc:
        return _refuse("unreadable", f"{path.name} est illisible (ouvert dans Word ?) : {exc}", 409)
    if not same:
        return _refuse("changed", f"Le document a changé depuis que la page l'a affiché : relisez {path.name}, puis "
                                  "recommencez. Rien n'a été envoyé.", 409)
    raw = body.get("items") or []
    if not isinstance(raw, list) or not all(isinstance(i, dict) for i in raw) or len(raw) > dr.MAX_ITEMS:
        return _refuse("bad_items", f"La demande est mal formée ou dépasse {dr.MAX_ITEMS} éléments.")
    items = [i for i in raw if str(i.get("value") or "").strip()]
    if any(len(str(i["value"])) > dr.MAX_VALUE for i in items):  # never cut without a word
        return _refuse("too_long", f"Un texte dépasse {dr.MAX_VALUE} caractères.")
    if kind == "approval":
        approval = _approval(root, phase, path, str(body["document"]))
        if not approval["can"]:
            return _refuse("not_now", approval["why"], 409)
        if (path.parent / ("~$" + path.name[2:])).exists():
            return _refuse("open_in_word", f"{path.name} est ouvert dans Word : enregistrez-le et fermez-le d'abord.", 409)
        items = [{"section": "Décision", "label": path.name, "value": "Approuver"}, *items]
    elif not items:
        return _refuse("empty", "Écrivez au moins une valeur ou une correction.")
    saved = dr.write_request(root / ua.PHASE_FOLDERS[phase - 1], prefix, kind, path.name, str(body["sha"]), items)
    return {"ok": True, "request": _request_view({**dr.read_request(saved), "phase": phase,
                                                  "path": saved.relative_to(root).as_posix()})}


@router.post("/workspace/{project_id}/request/cancel")
@_reports_warnings
def cancel_request(project_id: str, body: dict = Body(...)):
    """Withdraw a request the agent has not done yet; its file stays, marked « annulée »."""
    root, error = _uqac_project_root(project_id)
    if error:
        return error
    found = next((r for r in _page_requests(root) if r["path"] == body.get("path")), None)
    if found is None:
        return _refuse("not_found", "Cette demande n'est plus dans le projet.", 404)
    if not found["open"]:
        return _refuse("closed", f"Cette demande est déjà {found['status']}.", 409)
    _doc_review().close_request(root / found["path"], "annulée")
    return {"ok": True}


@router.get("/workspace/{project_id}/delete-plan")
@_reports_warnings
def get_delete_plan(project_id: str):
    """What « Supprimer » removes: kanban boards, project entries per agent, chats about this project only,
    and the folder with its file count. Nothing is changed."""
    root, error = _uqac_project_root(project_id)
    return error or _uqac_agent().delete_plan(root)


@router.post("/workspace/{project_id}/delete")
@_reports_warnings
def delete_uqac_project(project_id: str, body: dict = Body(...)):
    """Delete the project everywhere in this Hermes. The body must repeat the project name (« confirm »)."""
    root, error = _uqac_project_root(project_id)
    if error:
        return error
    ua = _uqac_agent()
    if str(body.get("confirm") or "").strip() != ua._project_name(root):
        return JSONResponse({"error": {"code": "not_confirmed", "message": "Confirmation does not match the project name"}},
                            status_code=400)
    lines = ua.delete_project(root)
    return {"ok": not any(line.startswith("✗") for line in lines), "report": lines}


@router.get("/workspace/{project_id}/cadrage")
@_reports_warnings
def get_cadrage(project_id: str):
    proj = _get_project(project_id)
    if not proj:
        return JSONResponse({"error": {"code": "not_found", "message": "Project not found"}}, status_code=404)
    root = _project_root(proj)
    if not root:
        return {"files": []}
    files = _cq_find_files(root)
    result: list[dict[str, Any]] = []
    for qf in files:
        parsed = _cq_parse(_read_text(qf))
        if not parsed["questions"]:
            continue
        folder, suffix = _cq_answers_target(root, qf)
        base = _Q_FILE_RE.match(qf.name).group("base")
        answers = _cq_read_answers(folder, suffix, base)
        result.append({
            "path": str(qf.relative_to(root.resolve())).replace("\\", "/"),
            "title": parsed["title"] or qf.name,
            "questions": parsed["questions"],
            "answers": answers,
            "clarity": _cq_clarity(parsed, answers),
            "answers_folder": str(folder.relative_to(root.resolve())).replace("\\", "/")
            if folder.resolve().is_relative_to(root.resolve()) else str(folder),
        })
    return {"files": result}


@router.post("/workspace/{project_id}/cadrage/answer")
@_reports_warnings
def save_cadrage_answer(project_id: str, body: dict = Body(...)):
    proj = _get_project(project_id)
    if not proj:
        return JSONResponse({"error": {"code": "not_found", "message": "Project not found"}}, status_code=404)
    root = _project_root(proj)
    if not root:
        return JSONResponse({"error": {"code": "no_folder", "message": "Project has no folder"}}, status_code=400)
    rel = str(body.get("path") or "")
    qfile = _safe_rel_path(root, rel) if rel else None
    if not qfile or not qfile.is_file() or not _Q_FILE_RE.match(qfile.name):
        return JSONResponse({"error": {"code": "bad_path", "message": "Not a Cadrage questions file of this project"}}, status_code=400)
    parsed = _cq_parse(qfile.read_text(encoding="utf-8"))
    qid = str(body.get("qid") or "")
    q = next((x for x in parsed["questions"] if x["id"] == qid), None)
    if not q:
        return JSONResponse({"error": {"code": "bad_question", "message": f"Unknown question {qid}"}}, status_code=400)
    letter = str(body.get("letter") or "").strip().upper()
    by_letter = {c["letter"]: c["label"] for c in q["choices"]}
    if letter and letter not in by_letter:
        return JSONResponse({"error": {"code": "bad_choice", "message": f"Letter {letter} not offered for {qid}"}}, status_code=400)
    other = str(body.get("other") or "").strip()
    if len(other) > ANSWER_CHAR_LIMIT:
        return JSONResponse({"error": {"code": "too_long", "message": f"Autre: {ANSWER_CHAR_LIMIT} characters at most"}}, status_code=400)
    if not letter and not other:
        return JSONResponse({"error": {"code": "empty", "message": "Pick a letter or fill Autre"}}, status_code=400)
    parts = [f"{letter}. {by_letter[letter]}" if letter else ""]
    if other:
        parts.append(f"Autre : {other}")
    answer = " ; ".join(p for p in parts if p)

    folder, suffix = _cq_answers_target(root, qfile)
    base = _Q_FILE_RE.match(qfile.name).group("base")
    today = time.strftime("%Y-%m-%d")
    target = folder / f"{time.strftime('%Y%m%d')}{suffix}"
    folder.mkdir(parents=True, exist_ok=True)
    header = (
        f"# Réponses aux questions Cadrage — {today}\n\n"
        "Saisies pour les projets UQAC (plugin uqac-project-management). Une ligne par question ; "
        "la réponse la plus récente compte.\n\n"
        "| N° | Point | Question | Réponse | Date | Questions |\n"
        "|---|---|---|---|---|---|\n"
    )
    lines = target.read_text(encoding="utf-8").splitlines() if target.exists() else header.rstrip("\n").splitlines()
    row = "| " + " | ".join([qid, _cq_cell(q["section"]), _cq_cell(q["text"]), _cq_cell(answer), today, _cq_cell(base)]) + " |"
    kept = []
    for line in lines:
        m = _Q_ROW_RE.match(line)
        if m and f"Q{m.group('num')}" == qid and line.rstrip().endswith(f"| {_cq_cell(base)} |"):
            continue
        kept.append(line)
    kept.append(row)
    tmp = target.with_suffix(".tmp")
    tmp.write_text("\n".join(kept) + "\n", encoding="utf-8")
    tmp.replace(target)
    return {"ok": True, "qid": qid, "letter": letter, "answer": answer, "date": today,
            "file": str(target.relative_to(root.resolve())).replace("\\", "/")
            if target.resolve().is_relative_to(root.resolve()) else str(target)}


@router.post("/workspace/{project_id}/cadrage/round")
@_reports_warnings
def save_cadrage_round(project_id: str, body: dict = Body(...)):
    """Record a grill round: ≤ 5 questions, each 2–4 lettered choices (A–D), one recommended
    letter among them. Writes the round into the project's next version questions file."""
    proj = _get_project(project_id)
    if not proj:
        return JSONResponse({"error": {"code": "not_found", "message": "Project not found"}}, status_code=404)
    root = _project_root(proj)
    if not root:
        return JSONResponse({"error": {"code": "no_folder", "message": "Project has no folder"}}, status_code=400)
    raw = body.get("questions") or []
    if not isinstance(raw, list):
        return JSONResponse({"error": {"code": "bad_round", "message": "Questions must be a list"}}, status_code=400)
    if len(raw) > MAX_QUESTIONS_PER_ROUND:
        return JSONResponse({"error": {"code": "too_many", "message": f"Round over {MAX_QUESTIONS_PER_ROUND} questions"}}, status_code=400)
    cleaned: list[dict[str, Any]] = []
    for item in raw:
        if not isinstance(item, dict):
            return JSONResponse({"error": {"code": "bad_round", "message": "Each question must be an object"}}, status_code=400)
        text = " ".join(str(item.get("text") or "").replace("**", "").split())  # one line, in bold in the file
        if not text:
            return JSONResponse({"error": {"code": "bad_round", "message": "Question text is required"}}, status_code=400)
        choices = item.get("choices") or []
        if not isinstance(choices, list):
            choices = [choices]
        letters: list[str] = []
        kept: list[dict[str, str]] = []
        for c in choices:
            if not isinstance(c, dict):
                return JSONResponse({"error": {"code": "bad_choice", "message": "Each choice must be an object"}}, status_code=400)
            letter = str(c.get("letter") or "").strip().upper()
            label = " ".join(str(c.get("label") or "").split())
            if not letter or letter not in LETTERS or not label:
                return JSONResponse({"error": {"code": "bad_choice", "message": "Choice needs a letter A–D and a label"}}, status_code=400)
            letters.append(letter)
            kept.append({"letter": letter, "label": label})
        if len(set(letters)) != len(letters):
            return JSONResponse({"error": {"code": "bad_choice", "message": "Duplicate letter in choices"}}, status_code=400)
        if len(letters) < MIN_CHOICES or len(letters) > MAX_CHOICES:
            return JSONResponse({"error": {"code": "bad_choice", "message": f"Question needs {MIN_CHOICES}–{MAX_CHOICES} lettered choices"}}, status_code=400)
        rec = str(item.get("recommended") or "").strip().upper()
        if not rec or rec not in letters:
            return JSONResponse({"error": {"code": "bad_rec", "message": "Recommended letter must be among the choices"}}, status_code=400)
        cleaned.append({"text": text, "choices": kept, "recommended": rec,
                        "section": " ".join(str(item.get("section") or "").split())})
    # Next version file, beside the latest one: its last version number + 1 (or start V0.1). The numbers of the
    # questions go on from there: an answer is kept by number, so a second Q1 would get the first one's answer.
    files = _cq_find_files(root)
    folder, target_name, first = root, "cadrageQuestionsV0.1.md", 1
    if files:
        latest = files[-1]
        match = _Q_FILE_RE.match(latest.name)
        ver = [int(x) for x in match.group("ver").split(".")]
        ver[-1] += 1
        folder, target_name = latest.parent, f"{match.group('base')}V{'.'.join(map(str, ver))}.md"
        first = max((int(q["id"][1:]) for q in _cq_parse(_read_text(latest))["questions"]), default=0) + 1
    target = folder / target_name
    lines: list[str] = [f"# Cadrage — round {len(cleaned)} questions", ""]
    section = ""
    for number, q in enumerate(sorted(cleaned, key=lambda q: bool(q["section"])), first):  # without a section first
        if q["section"] != section:
            section = q["section"]
            lines += [f"## {section}", ""]
        lines.append(f"**Q{number}. {q['text']}**")
        for c in q["choices"]:
            lines.append(f"{c['letter']}. {c['label']}")
        lines.append(f"➡️ Recommandation : {q['recommended']}")
        lines.append("")
    tmp = target.with_suffix(".tmp")
    tmp.write_text("\n".join(lines) + "\n", encoding="utf-8")
    tmp.replace(target)
    return {"ok": True, "file": str(target.relative_to(root.resolve())).replace("\\", "/"),
            "questions": len(cleaned)}