"""The kanban board of a UQAC phase as the exact list of the process's steps, one card per step, in order.

Each card has a stable key (its idempotency key is ``<board>:<key>``) and the card before it as its parent, so
the board is a chain: finishing a card makes the next one « ready » (Hermes does it), and reopening a card sends
every card after it back to « todo » (Hermes does it too). The board is the source of truth for where a project
stands:

- ``done``: the step is finished (its result says how);
- ``ready``: the current step, the one to do now (only one, since the cards form a chain);
- ``blocked``: the current step waits for the user (a pause, or a Word review), kind ``needs_input``;
- ``todo``: a later step.

The cards have no assignee, so no agent runs them on its own (unless ``kanban.default_assignee`` is set in
Hermes's configuration: leave it empty). Comments on the current card hold the details of where the user stopped.

Uses Hermes's own kanban library, in the Hermes process (the plugin's tools and dashboard run there).
"""

from __future__ import annotations

import json
import re
import time
from typing import Any, Iterator
from contextlib import contextmanager

AUTHOR = "uqac"
# Cards of boards made before the chain, and the steps that replaced them (done when the old card was done).
LEGACY_CARDS = {"entree": ("documents", "revue", "depart"),
                # Phase 3 before its skill (0.0.45): its two first steps, now six; a done one carries over.
                "details": ("relecture",),
                "valider-details": ("besoins-portee",)}
# Old cards merged into one step (phase 1, 0.0.54: the project's name and folder, and its reference documents, are
# one step « initialisation »): the new card is done when every old one was done; the old cards are archived.
MERGED_CARDS = {"initialisation": ("nom-dossier", "documents")}


class KanbanUnavailable(RuntimeError):
    """Hermes's kanban library cannot be loaded (not running inside Hermes)."""


def _api():
    try:
        from hermes_cli import kanban_db as kdb
        from hermes_cli import kanban_db_connect as kdbc
    except Exception as exc:  # outside Hermes, or a Hermes without kanban
        raise KanbanUnavailable(f"Hermes kanban library not available: {exc}") from exc
    return kdb, kdbc


@contextmanager
def _conn(slug: str) -> Iterator[Any]:
    _kdb, kdbc = _api()
    with kdbc.connect_closing(board=slug) as conn:
        yield conn


def _key_of(slug: str, task: Any) -> str:
    key = getattr(task, "idempotency_key", None) or ""
    if key.startswith(f"{slug}:"):
        return key[len(slug) + 1:]
    for line in (getattr(task, "body", None) or "").splitlines():  # cards made by hand keep « Carte : <key> »
        if line.startswith("Carte : "):
            return line[len("Carte : "):].strip()
    return ""


def _milestone_of(task: Any) -> int:
    """« Jalon : <n> » in a task of the execution's board (0: work across the milestones)."""
    m = re.search(r"(?m)^Jalon : (\d+)", getattr(task, "body", None) or "")
    return int(m.group(1)) if m else 0


def _chain(conn: Any, slug: str) -> list[dict[str, Any]]:
    """The board's cards in process order: follow the parent links, else creation order."""
    kdb, _ = _api()
    tasks = kdb.list_tasks(conn, limit=500, order_by="created")
    by_id = {t.id: t for t in tasks}
    links = [(r[0], r[1]) for r in conn.execute("SELECT parent_id, child_id FROM task_links").fetchall()
             if r[0] in by_id and r[1] in by_id]
    parents: dict[str, list[str]] = {}
    for parent, child in links:
        parents.setdefault(child, []).append(parent)
    order: list[str] = []
    placed: set[str] = set()
    remaining = [t.id for t in tasks]
    while remaining:  # a card goes after all its parents; ties keep creation order
        progress = False
        for tid in list(remaining):
            if all(p in placed for p in parents.get(tid, [])):
                order.append(tid)
                placed.add(tid)
                remaining.remove(tid)
                progress = True
                break
        if not progress:  # a cycle made by hand: keep creation order
            order.extend(remaining)
            break
    return [{"id": t.id, "key": _key_of(slug, t), "title": t.title, "status": t.status,
             "result": t.result or "", "block_kind": getattr(t, "block_kind", None),
             "completed_at": getattr(t, "completed_at", None), "milestone": _milestone_of(t),
             "parents": parents.get(t.id, [])} for t in (by_id[i] for i in order)]


