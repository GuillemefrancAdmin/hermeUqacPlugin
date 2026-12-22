"""Morning reminder of the UQAC projects that wait for the user. Run by a Hermes cron job of the uqac agent
(/uqac init installs it as scripts/uqac-morning-reminder.py) before the agent: Hermes's Inbox files only agent
runs, so the agent copies this text into its answer, which lands in the Inbox.

A UQAC project waits for the user when a card of one of its kanban boards is « blocked » (Hermes shows it
« En attente de vous » on the UQAC Projets page): a pause, a Word review, a decision. The script reads the
boards of this Hermes (kanban/boards/<slug>/kanban.db, read-only), keeps the cards whose body names a UQAC project
folder (« Projet : <folder> », AGENTS.md « Type : UQAC »), and prints one line per project.

No such project: it prints the wake gate {"wakeAgent": false}, so Hermes skips the agent (no model call) and
delivers nothing that morning. Standard library only.
"""

from __future__ import annotations

import os
import re
import sqlite3
import sys
import time
from pathlib import Path

PROJECT_RE = re.compile(r"^Projet\s*:\s*(?P<path>.+?)\s*$", re.MULTILINE)
PHASE_RE = re.compile(r"^Phase\s+(?P<n>\d)\s*·\s*(?P<name>.+?)\s*$", re.MULTILINE)


def hermes_root() -> Path:
    """The Hermes folder: the parent of profiles/ when this runs in an agent's folder."""
    home = Path(os.environ.get("HERMES_HOME") or Path(__file__).resolve().parents[1])
    return home.parent.parent if home.parent.name == "profiles" else home


def is_uqac(folder: Path) -> bool:
    try:
        return bool(re.search(r"Type\s*:\s*UQAC", (folder / "AGENTS.md").read_text(encoding="utf-8", errors="replace")))
    except OSError:
        return False


def project_name(folder: Path) -> str:
    try:
        title = re.search(r"^#\s+(.+?)\s*$", (folder / "AGENTS.md").read_text(encoding="utf-8", errors="replace"),
                          re.MULTILINE)
    except OSError:
        title = None
    return title.group(1) if title else folder.name


def waiting_cards(root: Path) -> list[dict]:
    """The blocked cards of every UQAC board: project folder, phase, title, since, last comment."""
    found = []
    for db in sorted((root / "kanban" / "boards").glob("*/kanban.db")):
        try:
            conn = sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True, timeout=5)
        except sqlite3.Error:
            continue
        try:
            rows = conn.execute("SELECT id, title, body, created_at, started_at FROM tasks "
                                "WHERE status = 'blocked'").fetchall()
            for task_id, title, body, created, started in rows:
                match = PROJECT_RE.search(body or "")
                if not match:
                    continue
                folder = Path(match.group("path"))
                if not is_uqac(folder):
                    continue
                last = conn.execute("SELECT body, created_at FROM task_comments WHERE task_id = ? "
                                    "ORDER BY created_at DESC, id DESC LIMIT 1", (task_id,)).fetchone()
                phase = PHASE_RE.search(body or "")
                found.append({
                    "folder": folder,
                    "phase": f"Phase {phase.group('n')} · {phase.group('name')}" if phase else "",
                    "title": title,
                    "since": (last[1] if last else None) or started or created,
                    "comment": (last[0] if last else "").strip(),
                })
        except sqlite3.Error:
            pass
        finally:
            conn.close()
    return found


def since_label(ts: int | None, now: float) -> str:
    if not ts:
        return ""
    days = int((now - ts) // 86400)
    return "depuis aujourd'hui" if days <= 0 else "depuis hier" if days == 1 else f"depuis {days} jours"


def report(cards: list[dict], now: float | None = None) -> str:
    if not cards:
        return ""
    now = time.time() if now is None else now
    by_project: dict[str, list[dict]] = {}
    for card in cards:
        by_project.setdefault(os.path.normcase(str(card["folder"])), []).append(card)
    lines = [f"☀️ Projets UQAC qui attendent votre réponse ({len(by_project)}) :"]
    for group in sorted(by_project.values(), key=lambda g: min(c["since"] or now for c in g)):
        for card in group:
            when = since_label(card["since"], now)
            lines.append(f"- {project_name(card['folder'])} — {card['phase']} : {card['title']}"
                         + (f" ({when})" if when else ""))
            if card["comment"]:
                first = card["comment"].splitlines()[0]
                lines.append(f"  « {first[:160]}{'…' if len(first) > 160 else ''} »")
        lines.append(f"  Pour continuer : UQAC Projets → Reprendre, ou /uqac resume {group[0]['folder']}")
    return "\n".join(lines)


def main() -> int:
    text = report(waiting_cards(hermes_root()))
    sys.stdout.reconfigure(encoding="utf-8")
    print(text or '{"wakeAgent": false}')
    return 0


if __name__ == "__main__":
    sys.exit(main())
