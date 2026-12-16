"""Create the « Analyse approfondie » card of a project, assigned to the researcher profile.

Used by the project-kickoff skill instead of a long kanban_create tool call (the local model tends to
garble long tool arguments). The card starts ready, so a background worker picks it up within a minute.

Usage:
  python delegate_analysis.py --slug edison-battery --folder "D:/Github/hermesProject/edisonBattery" \
      --notebook nb_xxx --name "Edison Battery" --subject "..." [--goal "..."] [--brief "<Cadrage in one line>"]
Prints the result of `hermes kanban create --json` (the card id and status), or an error line.
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--slug", required=True)
    p.add_argument("--folder", required=True)
    p.add_argument("--notebook", default="(aucun)")
    p.add_argument("--name", required=True)
    p.add_argument("--subject", required=True)
    p.add_argument("--goal", default="Comprendre le sujet et décider de la suite")
    p.add_argument("--brief", default="", help="the kickoff Cadrage (grill-me synthesis), one line")
    p.add_argument("--assignee", default="researcher")
    a = p.parse_args()

    folder = a.folder.replace("\\", "/")
    body = (
        f"Projet {a.name}. Dossier : {folder}. Sujet : {a.subject}. Objectif : {a.goal}. "
        f"Notebook SourceBook : {a.notebook}. Tableau : {a.slug}. "
        + (f"Cadrage : {' '.join(a.brief.split())[:800]}. " if a.brief.strip() else "")
        + "Tu es le worker de cette carte : exécute la partie B du skill project-kickoff "
        "(recherche SourceBook, briefing audio, ANALYSIS.md, cartes des prochaines étapes)."
    )
    hermes = shutil.which("hermes") or "hermes"
    cmd = [
        hermes, "kanban", "--board", a.slug, "create", "Analyse approfondie",
        "--project", a.slug, "--assignee", a.assignee,
        "--workspace", f"dir:{folder}", "--skill", "project-kickoff",
        "--max-runtime", "2h", "--idempotency-key", f"kickoff-{a.slug}",
        "--body-file", "-", "--json",
    ]
    r = subprocess.run(cmd, input=body, capture_output=True, text=True, encoding="utf-8")
    out = (r.stdout or "").strip()
    try:
        card = json.loads(out)
        print(json.dumps({"ok": True, "id": card.get("id"), "status": card.get("status"),
                          "assignee": card.get("assignee"), "board": a.slug}, ensure_ascii=False))
    except Exception:
        print(json.dumps({"ok": False, "exit_code": r.returncode,
                          "output": (out or r.stderr or "")[-800:]}, ensure_ascii=False))
        sys.exit(1)


if __name__ == "__main__":
    main()