def _set_status(conn: Any, task_id: str, status: str) -> None:
    """A direct status write (todo ↔ ready, done → ready), as the kanban page does for a drag and drop."""
    kdb, _ = _api()
    with kdb.write_txn(conn):
        prev = conn.execute("SELECT status FROM tasks WHERE id = ?", (task_id,)).fetchone()
        if prev is None or prev[0] == status:
            return
        conn.execute("UPDATE tasks SET status = ?, claim_lock = NULL, claim_expires = NULL, worker_pid = NULL "
                     "WHERE id = ?", (status, task_id))
        conn.execute("INSERT INTO task_events (task_id, run_id, kind, payload, created_at) VALUES (?, NULL, 'status', ?, ?)",
                     (task_id, json.dumps({"status": status, "requested_status": status}), int(time.time())))
        if prev[0] in ("done", "archived") and status not in ("done", "archived"):
            kdb.invalidate_descendants_for_parent_reopen(conn, task_id, author=AUTHOR)


def _force_done(conn: Any, task_id: str, result: str) -> None:
    """Mark a card done even when an earlier card is not (a board taken over from before the chain)."""
    kdb, _ = _api()
    if not kdb.complete_task(conn, task_id, result=result, force=True):
        _set_status(conn, task_id, "done")
        kdb.edit_task(conn, task_id, result=result)


def _normalize(conn: Any, chain: list[dict[str, Any]]) -> None:
    """One current step: the first card not done is ready (or blocked: waiting for the user); later open
    cards, ready or blocked, are todo (a step added at the head of a started board, e.g. « sourcebook »)."""
    seen_open = False
    for card in chain:
        if card["status"] in ("done", "archived"):
            continue
        if not seen_open:
            if card["status"] in ("todo", "triage"):
                _set_status(conn, card["id"], "ready")
            seen_open = True
        elif card["status"] in ("ready", "blocked"):  # a step added before the current one: only one is open
            _set_status(conn, card["id"], "todo")


def ensure_board(slug: str, cards: list[dict[str, str]], body_for) -> str:
    """Make the board hold every card of *cards* (agents/phases.yaml), chained in that order, plus the cards
    added during the phase (revisions) after them. Migrates a board made before the chain. Safe to repeat."""
    kdb, _ = _api()
    created = linked = migrated = 0
    with _conn(slug) as conn:
        chain = _chain(conn, slug)
        by_key = {c["key"]: c for c in chain if c["key"]}
        spec_keys = [c["key"] for c in cards]
        # Old cards replaced by several steps: the new steps take their state, the old card is archived.
        done_legacy = {old for old in LEGACY_CARDS if old in by_key and by_key[old]["status"] == "done"}
        previous = None
        for card in cards:
            existing = by_key.get(card["key"])
            if existing is None:
                tid = kdb.create_task(conn, title=card["title"], body=body_for(card), created_by=AUTHOR,
                                      idempotency_key=f"{slug}:{card['key']}",
                                      parents=[previous] if previous else [], board=slug)
                created += 1
                olds = [by_key[o] for o in MERGED_CARDS.get(card["key"], ()) if o in by_key]
                if (any(card["key"] in LEGACY_CARDS[old] for old in done_legacy)
                        or (olds and all(o["status"] == "done" for o in olds))):
                    _force_done(conn, tid, "Repris de l'ancien tableau.")
                    migrated += 1
                existing = {"id": tid, "parents": [previous] if previous else []}
            elif previous and previous not in existing["parents"]:
                kdb.link_tasks(conn, previous, existing["id"])
                linked += 1
            previous = existing["id"]
        merged = [old for new, olds in MERGED_CARDS.items() if new in spec_keys for old in olds]
        for old in [*LEGACY_CARDS, *merged]:
            if old in by_key and old not in spec_keys and by_key[old]["status"] != "archived":
                kdb.archive_task(conn, by_key[old]["id"])
        # Cards added during the phase (revisions), not in the list: they stay after it, in their order. A card
        # the agent made as a sub-task of a step (a parent of a later card) is already in the chain: linking it
        # after the last step would make a cycle, so it stays where it is.
        extra = [c for c in _chain(conn, slug) if c["key"] not in spec_keys and c["status"] != "archived"]
        for card in extra:
            if previous and previous not in card["parents"] and card["id"] != previous:
                if card["parents"]:
                    previous = card["id"]
                    continue
                try:
                    kdb.link_tasks(conn, previous, card["id"])
                except ValueError:  # « would create a cycle »: a sub-task feeding an earlier step
                    continue
                linked += 1
            previous = card["id"]
        _normalize(conn, _chain(conn, slug))
    parts = [f"{created} card(s) created" if created else "", f"{linked} link(s) added" if linked else "",
             f"{migrated} card(s) taken over from the old board" if migrated else ""]
    return ", ".join(p for p in parts if p) or "up to date"


def board(slug: str) -> list[dict[str, Any]]:
    """The cards in process order, with the last comments of the current card."""
    kdb, _ = _api()
    with _conn(slug) as conn:
        chain = [c for c in _chain(conn, slug) if c["status"] != "archived"]
        current = next((c for c in chain if c["status"] != "done"), None)
        if current is not None:
            current["current"] = True
            current["comments"] = [f"{time.strftime('%Y-%m-%d %H:%M', time.localtime(c.created_at))} — {c.body}"
                                   for c in kdb.list_comments(conn, current["id"])[-3:]]
    return chain


def _find(conn: Any, slug: str, key: str) -> tuple[list[dict[str, Any]], dict[str, Any] | None]:
    chain = [c for c in _chain(conn, slug) if c["status"] != "archived"]
    return chain, next((c for c in chain if c["key"] == key), None)


def _missing(chain: list[dict[str, Any]], key: str) -> str:
    return f"✗ No card « {key} » on this board. Its cards: {', '.join(c['key'] for c in chain if c['key'])}."


def done(slug: str, key: str, summary: str = "") -> str:
    """Finish a step; the next card becomes the current one."""
    kdb, _ = _api()
    with _conn(slug) as conn:
        chain, card = _find(conn, slug, key)
        if card is None:
            return _missing(chain, key)
        if card["status"] == "done":
            return f"✓ « {card['title']} » was already done."
        earlier = next((c for c in chain[:chain.index(card)] if c["status"] not in ("done", "archived")), None)
        if earlier is not None:
            return (f"✗ « {card['title']} » comes after « {earlier['title']} » ({earlier['key']}), which is not done: "
                    "the steps are done in order. Finish that step first (or note this one's progress with card_note).")
        if card["status"] == "blocked":
            kdb.unblock_task(conn, card["id"])
        if not kdb.complete_task(conn, card["id"], result=summary or "Terminé", force=True):
            return f"✗ Hermes refused to finish « {card['title']} » (status {card['status']})."
        kdb.recompute_ready(conn)
        nxt = next((c for c in _chain(conn, slug) if c["status"] not in ("done", "archived")), None)
    return (f"✓ « {card['title']} » is done."
            + (f" Current step: « {nxt['title']} » ({nxt['key']})." if nxt else " Every step of the phase is done."))


def _not_yet(chain: list[dict[str, Any]], card: dict[str, Any]) -> str:
    """The refusal when *card* comes after the current step, or "" when it is the current one."""
    now = next((c for c in chain if c["status"] not in ("done", "archived")), None)
    if now is None or now["id"] == card["id"]:
        return ""
    return f"✗ « {card['title']} » is a later step: the current step is « {now['title']} » ({now['key']}). Nothing changed."


def wait(slug: str, key: str, reason: str) -> str:
    """The current step waits for the user (a pause, a Word review): blocked, kind needs_input."""
    kdb, _ = _api()
    with _conn(slug) as conn:
        chain, card = _find(conn, slug, key)
        if card is None:
            return _missing(chain, key)
        if card["status"] == "done":
            return f"✗ « {card['title']} » is done: reopen it first (card_reopen) to wait on it."
        later = _not_yet(chain, card)
        if later:
            return later
        if card["status"] == "blocked":
            kdb.add_comment(conn, card["id"], AUTHOR, f"En attente de l'usager : {reason}")
            return f"✓ « {card['title']} » already waits for the user; reason added."
        if card["status"] == "todo":
            _set_status(conn, card["id"], "ready")
        kdb.block_task(conn, card["id"], reason=f"En attente de l'usager : {reason}", kind="needs_input")
    return f"✓ « {card['title']} » waits for the user: {reason}"


def start(slug: str, key: str, note: str = "") -> str:
    """Work on a step again after a wait (it was blocked): back to ready."""
    kdb, _ = _api()
    with _conn(slug) as conn:
        chain, card = _find(conn, slug, key)
        if card is None:
            return _missing(chain, key)
        if card["status"] == "done":
            return f"✗ « {card['title']} » is done: to do it again, reopen it (card_reopen)."
        later = _not_yet(chain, card)
        if later:
            return later
        if card["status"] == "blocked":
            kdb.unblock_task(conn, card["id"])
        elif card["status"] == "todo":
            _set_status(conn, card["id"], "ready")
        if note:
            kdb.add_comment(conn, card["id"], AUTHOR, note)
    return f"✓ « {card['title']} » is the current step."


def note(slug: str, key: str, text: str) -> str:
    kdb, _ = _api()
    with _conn(slug) as conn:
        chain, card = _find(conn, slug, key)
        if card is None:
            return _missing(chain, key)
        kdb.add_comment(conn, card["id"], AUTHOR, text)
    return f"✓ Comment added to « {card['title']} »."


def reopen(slug: str, key: str, reason: str = "") -> str:
    """Restart from a finished step: it becomes the current step, every later step goes back to todo."""
    kdb, _ = _api()
    with _conn(slug) as conn:
        chain, card = _find(conn, slug, key)
        if card is None:
            return _missing(chain, key)
        current = next((c for c in chain if c["status"] not in ("done", "archived")), None)
        if card["status"] != "done":
            if current is not None and current["id"] != card["id"]:
                return (f"✗ « {card['title']} » is a later step, not started yet: finish « {current['title']} » "
                        "first, or reopen an earlier step.")
            return f"✓ « {card['title']} » is already the current step."
        _set_status(conn, card["id"], "ready")
        kdb.add_comment(conn, card["id"], AUTHOR, f"Reprise à cette étape{f' : {reason}' if reason else ''}.")
        later = [c["title"] for c in chain[chain.index(card) + 1:] if c["status"] in ("done", "ready", "blocked")]
    return (f"✓ Restarting at « {card['title']} »."
            + (f" Back to todo: {', '.join(later)}." if later else ""))


def reset(slug: str) -> int:
    """Archive every card of the board (a phase restarted from zero); ensure_board then makes fresh cards. Returns
    how many cards were archived."""
    kdb, _ = _api()
    with _conn(slug) as conn:
        cards = [c for c in _chain(conn, slug) if c["status"] != "archived"]
        for card in cards:
            kdb.archive_task(conn, card["id"])
    return len(cards)


def add(slug: str, key: str, title: str, body: str) -> str:
    """Add a step at the end of the chain (a revision of the deliverable, for example)."""
    kdb, _ = _api()
    with _conn(slug) as conn:
        chain = [c for c in _chain(conn, slug) if c["status"] != "archived"]
        if any(c["key"] == key for c in chain):
            return f"✓ « {key} » is already on the board."
        last = chain[-1]["id"] if chain else None
        kdb.create_task(conn, title=title, body=body, created_by=AUTHOR, idempotency_key=f"{slug}:{key}",
                        parents=[last] if last else [], board=slug)
        _normalize(conn, _chain(conn, slug))
    return f"✓ Step « {title} » ({key}) added at the end of the board."


# --- The board of the execution's tasks (phase 5): the backlog, one card per task --------------------------------

def put_tasks(slug: str, tasks: list[dict[str, Any]]) -> dict[str, int]:
    """Create or update tasks: {id, title, body, milestone, after: [ids] or None, done: bool or None, result, note}.
    A new task follows « after », else the one before it: the milestones' tasks form one chain, those across the
    milestones (0) another. The caller has checked them (uqac_agent.task_board). Safe to repeat."""
    kdb, _ = _api()
    count = {"created": 0, "changed": 0}
    with _conn(slug) as conn:
        chain = [c for c in _chain(conn, slug) if c["status"] != "archived"]
        by_key = {c["key"]: c for c in chain if c["key"]}
        last = {bool(c["milestone"]): c["id"] for c in chain}
        for task in tasks:
            card, stream = by_key.get(task["id"]), bool(task["milestone"])
            if card is None:
                after = task.get("after")
                parents = [by_key[k]["id"] for k in after] if after is not None else [last[stream]] if stream in last else []
                tid = kdb.create_task(conn, title=task["title"], body=task["body"], created_by=AUTHOR,
                                      idempotency_key=f"{slug}:{task['id']}", parents=parents, board=slug)
                by_key[task["id"]] = card = {"id": tid, "status": "todo", "parents": parents}
                last[stream] = tid
                count["created"] += 1
            else:
                edits = {k: task[k] for k in ("title", "body") if task.get(k)}
                if edits:
                    kdb.edit_task(conn, card["id"], **edits)
                count["changed"] += 1
            if task.get("done") is True:
                if card["status"] != "done":  # real work does not always follow the planned order
                    _force_done(conn, card["id"], task.get("result") or "Terminée")
                elif task.get("result"):
                    kdb.edit_task(conn, card["id"], result=task["result"])
                card["status"] = "done"
            elif task.get("done") is False and card["status"] == "done":
                _set_status(conn, card["id"], "ready")
                card["status"] = "ready"
            if task.get("note"):
                kdb.add_comment(conn, card["id"], AUTHOR, task["note"])
        kdb.recompute_ready(conn)
    return count


def tasks(slug: str) -> list[dict[str, Any]]:
    """The tasks of the execution, in order, each with its last comment."""
    kdb, _ = _api()
    with _conn(slug) as conn:
        chain = [c for c in _chain(conn, slug) if c["status"] != "archived"]
        for card in chain:
            card["comments"] = [c.body for c in kdb.list_comments(conn, card["id"])[-1:]]
    return chain
