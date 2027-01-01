"""The automatic checks: ``python testing/launch.py check [name…]``. Each runs in a new empty sandbox.

To add one, write a function decorated with ``@check`` that takes the sandbox and uses ``expect``. Its name is what
``check <name>`` runs, its docstring what the report says it proves.
"""
from __future__ import annotations

import contextlib
import io
import json
import os
import re
import runpy
import shutil
import sys
import time
import traceback
import zipfile
from pathlib import Path
from typing import Any, Callable

import guard
from sandbox import API_PREFIX, REPO, Sandbox

CHECKS: dict[str, Callable[[Sandbox], None]] = {}
TOOL = "uqac_project"


def check(function: Callable[[Sandbox], None]) -> Callable[[Sandbox], None]:
    CHECKS[function.__name__] = function
    return function


def expect(condition: Any, message: str, seen: Any = "") -> None:
    if not condition:
        raise AssertionError(f"{message}\n--- got ---\n{str(seen)[:3000]}" if seen != "" else message)


def has(text: str, *wanted: str) -> str:
    for part in wanted:
        expect(part in text, f"missing « {part} »", text)
    return text


def ok(answer: str) -> str:
    """A tool answer in which nothing failed: the tools mark each failed line with ✗."""
    expect(not any(line.lstrip().startswith("✗") for line in answer.splitlines()), "the answer has a ✗ line", answer)
    expect("✓" in answer, "the answer has no ✓ line", answer)
    return answer


def get(sb: Sandbox, path: str, /, **query: Any) -> dict[str, Any]:
    reply = sb.api("GET", path, query=query or None)
    expect(reply["status"] == 200, f"GET {path} answered {reply['status']}", reply["body"])
    return reply["body"]


def post(sb: Sandbox, path: str, body: dict[str, Any], status: int = 200, code: str = "") -> dict[str, Any]:
    reply = sb.api("POST", path, body=body)
    expect(reply["status"] == status, f"POST {path} answered {reply['status']}, not {status}", reply["body"])
    if code:
        expect(reply["body"]["error"]["code"] == code, f"the error code is not {code}", reply["body"])
    return reply["body"]


def cards(sb: Sandbox, project: dict[str, Any], phase: int) -> list[dict[str, Any]]:
    return get(sb, f"/workspace/{project['id']}/phases")["phases"][phase - 1]["cards"]


def finish_step(sb: Sandbox, folder: str, card: str) -> str:
    """A step done as the agent does it: its summaries, then the user's answer."""
    ok(sb.tool(TOOL, {"action": "step_summary", "project": folder, "card": card, "summary": "Fait.", "audio": "C'est fait."}))
    return ok(sb.tool(TOOL, {"action": "card_done", "project": folder, "card": card, "summary": "Fait.",
                             "gate": sb.agent.GATE_ACCEPT}))


# --- The plugin as Hermes loads it ------------------------------------------------------------------------

@check
def registration(sb: Sandbox) -> None:
    """The plugin registers /uqac and its two tools, every declared action is handled, one version everywhere."""
    expect(set(sb.context.commands) == {"uqac"}, "commands", sb.context.commands)
    expect(set(sb.context.tools) == {"uqac_setup", TOOL}, "tools", list(sb.context.tools))
    for action in sb.context.tools[TOOL]["schema"]["parameters"]["properties"]["action"]["enum"]:
        answer = sb.tool(TOOL, {"action": action, "project": "nowhere"})
        expect(isinstance(answer, str) and not answer.startswith("Unknown action"), f"action {action}", answer)
    has(sb.tool(TOOL, {"action": "nonsense"}), "Unknown action")
    versions = {name: re.search(r'(?m)^\s*"?version"?\s*:\s*"?([\d.]+)', (REPO / name).read_text(encoding="utf-8")).group(1)
                for name in ("plugin.yaml", "dashboard/manifest.json", "agents/uqac/distribution.yaml")}
    expect(len(set(versions.values())) == 1, "the plugin and its agent must have one version", versions)


@check
def isolation(sb: Sandbox) -> None:
    """Writing outside the sandbox, starting a program and reaching the network are refused."""
    import socket
    import sqlite3
    import subprocess
    import sys
    outside = REPO / "must-not-exist.tmp"
    attempts = {"write": lambda: outside.write_text("x"), "folder": lambda: outside.mkdir(),
                "database": lambda: sqlite3.connect(outside),
                "program": lambda: subprocess.run([sys.executable, "--version"]),
                "network": lambda: socket.create_connection(("example.com", 80), timeout=2)}
    for name, attempt in attempts.items():
        try:
            attempt()
        except PermissionError:
            continue
        raise AssertionError(f"{name} was not refused")
    expect(not outside.exists(), "a file was written in the repository")


@check
def commands(sb: Sandbox) -> None:
    """/uqac: help, chats refused, and the agent replies that newProject, resume and init start."""
    has(sb.command("/uqac help")["answer"], "/uqac init", "/uqac newProject", "/uqac resume")
    refused = sb.command("/uqac init", platform="telegram")
    expect(not refused["agent_prompts"] and "seulement" in refused["answer"], "a messaging chat must be refused", refused)
    for word in ("newProject", "nouveau"):
        started = sb.command(f"/uqac {word}")
        expect(len(started["agent_prompts"]) == 1, f"/uqac {word} starts one agent reply", started)
    elsewhere = sb.command("/uqac newProject", agent="default")
    expect(not elsewhere["agent_prompts"], "newProject works only with the uqac agent", elsewhere)
    project = sb.new_project()
    has(sb.command(f"/uqac resume {project['folder']}")["agent_prompts"][0], '"action": "resume"', "Projet test")
    has(sb.command("/uqac resume C:\\nowhere")["answer"], "n'est pas un dossier de projet UQAC")
    has(sb.command("/uqac status")["answer"], "uqac-project-management", "memory-wiki")


@check
def setup(sb: Sandbox) -> None:
    """/uqac init on a Hermes without the agent: the missing items are listed, others and failures are reported."""
    sb.reset(agent_installed=False)
    started = sb.command("/uqac init")
    expect(started["agent_prompts"] and "uqac_setup" in started["agent_prompts"][0], "init starts the setup", started)
    listing = has(sb.tool("uqac_setup", {"action": "list"}), "item « uqac »", "memory-wiki", "sourcebook", "clarify")
    form = listing.split("Instructions:")[0]
    expect(form.count("- item «") <= sb.agent.CLARIFY_MAX or "Form 2" in form, "at most 5 questions per form", listing)
    has(sb.tool("uqac_setup", {"action": "install", "items": ["some-other-plugin"]}), "Refused", "Nothing was installed")
    has(sb.tool("uqac_setup", {"action": "install", "items": []}), "Nothing to install")
    has(sb.command("/uqac newProject")["answer"], "agent uqac")
    page = get(sb, "/setup")
    expect(any(a["name"] == "uqac" and a.get("missing") for a in page["agents"]), "the page shows the agent missing", page)

    # Hermes checked before the plugin was updated: the page goes by the commit installed now.
    home, old, new = Path(sb.info()["hermes_home"]), "a" * 40, "b" * 40
    log = home / "plugins" / "uqac-project-management" / ".git" / "logs" / "HEAD"
    log.parent.mkdir(parents=True)
    (home / "plugin-update-checks").mkdir()
    for installed, latest, wanted in ((old, new, True), (new, new, False), (new, "c" * 40, None)):
        log.write_text(f"{old} {installed} Labo <labo@example.org> 1798570000 -0500\treset: moving\n", encoding="utf-8")
        (home / "plugin-update-checks" / "results.json").write_text(json.dumps([{
            "name": "uqac-project-management", "current": old, "latest": latest, "update_available": True}]), encoding="utf-8")
        plugin = next(p for a in get(sb, "/setup")["agents"] for p in a["plugins"] if p["uqac"])
        expect((plugin["revision"], plugin["update_available"]) == (installed[:7], wanted), "the update shown", plugin)


# --- A project from its creation to its deletion -------------------------------------------------------------

@check
def new_project(sb: Sandbox) -> None:
    """create: folders, AGENTS.md, the phase 1 board, the projects list; bad names and folders create nothing."""
    project = sb.new_project("Labo : été")
    ok(project["report"])
    root = Path(project["folder"])
    has((root / "AGENTS.md").read_text(encoding="utf-8"), "# Labo : été", "Type : UQAC", "Phase courante : 1")
    for folder in sb.agent.PHASE_FOLDERS:
        expect((root / folder / "userreference").is_dir() and (root / folder / "userfileinput").is_dir(), folder)
    board = cards(sb, project, 1)
    expect([c["key"] for c in board] == [c["key"] for c in sb.agent._phase_cards(1)], "the board follows phases.yaml", board)
    expect(board[0]["current"] and board[1]["status"] == "todo", "the first step is the current one", board)
    has(sb.tool(TOOL, {"action": "list_projects"}), "Labo : été")
    for name, parent in (("Labo : été", str(sb.work)), ("", str(sb.work)), ("X", ""), ("X", "relative"),
                         ("X", str(sb.work / "missing"))):
        has(sb.tool(TOOL, {"action": "create", "name": name, "parent": parent}), "Nothing created")
    has(sb.tool(TOOL, {"action": "resume", "project": str(sb.work)}), "✗")


@check
def step_gate(sb: Sandbox) -> None:
    """A step ends only with its summaries and the user's answer, in one question; then the next one becomes current."""
    project = sb.new_project()
    folder, agent = project["folder"], sb.agent
    done = {"action": "card_done", "project": folder, "card": "initialisation", "summary": "Fait."}
    has(sb.tool(TOOL, {**done, "gate": agent.GATE_ACCEPT}), "✗", "step_summary")
    ok(sb.tool(TOOL, {"action": "step_summary", "project": folder, "card": "initialisation", "summary": "Fait.",
                      "audio": "C'est fait."}))
    for answer in ("", agent.REVIEW_FIX, agent.GATE_BACK, agent.GATE_PAUSE):
        has(sb.tool(TOOL, {**done, "gate": answer}), "✗ Étape non terminée")
    has(sb.tool(TOOL, {**done, "action": "card_gate", "gate": agent.REVIEW_FIX}), "✗", "step_summary")
    expect(cards(sb, project, 1)[0]["status"] != "done", "the step must still be open")
    ok(sb.tool(TOOL, {"action": "card_gate", "project": folder, "card": "initialisation", "gate": agent.GATE_BACK,
                      "summary": "Ajouter un document"}))
    finish_step(sb, folder, "initialisation")
    board = cards(sb, project, 1)
    expect(board[0]["status"] == "done" and board[1]["current"], "the next step is current", board)
    log = next((Path(folder) / "1-fiche-initiative" / "userreference").glob("*Passages-etapes.md"))
    has(log.read_text(encoding="utf-8"), agent.GATE_BACK, agent.GATE_ACCEPT)
    audio = get(sb, f"/workspace/{project['id']}/audio", phase=1, number=1, card="initialisation")
    expect(audio["mime"] == "audio/mpeg" and audio["size"] > 0, "the recording plays", audio)


@check
def gate_shows_summary(sb: Sandbox) -> None:
    """step_summary gives the whole question to ask, the written summary in it as plain text."""
    project = sb.new_project()
    summary = "**Fait** : `note.md` lue.\n- Un point\n\n| Option | Avis |\n|---|---|\n| S1 | Oui |"
    answer = ok(sb.tool(TOOL, {"action": "step_summary", "project": project["folder"], "card": "initialisation",
                               "summary": summary, "audio": "C'est fait."}))
    question = answer.split("-----\n")[1]
    has(question, "Fait : note.md lue.", "• Un point", "• S1 — Oui", "Étape 1 : " + sb.agent.GATE_QUESTION)
    expect("**" not in question and "|" not in question and "`" not in question, "plain text only", question)
    has((REPO / "agents" / "uqac" / "SOUL.md").read_text(encoding="utf-8"), "toujours en français")
    has(sb.tool(TOOL, {"action": "resume", "project": project["folder"]}), "toujours à l'usager en français")


@check
def phase_summaries(sb: Sandbox) -> None:
    """A finished phase is told aloud as a whole before the next one starts; the page plays it and shows the approval."""
    project = sb.new_project()
    folder, view = project["folder"], f"/workspace/{project['id']}"
    told = {"action": "phase_summary", "project": folder, "phase": 1, "summary": "La phase en bref.", "audio": "Voici la phase."}
    ok(sb.tool(TOOL, {"action": "write_fiche", "project": folder, "fiche": sb.sample("fiche"), "short_title": "Labo"}))
    has(sb.tool(TOOL, told), "✗", "n'est pas terminée")
    has(sb.tool(TOOL, {**told, "audio": ""}), "✗")
    for card in cards(sb, project, 1):
        last = finish_step(sb, folder, card["key"]) if card["key"] != "approbation" else ok(sb.tool(TOOL, {
            "action": "card_done", "project": folder, "card": "approbation", "summary": "Fiche approuvée.",
            "gate": "Approuver", "audio": "Vous avez approuvé la fiche."}))
        expect(("phase_summary" in last) is (card["key"] == "approbation"), "asked after the last step only", last)
    written = sorted((Path(folder) / "1-fiche-initiative" / "audio").glob("*-approbation-resume.md"))
    expect(len(written) == 1, "the approval step has its written summary too", written)
    has(written[0].read_text(encoding="utf-8"), "**Décision** : Approuver", "Fiche approuvée.", "Vous avez approuvé la fiche.")
    has(sb.tool(TOOL, {"action": "start_phase", "project": folder, "phase": 2}), "✗", "phase_summary")
    has(sb.tool(TOOL, {"action": "resume", "project": folder}), "Phases terminées sans résumé de phase")
    # a step closed without its written summary is listed at each resume, then made without a question
    expect("sans résumé écrit ou audio" not in sb.tool(TOOL, {"action": "resume", "project": folder}), "nothing lacks yet")
    written[0].unlink()
    has(sb.tool(TOOL, {"action": "resume", "project": folder}), "sans résumé écrit ou audio", "[approbation]")
    ok(sb.tool(TOOL, told))
    ok(sb.tool(TOOL, {"action": "start_phase", "project": folder, "phase": 2}))
    has(sb.tool(TOOL, {"action": "resume", "project": folder}), "phase 1 · ", "[approbation]")
    late = ok(sb.tool(TOOL, {"action": "step_summary", "project": folder, "phase": 1, "card": "approbation",
                             "summary": "Fiche approuvée.", "audio": "Vous avez approuvé la fiche."}))
    expect("clarify" not in late and written[0].is_file(), "written, and no question for a step already done", late)
    expect("sans résumé écrit ou audio" not in sb.tool(TOOL, {"action": "resume", "project": folder}), "nothing lacks now")
    has((Path(folder) / "1-fiche-initiative" / "audio" / "00-phase.txt").read_text(encoding="utf-8"), "Résumé de la phase 1")
    expect("sans résumé de phase" not in sb.tool(TOOL, {"action": "resume", "project": folder}), "told once")
    page = get(sb, view + "/phases")
    expect(page["phases"][0]["audio"] and not page["phases"][1]["audio"], "the page knows the recording", page["phases"][0])
    first = page["summary"]["audio"][0]
    expect((first["number"], first["title"], first["text"]) == (0, "Résumé de la phase", "Voici la phase."), "listed first", first)
    expect(get(sb, view + "/audio", phase=1, number=0, card="phase")["size"] > 0, "it plays")
    expect(sb.api("GET", view + "/audio", query={"phase": 1, "number": 0, "card": "revue"})["status"] == 404, "0 is the phase only")
    # « Résumés » of « Avancement »: every written summary opens, and what a recording says when there is no other text
    step = page["phases"][0]["cards"][0]
    for path in (page["phases"][0]["summary_file"]["path"], step["summary_file"]["path"], first["file"].replace(".mp3", ".txt")):
        expect(get(sb, view + "/document", path=path)["text"].strip(), "a summary opens in the page", path)
    expect(page["summary"]["deliverables"][0]["statut"] == "Approuvée par vous", "the approval shows", page["summary"]["deliverables"])


def _finished_phase(sb: Sandbox, name: str = "Projet test") -> dict[str, Any]:
    """A project whose phase 1 is finished and summed up, with a note that has figures."""
    project = sb.new_project(name)
    folder = project["folder"]
    ok(sb.tool(TOOL, {"action": "write_fiche", "project": folder, "fiche": sb.sample("fiche"), "short_title": "Labo"}))
    sb.write(f"{folder}/1-fiche-initiative/userfileinput/note.md", "Budget demandé : 48000,00 $ pour 12 postes. Prévu en 2027.")
    for card in cards(sb, project, 1):
        if card["key"] == "approbation":
            ok(sb.tool(TOOL, {"action": "card_done", "project": folder, "card": "approbation", "summary": "Approuvée.",
                              "gate": "Approuver", "audio": "Vous avez approuvé la fiche."}))
        else:
            finish_step(sb, folder, card["key"])
    project["summed"] = ok(sb.tool(TOOL, {"action": "phase_summary", "project": folder, "phase": 1, "summary": "En bref.", "audio": "Voici."}))
    return project


def _scenes(letters: int = 300) -> list[dict[str, Any]]:
    """A scenario that is accepted; six narrations of *letters* characters: 300 make about 2 minutes."""
    said = ("Voici ce que la phase a donné, avec des mots simples pour tout le monde. " * 9)[:letters].strip()
    common = {"narration": said, "sources": ["userfileinput/note.md"]}
    return [{"kind": "titre", "titre": "Le projet en bref", "sous_titre": "Phase 1", "image": "a calm campus in winter", **common},
            {"kind": "points", "titre": "Le besoin", "points": ["Des postes trop vieux", "Une salle fermée"], **common},
            {"kind": "chiffres", "titre": "Le budget", "chiffres": [{"valeur": "48 000 $", "libelle": "demandés"}], **common},
            {"kind": "comparaison", "titre": "Les choix", "colonnes": [{"nom": "Louer", "points": ["Souple"]},
                                                                     {"nom": "Acheter", "points": ["Moins cher"], "retenue": True}], **common},
            {"kind": "decision", "titre": "La décision", "decision": "Acheter les postes", "raisons": [], **common},
            {"kind": "suite", "titre": "La suite", "points": ["Étudier les solutions"], "image": "an open road", **common}]


def _video(sb: Sandbox, project: dict[str, Any], action: str, **more: Any) -> str:
    return sb.tool(TOOL, {"action": f"video_{action}", "project": project["folder"], "phase": 1, **more})


def _render(sb: Sandbox, project: dict[str, Any], gate: str = "Approuver") -> dict[str, Any]:
    """Render to the end; the phase's video as the page gets it."""
    ok(sb.module("phase_video").start(Path(project["folder"]), 1, gate, wait=True))
    return get(sb, f"/workspace/{project['id']}/phases")["phases"][0]["video"]


@check
def video_offer(sb: Sandbox) -> None:
    """A phase video is offered once the phase is summed up, never before, and the next phase never waits for it."""
    fresh = sb.new_project("Pas finie")
    sb.renderer()
    for action in ("brief", "scenario", "render"):
        has(_video(sb, fresh, action, scenes=_scenes(), gate="Approuver"), "✗ La phase 1", "n'est pas terminée")
    expect(not (Path(fresh["folder"]) / "1-fiche-initiative" / "video").exists(), "nothing is written")
    expect(get(sb, f"/workspace/{fresh['id']}/phases")["phases"][0]["video"] is None, "no section for an unfinished phase")
    # phase 5: the steps of the first of three milestones are done, not those of the others
    root = Path(fresh["folder"])
    sb.agent.set_milestones(root, ["Un", "Deux", "Trois"])
    ok(sb.agent.start_phase(root, 5))
    board = sb.module("uqac_kanban")
    slug = sb.agent._board_slug_for(sb.agent._project_name(root), 5)
    for card in [c for c in sb.agent._board_cards(root, 5) if c.get("milestone") in (None, 0, 1)]:
        ok("✓ " + board.done(slug, card["key"], "Fait."))
    has(sb.tool(TOOL, {"action": "video_brief", "project": fresh["folder"], "phase": 5}), "n'est pas terminée")

    sb.renderer(False)
    project = _finished_phase(sb)
    has(project["summed"], "/uqac init video")
    again = {"action": "phase_summary", "project": project["folder"], "phase": 1, "summary": "En bref.", "audio": "Voici."}
    expect("init video" not in sb.tool(TOOL, again), "said once")
    sb.renderer()
    has(sb.tool(TOOL, again), "« Créer la vidéo »", "« Plus tard »", "« Pas pour cette phase »")
    ok(_video(sb, project, "status", gate="Plus tard"))
    has(sb.tool(TOOL, again), "« Créer la vidéo »")
    ok(_video(sb, project, "status", gate="Pas pour cette phase"))
    expect("Créer la vidéo" not in sb.tool(TOOL, again), "not offered again")
    has(_video(sb, project, "status", gate="Peut-être"), "✗")
    expect("Vidéos de présentation" not in sb.tool(TOOL, {"action": "resume", "project": project["folder"]}), "nor at resume")
    ok(sb.tool(TOOL, {"action": "start_phase", "project": project["folder"], "phase": 2}))
    # without any answer either; and the page can still ask
    other = _finished_phase(sb, "Sans réponse")
    ok(sb.tool(TOOL, {"action": "start_phase", "project": other["folder"], "phase": 2}))
    route = f"/workspace/{project['id']}/phase-video"
    post(sb, route, {"phase": 1})
    post(sb, route, {"phase": 2}, 409, "no_video")
    post(sb, route, {"phase": "x"}, 400, "bad_phase")
    has(sb.tool(TOOL, {"action": "resume", "project": project["folder"]}), "vient de demander sa vidéo dans la page")
    sb.renderer(False)
    has(post(sb, route, {"phase": 1}, 409)["error"]["message"], "/uqac init video")


@check
def video_scenario_checked(sb: Sandbox) -> None:
    """The scenario uses only this phase's documents and their figures, fits the slides, and needs the user's approval."""
    sb.renderer()
    project = _finished_phase(sb)
    folder = project["folder"]
    ok(sb.tool(TOOL, {"action": "write_fiche", "project": folder, "fiche": sb.sample("fiche"), "short_title": "Labo"}))
    sb.write(f"{folder}/2-dossier-opportunite/autre.md", "48 000")
    sb.write(f"{folder}/1-fiche-initiative/_archive/vieux.md", "48 000")
    listed = has(_video(sb, project, "brief"), "direction de l'UQAC", "À laisser de côté", "Labo_V2.docx", "userfileinput/note.md", "« À préciser »")
    expect(not re.search(r"Labo_V1|autre\.md|vieux\.md|image \(", listed), "only the latest documents of the phase", listed)

    def refused(change: Callable[[list[dict[str, Any]]], Any], *wanted: str) -> None:
        scenes = _scenes()
        change(scenes)
        has(_video(sb, project, "scenario", scenes=scenes), "✗", *wanted)
        expect(not (Path(folder) / "1-fiche-initiative" / "video" / "scenario.json").exists(), "nothing is kept")

    v1 = next(p.name for p in (Path(folder) / "1-fiche-initiative").glob("FI_*_V1.docx"))
    refused(lambda s: s[1].update(sources=["../2-dossier-opportunite/autre.md"]), "Scène 2", "autre.md")
    refused(lambda s: s[1].update(sources=[f"{folder}/2-dossier-opportunite/autre.md"]), "Scène 2", "autre.md")
    refused(lambda s: s[1].update(sources=["absent.md"]), "Scène 2", "absent.md")
    refused(lambda s: s[1].update(sources=[v1]), "Scène 2", v1)
    refused(lambda s: s[1].update(sources=[]), "Scène 2", "sources")
    refused(lambda s: s[1].update(points=["Un point"] * 9), "Scène 2", "« points » a 9", "2 à 5")
    refused(lambda s: s[1].update(titre="T" * 61), "Scène 2", "61 caractères", "60")
    refused(lambda s: s[2]["chiffres"][0].update(valeur="49 000 $"), "Scène 3", "« 49 000 »")
    refused(lambda s: s[4].update(narration="Il faudra compter 3,5 semaines de travail pour y arriver."), "Scène 5", "« 3,5 »")
    refused(lambda s: s[4].update(decision="Voir FI_Labo.docx"), "Scène 5", "nom de fichier")
    refused(lambda s: s[4].update(texte="perdu"), "Scène 5", "texte")
    refused(lambda s: s[0].update(image="2 people"), "Scène 1", "image")
    refused(lambda s: s.pop(), "dernière")
    has(_video(sb, project, "scenario", scenes="pas une liste"), "✗")
    has(_video(sb, project, "render", gate="Approuver"), "✗", "Pas encore de scénario")
    asked = ok(_video(sb, project, "scenario", scenes=json.dumps(_scenes())))
    has(asked, "48 000 $", "(retenue)", "Narration : Voici", "Sources : userfileinput/note.md", "Microsoft", "« Approuver »", "« Corriger »")
    has(_video(sb, project, "render"), "✗", "n'a pas approuvé")
    has(_video(sb, project, "render", gate="Corriger"), "✗", "n'a pas approuvé")
    kept = Path(folder) / "1-fiche-initiative" / "video" / "scenario.json"
    changed = json.loads(kept.read_text(encoding="utf-8"))
    changed["scenes"][0]["titre"] = "Autre chose"
    kept.write_text(json.dumps(changed), encoding="utf-8")
    has(_video(sb, project, "render", gate="Approuver"), "✗", "a changé")


@check
def video_rendered(sb: Sandbox) -> None:
    """The video lasts 2 to 3 minutes, in one voice, in numbered versions; a failure or an interruption is told."""
    sb.renderer()
    project = _finished_phase(sb)
    folder, view = Path(project["folder"]) / "1-fiche-initiative" / "video", f"/workspace/{project['id']}"
    module, audio = sb.module("phase_video"), sb.module("step_audio")
    ok(_video(sb, project, "scenario", scenes=_scenes()))
    sb.speech_rate = 8.7
    seen = _render(sb, project)
    expect(seen["stage"] == "echec" and "214 s" in seen["error"] and "scène 6 : 36 s" in seen["error"], "too long: refused", seen)
    expect(not any("render" in p for p in sb.programs) and not list(folder.glob("*.mp4")), "before the rendering", sb.programs)
    has(sb.tool(TOOL, {"action": "resume", "project": project["folder"]}), "la vidéo a échoué")

    sb.speech_rate = 15.5
    seen = _render(sb, project, "")  # approved already
    name = seen["file"]["name"]
    expect(re.fullmatch(r"\d{8}_FI_Presentation_V1\.mp4", name) and 120 <= seen["file"]["seconds"] <= 180, "V1", seen)
    expect((folder / name).with_suffix(".json").is_file() and not seen["file"]["outdated"] and not seen["warnings"], "its scenario", seen)
    post(sb, view + "/open", {"what": "file", "path": seen["file"]["path"]})
    expect(guard.calls[-1]["kind"] == "open" and name in str(guard.calls[-1]), "« Regarder » opens it", guard.calls[-1])

    # the first voice fails at the fourth scene, both times: everything is said again by the next one
    said = {"edge": 0, "hermes": 0}
    first = audio._edge

    def edge(text: str, out: Path) -> None:
        said["edge"] += 1
        if said["edge"] % 4 == 0:
            raise RuntimeError("coupure")
        first(text, out)

    def hermes(text: str, out: Path) -> None:
        said["hermes"] += 1
        first(text, out)

    audio._edge, audio._hermes = edge, hermes
    audio.voice_setting = lambda: {}
    paths, instead, errors = audio.record_all([s["narration"] for s in _scenes()], sb.work)
    expect(len(paths) == 6 and said == {"edge": 8, "hermes": 6} and len(errors) == 2, "one voice for all", (said, errors))
    audio.voice_setting = lambda: {"provider": "local", "voice": "maison"}
    audio._server = lambda text, out: (_ for _ in ()).throw(RuntimeError("serveur arrêté"))
    audio._edge = first
    seen = _render(sb, project)
    expect(seen["file"]["version"] == 2 and "serveur arrêté" in seen["warnings"][0] and "voix Edge" in seen["warnings"][0], "V2, and told", seen)
    expect((folder / name).is_file(), "V1 stays")

    sb.program_fails = "render"
    seen = _render(sb, project)
    expect(seen["stage"] == "echec" and "panne simulée" in seen["error"] and seen["file"]["version"] == 2, "failure told", seen)
    expect(len(list(folder.glob("*.mp4"))) == 2 and not list(folder.glob("*.part")), "no incomplete video", list(folder.iterdir()))
    sb.program_fails = ""
    audio._server = audio._edge = audio._hermes = audio._windows = _no_voice
    seen = _render(sb, project)
    expect(seen["stage"] == "echec" and "aucune voix" in seen["error"], "no voice: no video", seen)

    # Hermes stopped during a rendering: interrupted, and started again without a new approval
    state = json.loads((folder / "etat.json").read_text(encoding="utf-8"))
    (folder / "etat.json").write_text(json.dumps({**state, "stage": "rendu"}), encoding="utf-8")
    expect(get(sb, view + "/phases")["phases"][0]["video"]["stage"] == "interrompue", "read as interrupted")
    has(_video(sb, project, "status"), "interrompue", "sans nouvel accord")
    audio._edge = first
    # another rendering holds the computer
    lock = module._OneAtATime().take()
    try:
        module._write(module._data_dir() / "video-en-cours.json", {"project": "Autre projet", "folder": "D:/autre", "phase": 3})
        has(_video(sb, project, "render"), "✗", "Autre projet", "phase 3")
    finally:
        lock.free()
    expect(_render(sb, project, "")["file"]["version"] == 3, "started again")

    # out of date: a new version of the deliverable, then a step reopened; still there
    ok(sb.tool(TOOL, {"action": "write_fiche", "project": project["folder"], "fiche": sb.sample("fiche"), "short_title": "Labo"}))
    seen = get(sb, view + "/phases")["phases"][0]["video"]
    expect(seen["file"]["outdated"] and seen["file"]["version"] == 3, "new version of the fiche", seen)
    has(_video(sb, project, "status"), "PAS À JOUR")
    ok(_video(sb, project, "scenario", scenes=_scenes()))
    expect(not _render(sb, project)["file"]["outdated"], "made again")
    sb.tool(TOOL, {"action": "card_reopen", "project": project["folder"], "card": "approbation"})
    seen = get(sb, view + "/phases")["phases"][0]["video"]
    expect(seen["file"]["outdated"] and seen["reopened"], "a step reopened", seen)
    refused = [c for c in guard.calls if c["kind"] not in ("open", "dialog")]
    expect(not refused, "no program and no network", refused)


@check
def video_text_in_page(sb: Sandbox) -> None:
    """The page shows a video's text; « Approuver » makes the video of exactly that text, « corriger » goes to the agent."""
    sb.renderer()
    project = _finished_phase(sb)
    view, route = f"/workspace/{project['id']}/phases", f"/workspace/{project['id']}/phase-video"

    def seen() -> dict[str, Any]:
        return get(sb, view)["phases"][0]["video"]

    expect(seen()["text"] is None, "no text yet")
    post(sb, route, {"phase": 1, "do": "approve", "sha": "x"}, 409, "no_video")
    post(sb, route, {"phase": 1, "do": "correct", "correction": "Plus court"}, 409, "no_video")
    post(sb, route, {"phase": 1})
    ok(_video(sb, project, "scenario", scenes=_scenes()))
    text = seen()["text"]
    expect(text["waiting"] and not text["made"] and seen()["offer"] == "" and len(text["slides"]) == 6, "it waits for the user", text)
    expect(text["slides"][2]["lines"] == ["Le budget", "• 48 000 $ : demandés"] and text["slides"][0]["narration"].startswith("Voici"), "every word", text)
    has(sb.tool(TOOL, {"action": "resume", "project": project["folder"]}), "attend l'approbation", "N'en écris pas un autre")
    has(post(sb, route, {"phase": 1}, 409)["error"]["message"], "attend déjà votre approbation")

    post(sb, route, {"phase": 1, "do": "correct", "correction": " "}, 409)
    post(sb, route, {"phase": 1, "do": "correct", "correction": "Enlever le budget"})
    has(sb.tool(TOOL, {"action": "resume", "project": project["folder"]}), "« Enlever le budget »", "video_brief")
    has(_video(sb, project, "brief"), "« Enlever le budget »", "48 000 $")
    scenes = _scenes()
    scenes[2]["titre"] = "Le budget demandé"
    ok(_video(sb, project, "scenario", scenes=scenes))
    expect(seen()["offer"] == "" and seen()["text"]["waiting"], "corrected: to approve again", seen())
    has(post(sb, route, {"phase": 1, "do": "approve", "sha": text["sha"]}, 409)["error"]["message"], "a changé")
    post(sb, route, {"phase": 1, "do": "approve"}, 409)
    post(sb, route, {"phase": 1, "do": "other"}, 400, "bad_request")
    expect(not sb.programs, "nothing is made before the approval")
    post(sb, route, {"phase": 1, "do": "approve", "sha": seen()["text"]["sha"]})
    for _ in range(100):
        if not seen()["running"]:
            break
        time.sleep(0.05)
    done = seen()
    expect(done["file"] and done["file"]["version"] == 1 and done["text"]["made"] and not done["text"]["waiting"], "made from the page", done)
    post(sb, route, {"phase": 1})  # « Refaire »


def _no_voice(text: str, out: Path) -> None:
    raise RuntimeError("muette")


@check
def video_setup(sb: Sandbox) -> None:
    """/uqac init video installs the renderer after a yes; plain /uqac init never speaks of it."""
    module = sb.module("phase_video")
    def listed() -> str:  # without the warnings, which are told once
        return sb.tool("uqac_setup", {"action": "list"}).split("\n⚠")[0].strip()

    before = listed()
    expect("video" not in before.lower() and not [i for i in sb.agent._menu_items() if "vid" in i[1].lower()], "not an item", before)
    module.shutil = type("Which", (), {"which": staticmethod(lambda name: None), "__getattr__": lambda _s, n: getattr(shutil, n)})()
    has(sb.command("/uqac init video")["answer"], "✗", "Node.js 22.19", "FFmpeg", "winget install")
    has(sb.command("/uqac init video oui")["answer"], "✗", "FFmpeg")
    expect(not module.renderer_dir().exists(), "nothing is installed")
    module.shutil = type("Which", (), {"which": staticmethod(lambda name: name), "__getattr__": lambda _s, n: getattr(shutil, n)})()
    asked = sb.command("/uqac init video")
    expect(len(asked["agent_prompts"]) == 1 and "clarify" in asked["agent_prompts"][0], "asked with buttons", asked)
    has(sb.command("/uqac init video non")["answer"], "Rien n'est installé")
    sb.context.accept_replies = False
    has(sb.command("/uqac init video")["answer"], "/uqac init video oui")
    expect(not module.renderer_dir().exists(), "nothing before the yes")
    sb.program_fails = "render"
    has(sb.command("/uqac init video oui")["answer"], "✗", "l'essai a échoué", "panne simulée")
    expect(not module.renderer_ready(), "a failed trial is not an installation")
    sb.program_fails = ""
    has(sb.tool("uqac_setup", {"action": "install", "items": ["video"]}), "✓", "installé et essayé")
    pinned = json.loads((module.renderer_dir() / "package.json").read_text(encoding="utf-8"))["dependencies"]
    expect(pinned == {"hyperframes": module.HYPERFRAMES, "gsap": module.GSAP}, "fixed versions", pinned)
    expect(sb.home in module.renderer_dir().parents and not any("-g" in p for p in sb.programs), "in the plugin's data")
    has(sb.command("/uqac init video")["answer"], "déjà installé")
    after = listed()
    expect(after == before, "the plain setup is the same with it", f"{before}\n=== after ===\n{after}")


@check
def video_pictures(sb: Sandbox) -> None:
    """Pictures come only from the ComfyUI of this computer, when turned on; without them the video is made anyway."""
    from http.server import BaseHTTPRequestHandler, HTTPServer
    import threading
    seen: dict[str, Any] = {"prompts": [], "memory": False}

    class Comfy(BaseHTTPRequestHandler):
        def _answer(self, body: Any) -> None:
            data = body if isinstance(body, bytes) else json.dumps(body).encode()
            self.send_response(200)
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self) -> None:  # noqa: N802
            if self.path.startswith("/history/"):
                status = {"status_str": "error", "messages": [["execution_error", {"exception_message": "CUDA out of memory"}]]}
                kind = "png" if self.path.rsplit("/", 1)[1].startswith("i") else "mp4"
                self._answer({self.path.rsplit("/", 1)[1]: {"status": status} if seen["memory"] else {
                    "status": {"status_str": "success"}, "outputs": {"8": {"images": [{"filename": f"a.{kind}", "subfolder": "", "type": "output"}]}}}})
            else:
                self._answer(b"image" if self.path.startswith("/view") else {})

        def do_POST(self) -> None:  # noqa: N802
            nodes = json.loads(self.rfile.read(int(self.headers["Content-Length"])))["prompt"]
            seen["prompts"].append(nodes)
            self._answer({"prompt_id": ("i" if "5" in nodes else "c") + str(len(seen["prompts"]))})

        def log_message(self, *_a: Any) -> None:
            pass

    server = HTTPServer(("127.0.0.1", 0), Comfy)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    sb.renderer()
    project = _finished_phase(sb)
    image = sb.write("image.json", json.dumps({"prompt": {"4": {"inputs": {"prompt": "x"}}, "5": {"inputs": {"width": 1, "height": 1}},
                                                          "6": {"inputs": {"seed": 1, "text": "negative"}}}}))
    clip = sb.write("clip.json", json.dumps({"7": {"inputs": {"prompt": "x", "width": 864, "height": 480}}, "8": {"inputs": {"noise_seed": 1}}}))
    module = sb.module("phase_video")
    chosen: dict[str, Any] = {}
    module.settings = lambda: chosen
    pages: list[str] = []
    real = module.render
    module.render = lambda folder, out: (pages.append((folder / "index.html").read_text(encoding="utf-8")), real(folder, out))
    try:
        ok(_video(sb, project, "scenario", scenes=_scenes()))
        notice = "créées par intelligence artificielle"
        expect(not _render(sb, project)["warnings"] and not seen["prompts"] and notice not in pages[-1], "off by default")
        address = f"http://127.0.0.1:{server.server_port}"
        chosen.update(comfyui=address, image_workflow=image, clip_workflow=clip)
        has(_video(sb, project, "brief"), "image (facultatif")
        done = _render(sb, project)
        expect(not done["warnings"] and len(seen["prompts"]) == 3, "two pictures and a clip", (done, seen))
        first = seen["prompts"][0]
        expect(first["4"]["inputs"]["prompt"].startswith("a calm campus in winter, ") and first["6"]["inputs"]["text"] == "negative"
               and first["5"]["inputs"] == {"width": 1344, "height": 768} and first["6"]["inputs"]["seed"] != 1, "the workflow is filled", first)
        expect("48 000" not in json.dumps(seen["prompts"]) and "Projet test" not in json.dumps(seen["prompts"]), "nothing of the project is sent")
        has(pages[-1], notice, 'src="image5.png"', 'src="ouverture.mp4"')
        expect(pages[-1].count(notice) == 1, "on the last scene")
        seen["memory"] = True
        done = _render(sb, project)
        expect(done["stage"] == "terminee" and "manque de mémoire" in done["warnings"][0] and notice not in pages[-1], "GPU full", done)
        sent = len(seen["prompts"])
        chosen["comfyui"] = "http://192.168.1.20:8188"
        done = _render(sb, project)
        expect(done["stage"] == "terminee" and "n'est pas sur cet ordinateur" in done["warnings"][0] and len(seen["prompts"]) == sent, "local only", done)
        server.shutdown()
        server.server_close()
        chosen["comfyui"] = address
        done = _render(sb, project)
        expect(done["stage"] == "terminee" and "ne répond pas" in done["warnings"][0], "not running", done)
    finally:
        server.server_close()


@check
def goals_shown_and_told(sb: Sandbox) -> None:
    """Every phase and step says what it is for; the agent writes the project's goal; the page tells each one aloud."""
    project = sb.new_project()
    folder, view = project["folder"], f"/workspace/{project['id']}"
    for phase in range(1, 7):
        expect(sb.agent._phase_goal(phase), f"phase {phase} has a goal")
        lacking = [c["key"] for c in sb.agent._phase_cards(phase) if not c["goal"]]
        expect(not lacking, f"steps of phase {phase} without a goal", lacking)
    page = get(sb, view + "/phases")
    expect(page["phases"][0]["goal"] == sb.agent._phase_goal(1) and all(c["goal"] for c in page["phases"][0]["cards"]), "the page has them")
    expect(page["project"]["goal"] == "", "no goal is made up for a new project", page["project"])
    expect(sb.api("GET", view + "/goal-audio")["status"] == 404, "nothing to tell yet")
    expect("project_goal" not in sb.tool(TOOL, {"action": "resume", "project": folder}), "not asked before there is a fiche")
    fiche = {"action": "write_fiche", "project": folder, "fiche": sb.sample("fiche"), "short_title": "Labo"}
    has(ok(sb.tool(TOOL, fiche)), "project_goal")
    has(sb.tool(TOOL, {"action": "resume", "project": folder}), "But du projet : pas encore écrit")
    title = get(sb, view + "/phases")["project"]["goal"]
    expect(title and title == get(sb, view + "/phases")["summary"]["identity"]["titre"], "the fiche's title meanwhile", title)
    before = (Path(folder) / "AGENTS.md").read_text(encoding="utf-8")
    has(sb.tool(TOOL, {"action": "project_goal", "project": folder, "summary": ""}), "✗")
    has(sb.tool(TOOL, {"action": "project_goal", "project": folder, "summary": "x" * 400}), "✗", "too long")
    for goal in ("Prêter le matériel\nsans en perdre \\1.", "Savoir où est chaque appareil."):
        ok(sb.tool(TOOL, {"action": "project_goal", "project": folder, "summary": goal}))
        expect(get(sb, view + "/phases")["project"]["goal"] == " ".join(goal.split()), "the page shows the agent's goal", goal)
    after = (Path(folder) / "AGENTS.md").read_text(encoding="utf-8")
    expect([line for line in after.splitlines() if not line.startswith("But du projet")] == before.splitlines(), "one line, nothing else changed", after)
    expect("project_goal" not in sb.tool(TOOL, fiche), "asked once")

    def told(**where: Any) -> str:
        import base64
        answer = get(sb, view + "/goal-audio", **where)
        expect(answer["mime"] == "audio/mpeg" and not answer["warning"], "it plays", answer)
        return base64.b64decode(answer["data"]).decode("utf-8")

    has(told(), "Le but : Savoir où est chaque appareil.")
    has(told(phase=2), "Phase 2", sb.agent._phase_goal(2))
    step = sb.agent._phase_cards(4)[4]
    has(told(phase=4, card=step["key"]), step["title"], step["goal"])
    kept = sorted((Path(folder) / "0Commun" / "audio").iterdir())
    expect(len(kept) == 1 and kept[0].suffix == ".mp3", "the project's recording is kept with it", kept)
    made = kept[0].stat().st_mtime_ns
    told()
    expect(kept[0].stat().st_mtime_ns == made, "recorded once")
    ok(sb.tool(TOOL, {"action": "project_goal", "project": folder, "summary": "Un autre but."}))
    has(told(), "Un autre but.")
    expect(len(list((Path(folder) / "0Commun" / "audio").iterdir())) == 1, "the old recording goes")
    for where in ({"phase": 9}, {"phase": 1, "card": "../x"}, {"phase": 0, "card": "revue"}):
        expect(sb.api("GET", view + "/goal-audio", query=where)["status"] == 404, "no such goal", where)


@check
def own_speech_server(sb: Sandbox) -> None:
    """A speech server named in config.yaml speaks first, with its provider's key; stopped, another voice does and says so."""
    import importlib
    import threading
    from http.server import BaseHTTPRequestHandler, HTTPServer
    asked: list[tuple[str, str, dict[str, Any]]] = []

    class Speech(BaseHTTPRequestHandler):
        def do_POST(self) -> None:  # noqa: N802
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            asked.append((self.path, self.headers.get("Authorization", ""), body))
            self.send_response(200)
            self.send_header("Content-Type", "audio/mpeg")
            self.end_headers()
            self.wfile.write(b"ID3 own voice")

        def log_message(self, *_a: Any) -> None:
            pass

    audio = importlib.import_module(sb.agent.__package__ + ".step_audio")
    server = HTTPServer(("127.0.0.1", 0), Speech)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    root = sb.agent._root_home()
    config, env = root / "config.yaml", root / ".env"
    before = {f: f.read_bytes() if f.is_file() else None for f in (config, env)}
    phase = sb.work / "voix" / "1-fiche-initiative"
    try:
        data = sb.agent._read_yaml(config)
        data.setdefault("providers", {})["parole"] = {"api": f"http://127.0.0.1:{server.server_port}/v1", "key_env": "UQAC_TEST_VOICE_KEY"}
        data.setdefault("plugins", {}).setdefault("entries", {}).setdefault(sb.agent.PLUGIN_NAME, {})["voice"] = {
            "provider": "parole", "model": "tts", "voice": "zoé", "language": "fr"}
        config.write_text(json.dumps(data), encoding="utf-8")
        env.write_text("UQAC_TEST_VOICE_KEY=secret-1\n", encoding="utf-8")
        said = audio.record(phase, 1, "essai", "Bonjour.")
        expect(said.startswith("✓") and "⚠" not in said, "the own voice speaks", said)
        expect((phase / "audio" / "01-essai.mp3").read_bytes() == b"ID3 own voice", "its recording is kept")
        path, key, body = asked[0]
        expect((path, key) == ("/v1/audio/speech", "Bearer secret-1"), "asked with the provider's key", (path, key))
        expect((body["model"], body["voice"], body["language"], body["input"]) == ("tts", "zoé", "fr", "Bonjour.")
               and "provider" not in body, "asked for the chosen voice", body)
        server.shutdown()
        server.server_close()
        said = audio.record(phase, 1, "essai", "Bonjour.")
        has(said, "✓", "⚠ voix zoé de parole", "autre voix")
        path, sound, problem = audio.goal(sb.work / "buts", "Le but.")
        expect(sound and "voix zoé de parole" in problem and not list((sb.work / "buts").iterdir()),
               "a goal told by a stand-in voice says so and is not kept", (path, problem))
        expect("secret-1" not in said, "the key is never shown", said)
    finally:
        for f, content in before.items():
            f.write_bytes(content) if content is not None else f.unlink(missing_ok=True)


@check
def last_phase_ends(sb: Sandbox) -> None:
    """Once the last step of phase 6 is done, the phase and the project show as finished."""
    project = sb.new_project()
    ok(sb.tool(TOOL, {"action": "start_phase", "project": project["folder"], "phase": 6}))
    phase = lambda: get(sb, f"/workspace/{project['id']}/phases")["phases"][5]
    for card in cards(sb, project, 6):
        expect(phase()["status"] == "current", "not finished yet")
        finish_step(sb, project["folder"], card["key"])
    expect(phase()["status"] == "done", "phase 6 is finished", phase()["status"])


def _approve(sb: Sandbox, folder: str, card: str) -> str:
    return ok(sb.tool(TOOL, {"action": "card_done", "project": folder, "card": card, "summary": "Approuvé.",
                             "gate": "Approuver avec réserves : une suite", "audio": "Vous avez approuvé."}))


@check
def milestones_repeat(sb: Sandbox) -> None:
    """Phase 5 repeats its steps for each milestone; its summary and phase 6 wait for the last one."""
    project = sb.new_project()
    folder = project["folder"]
    call = lambda action, **more: sb.tool(TOOL, {"action": action, "project": folder, **more})
    ok(call("start_phase", phase=5))
    ok(call("step_summary", card="travaux", summary="Fait.", audio="Fait."))
    done = {"card": "travaux", "summary": "Fait.", "gate": sb.agent.GATE_ACCEPT}
    has(call("card_done", **done), "✗", "jalons", "milestones")
    has(call("resume"), "Pas encore enregistrés")
    has(call("milestones", milestones=["Contrat", ""]), "✗")
    ok(call("milestones", milestones=["1. Contrat | gré à gré", "Mise en service"]))
    expect(sb.agent.milestones(Path(folder)) == ["Contrat / gré à gré", "Mise en service"], "recorded", sb.agent.milestones(Path(folder)))
    ok(call("card_done", **done))
    close = lambda *keys: [ok(sb.module("uqac_kanban").done("projet-test-5-realisation", k, "Fait.")) for k in keys]  # quicker
    close("rapport", "valider-rapport", "decisions")
    told = {"phase": 5, "summary": "x", "audio": "x"}
    answer = _approve(sb, folder, "approbation")
    has(answer, "travaux-2", "Mise en service")
    expect("Every step of the phase" not in answer and "phase_summary" not in answer, "the phase goes on", answer)
    has(call("phase_summary", **told), "✗", "n'est pas terminée")
    has(call("start_phase", phase=6), "✗", "chaque jalon")
    board = cards(sb, project, 5)
    expect([c["key"] for c in board[5:]] == [f"{k}-2" for k in ("travaux", "rapport", "valider-rapport", "decisions", "approbation")],
           "the next milestone's steps", board)
    expect(board[5]["current"] and board[5]["title"].startswith("Jalon 2 · ") and board[6]["goal"] == board[1]["goal"] != "",
           "they are the same steps", board[5:7])
    get(sb, f"/workspace/{project['id']}/goal-audio", phase=5, card="rapport-2")  # its goal is told
    has(call("milestones", milestones=["Contrat"]), "✗", "déjà commencé")
    ok(call("milestones", milestones=["Contrat", "Mise en service", "Garantie"]))
    ok(call("card_reopen", card="approbation", summary="Une réserve"))
    expect(len(cards(sb, project, 5)) == 10, "reopening a milestone adds nothing")
    _approve(sb, folder, "approbation")
    for number in (2, 3):
        close(*(f"{key}-{number}" for key in ("travaux", "rapport", "valider-rapport", "decisions")))
        answer = _approve(sb, folder, f"approbation-{number}")
    has(answer, "phase_summary")
    expect(len(cards(sb, project, 5)) == 15, "three milestones", len(cards(sb, project, 5)))
    has(call("start_phase", phase=6), "✗", "phase_summary")
    ok(call("phase_summary", **told))
    ok(call("start_phase", phase=6))


@check
def execution_tasks(sb: Sandbox) -> None:
    """The backlog's tasks on their own board: checked first, created once, updated, emptied and deleted with the project."""
    project = sb.new_project()
    folder, slug = project["folder"], "projet-test-5-taches"
    call = lambda tasks=None: sb.tool(TOOL, {"action": "task_board", "project": folder, **({"tasks": tasks} if tasks else {})})
    ok(sb.tool(TOOL, {"action": "start_phase", "project": folder, "phase": 5}))
    ok(sb.tool(TOOL, {"action": "milestones", "project": folder, "milestones": ["Contrat", "Essais"]}))
    has(call(), "✗")
    first = {"id": "T1.1", "title": "Négocier", "milestone": 1, "body": "Critère : contrat signé"}
    has(call([first, {"id": "T1.2", "title": "Signer"}, {"id": "T9.1", "title": "x", "milestone": 9}]), "✗ Nothing changed", "T1.2", "T9.1")
    has(call([first, {"id": "T1.2", "title": "Signer", "milestone": 1, "after": ["T7"]}]), "✗", "after")
    expect(slug not in sb.agent._boards(), "nothing was made")
    tasks = [first, {"id": "T1.2", "title": "Signer", "milestone": 1}, {"id": "T2.1", "title": "Essayer", "milestone": 2},
             {"id": "T0.1", "title": "Suivre", "milestone": 0}, {"id": "T2.2", "title": "Former", "milestone": 2, "after": []}]
    has(ok(call(tasks)), "5 task(s) created", "0 / 5", "Jalon 2 · Essais : 0 / 2", "Travaux transversaux")
    has(ok(call(tasks)), "0 task(s) created")
    state = lambda: {c["key"]: c["status"] for c in sb.module("uqac_kanban").tasks(slug)}
    expect(state() == {"T1.1": "ready", "T1.2": "todo", "T2.1": "todo", "T0.1": "ready", "T2.2": "ready"}, "the chain", state())
    has(ok(call([{"id": "T1.2", "done": True, "result": "Signé, 3 j-p"}, {"id": "T0.1", "note": "En retard"}])), "Signé, 3 j-p", "En retard")
    expect(state()["T1.2"] == "done" and state()["T1.1"] == "ready", "a task done before the one ahead of it", state())
    ok(call([{"id": "T1.2", "done": False}]))
    expect(state()["T1.2"] != "done", "reopened", state())
    has(sb.tool(TOOL, {"action": "resume", "project": folder}), "## Tâches de l'exécution", "[T2.2]")
    expect(len(cards(sb, project, 5)) == 5, "the steps' board is not touched")
    has(str(get(sb, f"/workspace/{project['id']}/delete-plan")["boards"]), slug)
    ok(sb.tool(TOOL, {"action": "restart_phase", "project": folder, "phase": 5}))
    expect(not state() and not sb.agent.milestones(Path(folder)), "emptied with the phase", state())
    post(sb, f"/workspace/{project['id']}/delete", {"confirm": "Projet test"})
    expect(slug not in sb.agent._boards(), "deleted with the project")


@check
def later_documents(sb: Sandbox) -> None:
    """The Word documents of phases 4 to 6: numbered by the plugin, compared, shown and approved in the page, reviewed."""
    project = sb.new_project()
    folder, base = Path(project["folder"]), f"/workspace/{project['id']}"
    call = lambda action, **more: sb.tool(TOOL, {"action": action, "project": str(folder), **more})
    ok(call("write_fiche", fiche=sb.sample("fiche"), short_title="Labo"))
    made = sb.work / "charte.docx"
    shutil.copyfile(next((folder / "1-fiche-initiative").glob("FI_*.docx")), made)
    ok(call("start_phase", phase=4))
    has(call("save_document", document="fiche"), "✗")
    has(call("save_document", document="charte"), "V1", "short_title")
    has(call("save_document", document="charte", path=str(made)), "✗", "short_title")
    has(call("save_document", document="charte", path=str(folder / "AGENTS.md"), short_title="Labo"), "✗")
    saved = ok(call("save_document", document="charte", path=str(made), short_title="Labo"))
    has(saved, "CHARTE_", "_Labo_V1.docx", "independent_review")
    has(call("save_document", document="charte", path=str(made)), "✗", "V2")
    _rewrite(made, lambda parts: parts.update({"word/document.xml": parts["word/document.xml"].replace("V1", "V2")}))
    has(ok(call("save_document", document="charte", path=str(made))), "_Labo_V2.docx", "Comparaison-V1-V2")
    ok(call("compare_versions", document="charte"))
    has(call("compare_versions", document="backlog"), "✗")
    has(call("read_document", document="charte"), "## Texte actuel du document")
    has(call("resume"), "## Charte de projet (Word)", "_V2.docx", "## Backlog initial (Word)", "Pas encore rédigée")
    page = get(sb, base + "/phases")
    listed = {d["kind"]: d for d in page["summary"]["deliverables"]}
    expect(listed["charte"]["version"] == "V2" and listed["charte"]["comparison"]["with"] == "V1", "in the page", listed)
    expect([d["kind"] for d in page["phases"][3]["deliverables"]] == ["charte", "architecture", "backlog"], "expected ones")
    expect(any(e["title"] == "Charte de projet V2" for e in page["summary"]["timeline"]), "in the activity", page["summary"]["timeline"])
    post(sb, base + "/open", {"what": "charte"})
    post(sb, base + "/open", {"what": "backlog"}, 404, "not_found")
    # the independent review: a brief, then what it found
    brief = call("independent_review", document="charte")
    has(brief, "LECTURE SEULE", "CHARTE_", "FI_", "delegate_task")
    has(call("independent_review", document="charte", findings=[{"level": "grave", "problem": "x", "decision": "y"}]), "✗")
    ok(call("independent_review", document="charte", findings=[
        {"level": "bloquant", "where": "1.5 Budget", "problem": "Total faux", "decision": "Corrigé dans la V3"}]))
    ok(call("independent_review", document="charte", findings=[]))
    kept = next((folder / "4-planification" / "userreference").glob("*_CHARTE_Relecture-independante.md")).read_text(encoding="utf-8")
    has(kept, "Total faux", "Corrigé dans la V3", "Aucun problème trouvé")
    # approved in the page only while its own step is the current one
    review = lambda: get(sb, base + "/review", kind="charte")["document"]
    home = lambda: next(p for p in get(sb, "/projects")["projects"] if p["id"] == project["id"])
    expect(not review()["approval"]["can"] and not home()["approve"], "not its step yet")
    finish_step(sb, str(folder), "charte")
    doc = review()
    expect(doc["approval"]["can"] and home()["approve"], "« Valider la charte » is the current step", doc["approval"])
    expect(cards(sb, project, 4)[1]["approves"] == "charte", "the page offers it")
    asked = post(sb, base + "/request", {"document": "charte", "file": doc["file"], "sha": doc["sha"], "kind": "approval"})["request"]
    report = call("resume")
    has(report, asked["path"])
    expect("a changé depuis cette demande" not in report, "the same document", report)
    ok(call("page_request_done", path=asked["path"], summary="Approuvée."))
    _approve(sb, str(folder), "valider-charte")
    approved = {d["kind"]: d["statut"] for d in get(sb, base + "/phases")["summary"]["deliverables"]}
    expect(approved["charte"] == "Approuvée par vous" and review()["approval"]["approved"], "approved during the phase", approved)


@check
def bundled_skills(sb: Sandbox) -> None:
    """Each phase has its skill, whose steps are those of agents/phases.yaml and which never opens Word by itself."""
    root = REPO / "agents" / "uqac" / "skills" / "uqac"
    soul = (REPO / "agents" / "uqac" / "SOUL.md").read_text(encoding="utf-8")
    names = ("fiche-initiative", "dossier-opportunite", "dossier-affaires", "planification-projet", "realisation-projet", "cloture-projet")
    for phase, name in enumerate(names, 1):
        text = (root / name / "SKILL.md").read_text(encoding="utf-8")
        has(text, f"name: {name}")
        has(soul, f"`{name}`")
        keys = [k for k in re.findall(r"(?m)^\| \d+ \| `([\w-]+)` \|", text)]
        wanted = [c["key"] for c in sb.agent._phase_cards(phase)]
        expect([k for k in keys if k in wanted] == wanted, f"{name}: its steps", keys)
        for ref in set(re.findall(r"`(references/[\w-]+\.md)`", text)):
            expect(any((root / n / ref).is_file() for n in (name, "planification-projet")), f"{name}: {ref} is missing")
    has(soul, "N'ouvre jamais un document dans Word")


@check
def phase_facts(sb: Sandbox) -> None:
    """The facts a phase needs are listed, saved with what the user said, and told again at resume."""
    project = sb.new_project()
    base = {"action": "facts", "project": project["folder"]}
    names = [str(f) for f in sb.agent._phase_spec(1)["facts"]]
    has(ok(sb.tool(TOOL, base)), *names, "pas encore demandé")
    has(sb.tool(TOOL, {**base, "facts": [{"fact": names[0], "state": "known", "value": "X"}, {"fact": names[1], "state": "?"}]}),
        "✗", "Nothing saved")
    folder = Path(project["folder"]) / "1-fiche-initiative" / "userreference"
    expect(not list(folder.glob("*_FI_Faits.md")), "an invalid entry saves nothing")
    ok(sb.tool(TOOL, {**base, "facts": [{"fact": names[0], "state": "known", "value": "Ana | STI"},
                                        {"fact": names[1], "state": "unknown"}]}))
    path = next(folder.glob("*_FI_Faits.md"))
    path.write_text(path.read_text(encoding="utf-8") + "\nMa note.\n\n| Autre | table |\n|---|---|\n| a | b |\n", encoding="utf-8")
    ok(sb.tool(TOOL, {**base, "facts": [{"fact": names[2], "state": "ask", "who": "Finances"},
                                        {"fact": "Un autre fait", "state": "unknown"}]}))
    has(path.read_text(encoding="utf-8"), "Ma note.", "| a | b |", "Un autre fait")
    seen = {r["fact"]: r for r in sb.agent.phase_facts(Path(project["folder"]), 1)}
    expect(seen[names[0]]["value"] == "Ana | STI" and seen[names[1]]["state"] == "unknown", "earlier facts are kept", seen)
    has(sb.tool(TOOL, {"action": "resume", "project": project["folder"]}), "connu : Ana | STI", "à demander à Finances",
        "l'usager ne sait pas")
    started = ok(sb.tool(TOOL, {"action": "start_phase", "project": project["folder"], "phase": 2}))
    has(started, "« facts »")
    has(ok(sb.tool(TOOL, base)), "Déjà dits à la phase 1", "Ana | STI", str(sb.agent._phase_spec(2)["facts"][0]))


@check
def phase_diagrams(sb: Sandbox) -> None:
    """The phase diagrams are what scripts/phase-diagrams.py makes, with one band per step of agents/phases.yaml."""
    out = sb.work / "diagrams"
    out.mkdir()
    script = runpy.run_path(str(REPO / "scripts" / "phase-diagrams.py"))
    with contextlib.redirect_stdout(io.StringIO()):
        script["main"](sorted(script["DIAGRAMS"]), out)
    for phase, (name, _title, _lanes, pages) in script["DIAGRAMS"].items():
        bands = [z["audio"] for page in pages for z in page["zones"] if z["step"] and "ajoutée" not in z["head"]]
        steps = [f"{n:02d}-{card['key']}" for n, card in enumerate(sb.agent._phase_cards(phase), 1)]
        expect(bands == steps, f"phase {phase}: the diagram's steps are not those of agents/phases.yaml {steps}", bands)
        made, kept = ((folder / name).read_text(encoding="utf-8").replace("\r\n", "\n") for folder in (out, script["OUT_DIR"]))
        expect(made == kept, f"« {name} » is out of date: run python scripts/phase-diagrams.py")


@check
def board_steps(sb: Sandbox) -> None:
    """card_wait, card_start, card_note, card_add, card_reopen move the steps as the process says."""
    project = sb.new_project()
    base = {"project": project["folder"]}
    ok(sb.tool(TOOL, {**base, "action": "card_wait", "card": "initialisation", "summary": "Pause"}))
    expect(cards(sb, project, 1)[0]["status"] == "blocked", "the step waits for the user")
    home = get(sb, "/projects")["projects"][0]
    expect(home["waiting"] is True, "the home card shows the wait", home)
    ok(sb.tool(TOOL, {**base, "action": "card_start", "card": "initialisation"}))
    ok(sb.tool(TOOL, {**base, "action": "card_note", "card": "initialisation", "summary": "Une note"}))
    ok(sb.tool(TOOL, {**base, "action": "card_add", "card": "revision", "title": "Révision"}))
    finish_step(sb, project["folder"], "initialisation")
    # finishing a card makes Hermes load its plugins: the plugin's own modules must still be found
    ok(sb.tool(TOOL, {**base, "action": "write_fiche", "fiche": sb.sample("fiche")}))
    ok(sb.tool(TOOL, {**base, "action": "card_reopen", "card": "initialisation", "summary": "À refaire"}))
    board = cards(sb, project, 1)
    expect(board[0]["current"] and board[1]["status"] == "todo" and board[-1]["key"] == "revision", "after reopen", board)
    has(sb.tool(TOOL, {**base, "action": "card_note", "card": "inconnue", "summary": "x"}), "✗")


@check
def user_files(sb: Sandbox) -> None:
    """Documents: the dialog chosen or closed, copies that never overwrite, the list the agent reviews."""
    project = sb.new_project()
    base = {"project": project["folder"]}
    first, second = sb.write("a/note.txt", "un"), sb.write("b/note.txt", "deux")
    sb.answer_dialog(first)
    ok(sb.tool(TOOL, {**base, "action": "pick_file"}))
    sb.answer_dialog("")
    has(sb.tool(TOOL, {**base, "action": "pick_file"}), "✗", "without choosing")
    ok(sb.tool(TOOL, {**base, "action": "save_file", "path": second}))
    has(sb.tool(TOOL, {**base, "action": "save_file", "path": second}), "✓")
    ok(sb.tool(TOOL, {**base, "action": "save_file", "path": str(sb.work / "b")}))
    has(sb.tool(TOOL, {**base, "action": "save_file", "path": str(sb.work)}), "✗", "contains the project")
    has(sb.tool(TOOL, {**base, "action": "list_references"}), "note.txt", "note (2).txt")
    inputs = Path(project["folder"]) / "1-fiche-initiative" / "userfileinput"
    expect((inputs / "note.txt").read_text(encoding="utf-8") == "un", "the first file is not overwritten")


@check
def pause_and_resume(sb: Sandbox) -> None:
    """save_state, then resume in a new chat: the note, the pending questions and the board come back."""
    project = sb.new_project()
    base = {"project": project["folder"]}
    ok(sb.tool(TOOL, {**base, "action": "save_state", "step": "1a", "summary": "Nom choisi", "pause": True,
                      "pending": ["Quel laboratoire ?"], "next": "Demander les documents"}))
    has(sb.tool(TOOL, {**base, "action": "resume"}), "Nom choisi", "Quel laboratoire ?", "Demander les documents",
        "initialisation")
    phase = get(sb, f"/workspace/{project['id']}/phases")["phases"][0]
    expect(phase["resume"] and phase["cards"][0]["status"] == "blocked", "the page shows the pause", phase)


@check
def word_documents(sb: Sandbox) -> None:
    """The fiche, dossier d'opportunité and dossier d'affaires: versions, totals, guide checks, reading back."""
    project = sb.new_project()
    base, root = {"project": project["folder"]}, Path(project["folder"])
    kinds = (("fiche", "FI", 0, "read_fiche", "Moins de pertes"), ("dossier", "DO", 1, "read_dossier", "120,0"),
             ("affaires", "DA", 2, "read_affaires", "590,0"))
    for kind, code, folder, read, expected in kinds:
        for version in (1, 2):
            answer = ok(sb.tool(TOOL, {**base, "action": f"write_{kind}", kind: sb.sample(kind), "short_title": "Labo"}))
            expect("⚠" not in answer, f"the {kind} sample follows the guide", answer)
            found = list((root / sb.agent.PHASE_FOLDERS[folder]).glob(f"{code}_*_Labo_V{version}.docx"))
            expect(len(found) == 1, f"{code} V{version} written once", answer)
        text = has(sb.tool(TOOL, {**base, "action": read}), sb.sample(kind)["titre"], expected)
        if kind != "fiche":  # computed by the plugin from the parts of the sample
            expect(any("Grand total" in line and expected in line for line in text.splitlines()), "the grand total", text)
        expect("{{" not in text, "a placeholder of the template is left", text)
    bad = {**sb.sample("affaires"), "montage": {"annees": ["A"], "sources": [{"nom": "X", "investissements": [0], "depenses": [1]}]}, "zzz": 1}
    has(sb.tool(TOOL, {**base, "action": "write_affaires", "affaires": bad}), "⚠", "5.4", "zzz")
    has(sb.tool(TOOL, {**base, "action": "write_fiche", "fiche": {}}), "✗")
    ok(sb.tool(TOOL, {**base, "action": "open_file", "path": found[0].relative_to(root).as_posix()}))
    expect(any(c["kind"] == "open" for c in guard.calls), "open_file opens the document", guard.calls)
    has(sb.tool(TOOL, {**base, "action": "open_file", "path": str(REPO / "README.md")}), "✗")


def _accepted(docx: Path, drop: str) -> list[str]:
    """The text of a document's paragraphs once its tracked changes are accepted (drop « del ») or refused (« ins »)."""
    from xml.etree import ElementTree as ET
    w = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
    lines: list[str] = []

    def text(el: Any) -> str:
        return "".join((c.text or "") if c.tag in (w + "t", w + "delText") else "" if c.tag == w + drop else text(c) for c in el)

    def walk(el: Any) -> None:
        for c in el:
            if c.tag == w + "p":
                if c.find(f"{w}pPr/{w}rPr/{w}{drop}") is None:
                    lines.append(text(c).replace("\u00a0", " "))
            elif c.tag != w + "tr" or c.find(f"{w}trPr/{w}{drop}") is None:
                walk(c)
    with zipfile.ZipFile(docx) as z:
        for name in z.namelist():
            if name.endswith((".xml", ".rels")):
                ET.fromstring(z.read(name))
        walk(ET.fromstring(z.read("word/document.xml")))
    return lines


def _rewrite(docx: Path, change: Callable[[dict[str, str]], None]) -> None:
    """Change a document's XML files as Word would on saving."""
    with zipfile.ZipFile(docx) as z:
        parts = {n: z.read(n).decode("utf-8") for n in z.namelist()}
    change(parts)
    with zipfile.ZipFile(docx, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in parts.items():
            z.writestr(name, data)


@check
def version_comparison(sb: Sandbox) -> None:
    """Each new version gets a copy with its changes tracked; what the user writes in the copy reaches the agent."""
    project = sb.new_project()
    folder, page = Path(project["folder"]), f"/workspace/{project['id']}"
    base = {"project": str(folder), "short_title": "Labo"}
    fiche = sb.sample("fiche")
    first = ok(sb.tool(TOOL, {**base, "action": "write_fiche", "fiche": fiche}))
    expect("omparison" not in first, "nothing to compare a first version with", first)
    has(sb.tool(TOOL, {**base, "action": "compare_versions", "phase": 1}), "✗", "no two versions")
    post(sb, page + "/open", {"what": "comparison", "kind": "fiche"}, 404, "not_found")

    v1 = next((folder / "1-fiche-initiative").glob("*_V1.docx"))
    _rewrite(v1, lambda parts: parts.update({"word/document.xml": parts["word/document.xml"].replace(
        "sont longues.</w:t></w:r>", 'sont </w:t></w:r><w:ins w:id="1" w:author="Zoé"><w:r><w:t>très longues.</w:t></w:r></w:ins>'
        '<w:del w:id="2" w:author="Zoé"><w:r><w:delText>longues.</w:delText></w:r></w:del>')}))  # the user's own edit
    fiche = {**fiche, "difficultes": "Des échantillons se perdent et les recherches sont très longues & coûteuses.\nUn audit l'a noté.",
             "situation_actuelle": "Les échantillons sont suivis dans des chiffriers.", "benefices": ["Moins de pertes", "Suivi en direct"]}
    has(ok(sb.tool(TOOL, {**base, "action": "write_fiche", "fiche": fiche})), "Comparison copy", "Comparison link", "_Comparaison-V1-V2.docx")
    v2 = next((folder / "1-fiche-initiative").glob("*_V2.docx"))
    copy = next((folder / "1-fiche-initiative" / "comparaisons").glob("*.docx"))
    expect(_accepted(copy, "del") == _accepted(v2, "del"), "all accepted: the new version", _accepted(copy, "del"))
    expect(_accepted(copy, "ins") == _accepted(v1, "del"), "all refused: the old one, as the user left it", _accepted(copy, "ins"))
    with zipfile.ZipFile(copy) as z:
        xml, header = z.read("word/document.xml").decode("utf-8"), z.read("word/headerComparaison.xml").decode("utf-8")
    has(header, "Copie de comparaison V1 → V2", v2.name)
    has(xml, 'w:author="Comparaison V1 → V2"', "headerReference")
    expect("Moins de pertes" in xml and not re.search(r"<w:(?:ins|del) [^>]*>(?:(?!</w:(?:ins|del)>).)*Moins de pertes", xml, re.S),
           "what did not change is not marked")
    before = v2.read_bytes()

    # the page: offered with the latest version, opened, and the copy never taken for a version
    seen = get(sb, page + "/phases")["summary"]["deliverables"][0]
    expect(seen["version"] == "V2" and seen["versions"] == 2 and seen["comparison"]["with"] == "V1", "the deliverable", seen)
    expect(get(sb, page + "/review", kind="fiche")["document"]["comparison"]["with"] == "V1", "offered in « Relecture »")
    post(sb, page + "/open", {"what": "comparison", "kind": "fiche"})
    copy.unlink()  # a version written before this existed
    post(sb, page + "/open", {"what": "comparison", "kind": "fiche"})
    expect(copy.is_file() and v2.read_bytes() == before, "made on demand, the version untouched")

    # nothing written in the copy: nothing to report, even once the official document has changed
    report = sb.tool(TOOL, {**base, "action": "read_fiche"})
    expect("Copie de comparaison" not in report and "Comparaison V1" not in report, "the copy's own changes are not the user's", report)
    _rewrite(v2, lambda parts: parts.update({"word/document.xml": parts["word/document.xml"].replace("Suivi en direct", "Suivi immédiat")}))
    expect("Copie de comparaison" not in sb.tool(TOOL, {**base, "action": "read_fiche"}), "a change in V2 is not one in the copy")

    def comment(parts: dict[str, str]) -> None:
        w = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
        parts["word/comments.xml"] = (f'<w:comments {w}><w:comment w:id="7" w:author="Zoé" w:date="2027-01-16T10:00:00Z"><w:p><w:r>'
                                      "<w:t>Nommer l'audit</w:t></w:r></w:p></w:comment></w:comments>")
        text = parts["word/document.xml"]
        parts["word/document.xml"] = re.sub(r"(<w:t [^>]*>Un audit l'a noté\.</w:t></w:r></w:ins>)", '<w:commentRangeStart w:id="7"/>'
                                            r'\1<w:commentRangeEnd w:id="7"/>', text.replace("Un seul système", "Un système unique"))
    _rewrite(copy, comment)
    for path in ("", str(copy)):  # the version, or the copy itself
        has(sb.tool(TOOL, {**base, "action": "read_fiche", "path": path}), f"Fichier : {v2}", f"Copie de comparaison : {copy.name}",
            "Nommer l'audit", "changement refusé dans la copie (1)", "Un système unique")
    has(sb.tool(TOOL, {**base, "action": "resume"}), copy.name, "1 commentaire(s) Word et 1 texte(s)")
    noted = get(sb, page + "/review", kind="fiche")["document"]
    expect(noted["unresolved"] == 2 and noted["comparison"]["comments"] == 1, "counted before approving", noted["comparison"])
    kept = copy.read_bytes()
    has(sb.tool(TOOL, {**base, "action": "compare_versions", "phase": 1, "versions": "1-2"}), "✓", copy.name)
    expect(copy.read_bytes() == kept, "a copy the user wrote in is never replaced")

    # the same text; versions asked for that are not there; a version that cannot be compared stops nothing
    has(sb.tool(TOOL, {**base, "action": "compare_versions", "phase": 1, "versions": "1-9"}), "✗", "V1, V2")
    v2.write_bytes(b"not a Word document")
    has(sb.tool(TOOL, {**base, "action": "write_fiche", "fiche": fiche}), "✓", "V3", "⚠", "copie de comparaison")

    # tables: a row added, a figure changed; another dossier
    for action, key, name in (("write_dossier", "dossier", "2-dossier-opportunite"), ("write_affaires", "affaires", "3-dossier-affaires")):
        fields = sb.sample(key)
        ok(sb.tool(TOOL, {**base, "action": action, key: fields}))
        jalons = [*fields["jalons"], {**fields["jalons"][0], "description": "Jalon ajouté"}]
        has(sb.tool(TOOL, {**base, "action": action, key: {**fields, "jalons": jalons}}), "✓", "Comparison copy")
        a, b = (next((folder / name).glob(f"*_V{n}.docx")) for n in (1, 2))
        copy = next((folder / name / "comparaisons").glob("*.docx"))
        expect(_accepted(copy, "del") == _accepted(b, "del") and _accepted(copy, "ins") == _accepted(a, "del"), f"{key}: both versions")
        with zipfile.ZipFile(copy) as z:
            added = len(re.findall(r"<w:trPr>(?:(?!</w:trPr>).)*<w:ins ", z.read("word/document.xml").decode("utf-8")))
        expect(1 <= added <= 3, f"{key}: only the new rows are added", added)


@check
def phase_colours(sb: Sandbox) -> None:
    """The Word documents of phases 1 to 3, and their templates, have the colour of their phase on the page."""
    page = (REPO / "desktop" / "plugin.js").read_text(encoding="utf-8")
    for number, module, template in ((1, "fiche_docx", "fiche-initiative"), (2, "dossier_docx", "dossier-opportunite"), (3, "affaires_docx", "dossier-affaires")):
        hue = re.search(rf"(?m)^  {number}: \{{ hue: '#(\w+)'", page)[1].upper()
        expect(sb.module(module).ACCENT == hue, f"the accent of {module}", hue)
        with zipfile.ZipFile(REPO / "agents" / "uqac" / "templates" / f"{template}.docx") as docx:
            expect(hue in docx.read("word/styles.xml").decode("utf-8"), f"the template of phase {number} is built again", hue)


@check
def video_link_on_dashboard(sb: Sandbox) -> None:
    """« Avancement » shows « Regarder la vidéo » under a phase that has one, and it opens that phase's latest version."""
    page = (REPO / "desktop" / "plugin.js").read_text(encoding="utf-8")
    panel = page[page.index("function PhasesPanel("):page.index("const TIMELINE_ICON")]
    has(panel, "p.video?.file && h('button'", "'Regarder la vidéo'", "openInWindows(data.project, 'file', { path: p.video.file.path })",
        "p.video?.file?.outdated &&")


@check
def word_layout(sb: Sandbox) -> None:
    """Word documents without figures: no false « 100 % », headers kept with their rows, French no-break spaces."""
    project = sb.new_project()
    base, root = {"project": project["folder"]}, Path(project["folder"])
    text = "Coût connu (à confirmer) ; hausse de 30 % : 1 000 $ « environ » ?"
    fields = {"fiche": ("FI", 0, {"titre": "T", "difficultes": text}),
              "dossier": ("DO", 1, {"titre": "T", "problematique": text, "clientele": [{"categorie": "X", "precisions": text}]}),
              "affaires": ("DA", 2, {"titre": "T", "problematique": text, "solutions": [{"nom": "Statu quo"}, {"nom": "X"}]})}
    for kind, (code, folder, given) in fields.items():
        ok(sb.tool(TOOL, {**base, "action": f"write_{kind}", kind: given, "short_title": "Vide"}))
        path = next((root / sb.agent.PHASE_FOLDERS[folder]).glob(f"{code}_*_Vide_V1.docx"))
        with zipfile.ZipFile(path) as z:
            xml = z.read("word/document.xml").decode("utf-8")
        if code == "FI":  # the paragraph after the last table is 1 point high: no blank last page
            expect(re.search(r'</w:tbl><w:p><w:pPr><w:spacing [^>]*w:line="20" w:lineRule="exact"/>.*?</w:p><w:sectPr', xml),
                   "FI: no blank last page", xml[-900:])
        band = xml[:xml.index("<w:tbl>")]
        expect(band.count("<v:rect ") == 2 and band.count('w:fill="2C3E6B"') == 3, f"{code}: the colour band, its text shaded too", band)
        expect((xml.count('<w:br w:type="page"/>') == 1 and "<w:titlePg/>" in xml) is (code != "FI"),
               f"{code}: a cover page for the two dossiers, none for the form")
        plain = xml.replace("\u00a0", " ")
        expect("100 %" not in plain, f"{code}: no « 100 % » without figures")
        expect(">0,0<" not in plain and "À préciser k$" not in plain, f"{code}: an unknown amount is « À préciser » alone")
        headers = re.findall(r"<w:tr><w:trPr><w:tblHeader/>.*?</w:tr>", xml, re.S)
        expect(headers and all(h.count("<w:keepNext/>") == h.count("<w:tc>") for h in headers),
               f"{code}: each header row stays with the next row")
        expect("Coût connu (à confirmer)\u00a0; hausse de 30\u00a0%\u00a0: 1\u00a0000\u00a0$ «\u00a0environ\u00a0»\u00a0?" in xml,
               f"{code}: French no-break spaces")
        has(sb.tool(TOOL, {**base, "action": f"read_{kind}"}), text)
        for width, cell in re.findall(r'<w:tc><w:tcPr><w:tcW w:w="(\d+)"(.*?)</w:tc>', xml, re.S):
            if int(width) < 1100 and "À préciser" in cell:  # « préciser » in bold: about 41 twentieths per half-point
                size = int(re.search(r'<w:sz w:val="(\d+)"', cell).group(1))
                side = int((re.search(r'<w:tcMar><w:left w:w="(\d+)"', cell) or [0, 110])[1])
                expect(41 * size <= int(width) - 2 * side, f"{code}: « préciser » fits in a column of {width}")


@check
def phases(sb: Sandbox) -> None:
    """start_phase makes each phase's board; restart_phase archives the work and keeps the user's documents."""
    project = sb.new_project()
    base, root = {"project": project["folder"]}, Path(project["folder"])
    for phase in (2, 3):
        ok(sb.tool(TOOL, {**base, "action": "start_phase", "phase": phase}))
        expect(cards(sb, project, phase)[0]["current"], f"phase {phase} starts at its first step")
    ok(sb.tool(TOOL, {**base, "action": "write_dossier", "dossier": sb.sample("dossier")}))
    ok(sb.tool(TOOL, {**base, "action": "save_file", "phase": 2, "path": sb.write("prix.txt", "100")}))
    has(sb.tool(TOOL, {**base, "action": "restart_phase", "phase": 5}), "✗")
    ok(sb.tool(TOOL, {**base, "action": "restart_phase", "phase": 2}))
    folder = root / sb.agent.PHASE_FOLDERS[1]
    expect(not list(folder.glob("DO_*")) and list(folder.glob("_archive/*/DO_*")), "the dossier is archived")
    expect((folder / "userfileinput" / "prix.txt").is_file(), "the user's document stays")
    page = get(sb, f"/workspace/{project['id']}/phases")
    expect(page["current"] == 2 and page["phases"][2]["status"] == "upcoming", "the project is back at phase 2", page)
    has(sb.tool(TOOL, {**base, "action": "start_phase", "phase": 9}), "✗")


@check
def sourcebook(sb: Sandbox) -> None:
    """The project, solution and phase notebooks are made once and filled; without SourceBook the work goes on."""
    project = sb.new_project()
    base, root = {"project": project["folder"]}, Path(project["folder"])
    ok(sb.tool(TOOL, {**base, "action": "write_fiche", "fiche": sb.sample("fiche")}))
    has(sb.tool(TOOL, {**base, "action": "create_sourcebook"}), "✓ SourceBook notebook created", "objective")
    has(sb.tool(TOOL, {**base, "action": "create_sourcebook"}), "✓ SourceBook notebook kept")
    ok(sb.tool(TOOL, {**base, "action": "create_sourcebook", "solution": "Logiciel du marché"}))
    ok(sb.tool(TOOL, {**base, "action": "web_refs", "refs": [{"url": "https://example.com/a", "title": "Exemple"}]}))
    ok(sb.tool(TOOL, {**base, "action": "phase_sourcebook"}))
    has((root / "AGENTS.md").read_text(encoding="utf-8"), "Notebook SourceBook :", "Notebook SourceBook solution",
        "Notebook SourceBook phase 1")
    sb.reset(sourcebook=False)
    project = sb.new_project()
    has(sb.tool(TOOL, {"action": "create_sourcebook", "project": project["folder"]}), "✗", "not loaded")
    finish_step(sb, project["folder"], "initialisation")


@check
def shared_notebooks(sb: Sandbox) -> None:
    """The uqac agent and the default agent share one notebooks folder: nothing lost, the newest copy used."""
    home = Path(sb.info()["hermes_home"])
    agent = next(a for a in sb.agent.bundled_agents() if a.name == "uqac")
    shared, own = home / "plugin-data" / "sourcebook" / "notebooks", agent.home / "plugin-data" / "sourcebook" / "notebooks"

    def notebook(store: Path, name: str, updated: int) -> None:
        (store / name / "notes").mkdir(parents=True)
        (store / name / "notebook.json").write_text(json.dumps({"title": name, "updated": updated}), encoding="utf-8")

    def seen(store: Path) -> dict[str, int]:
        return {p.name: json.loads((p / "notebook.json").read_text(encoding="utf-8"))["updated"] for p in store.iterdir()}

    notebook(own, "nb_projet", 5)
    notebook(own, "nb_deux", 9)
    notebook(own, "nb_vieux", 1)
    notebook(shared, "nb_deux", 3)
    notebook(shared, "nb_vieux", 4)
    notebook(shared, "nb_default", 2)
    mine, theirs = seen(own), seen(shared)

    # A file open in Hermes: the agent keeps its notebooks, and the user is told.
    link = sb.agent._link_folder

    def refused(*_: Any) -> None:
        raise PermissionError("dossier ouvert")

    sb.agent._link_folder = refused
    try:
        has(sb.agent._share_sourcebook(agent), "⚠", "dossier ouvert", "/uqac update")
    finally:
        sb.agent._link_folder = link
    expect(seen(own) == mine and set(theirs) <= set(seen(shared)), "a failure leaves the notebooks in place", seen(own))

    has(sb.agent._share_sourcebook(agent), "✓", "L'ancien dossier est gardé")
    wanted = {"nb_projet": 5, "nb_deux": 9, "nb_vieux": 4, "nb_default": 2}
    expect(seen(own) == wanted and seen(shared) == wanted, "both agents see every notebook, the newest copy", seen(own))
    kept = list(own.parent.glob("notebooks.avant-partage-*"))
    expect(len(kept) == 1 and seen(kept[0]) == mine, "the agent's old folder is kept", kept)
    replaced = list(shared.parent.glob("notebooks.anciens-*/nb_deux"))
    expect(len(replaced) == 1, "the older copy is kept", replaced)
    expect(not list(shared.parent.glob("*.copie*")), "no copy left half done")

    notebook(own, "nb_nouveau", 7)  # made by the agent: the SourceBook page shows it
    expect("nb_nouveau" in seen(shared), "a new notebook of the agent is in the shared folder", seen(shared))
    expect(sb.agent._share_sourcebook(agent) == "", "the second time changes nothing")


@check
def planning_total_from_split(sb: Sandbox) -> None:
    """When only the total of the planning budget is known (4.4), 3.2 and the grand total of 4.3 show it."""
    project = sb.new_project()
    folder = Path(project["folder"])
    fields = {**sb.sample("dossier"), "problematique": "Constats :\n- Un registre perdu", "budget_execution_k": [20, 60], "budget": {}, "repartition": {
        "annees": ["2026-2027"], "contributeurs": [{"nom": "Service", "investissements": [0], "depenses": [8]}]}}
    has(sb.tool(TOOL, {"project": str(folder), "action": "write_dossier", "dossier": fields}), "✓", "4.3 :", "4.4 :")
    text = sb.read(str(next((folder / sb.agent.PHASE_FOLDERS[1]).glob("DO_*_V1.docx"))))
    has(text, "voir 4.4", "8,0 k$", "entre 28,0 et 68,0 k$", "À préciser", "• Un registre perdu")
    split = {row: {"remuneration": k, "ressources_externes": 0, "impartition": 0, "acquisition": 0} for row, k in
             (("mise_en_oeuvre", 5), ("gestion_projet", 2), ("gestion_risques", 1), ("aleas", 0), ("imprevus", 0))}
    has(sb.tool(TOOL, {"project": str(folder), "action": "write_dossier", "dossier": {**fields, "budget": split}}), "✓")
    has(sb.read(str(next((folder / sb.agent.PHASE_FOLDERS[1]).glob("DO_*_V2.docx")))),
        "voir 4.3", "62,5 %", "25 %", "12,5 %")


@check
def warnings(sb: Sandbox) -> None:
    """An error the plugin works around is told: a figure left out, a broken file, board, notebook or project."""
    project = sb.new_project()
    base, root = {"project": project["folder"]}, Path(project["folder"])
    home = Path(sb.info()["hermes_home"])
    phases_route = f"/workspace/{project['id']}/phases"
    expect(get(sb, phases_route)["warnings"] == [] and get(sb, "/projects")["warnings"] == [], "nothing to report")

    # Figures: missing, unreadable, misnamed, one year too few; the checks that cannot run say so.
    wrong = sb.sample("affaires")
    del wrong["couts"]["execution"]["aleas"]["acquisition"]
    del wrong["parties_prenantes"], wrong["gouvernance"]
    wrong["couts"]["planification"]["mise_en_oeuvre"] = {"remuneration": "12 à 15", "externes": 3}
    wrong["risques"][0]["impact"] = 7
    wrong["montage"]["sources"][0]["depenses"] = [50]
    wrong["jalons"].append("Fin")
    has(sb.tool(TOOL, {**base, "action": "write_affaires", "affaires": wrong}), "✓", "Réserve pour aléas",
        "« 12 à 15 » illisible", "Champs vides", "gouvernance, parties_prenantes.", "mise_en_oeuvre.externes", "3.2 : Adoption lente", "1 montant(s) pour 2 années",
        "jalons : 1 ligne(s)", "5.1 : la part des réserves", "5.2 : l'égalité", "5.4 : l'égalité")
    wrong = sb.sample("dossier")
    del wrong["budget"]["aleas"]["impartition"]
    wrong["repartition"]["contributeurs"][0]["depenses"] = 20  # not a list
    has(sb.tool(TOOL, {**base, "action": "write_dossier", "dossier": wrong}), "✓", "4.3 :", "« 20 » illisible",
        "4.4 : l'égalité")
    has(sb.tool(TOOL, {**base, "action": "write_fiche", "fiche": "{"}), "✗", "⚠", "JSON")

    # A Word document, then a board, that cannot be read: in the agent's answer, and on the page at every refresh.
    fiche = root / sb.agent.PHASE_FOLDERS[0] / "FI_20270115_Labo_V1.docx"
    fiche.write_bytes(b"not a Word file")
    has(sb.tool(TOOL, {**base, "action": "resume"}), "⚠", fiche.name, "non lus")
    has(str(get(sb, phases_route)["warnings"]), fiche.name)
    fiche.unlink()
    broken = home / "kanban" / "boards" / "casse"
    broken.mkdir()
    (broken / "kanban.db").write_bytes(b"not a database" * 100)
    recover = next(m for _n, m in list(sys.modules.items()) if "_last_recover" in vars(m))
    recover._last_recover = -1000.0
    has(str(get(sb, "/projects")["warnings"]), "casse")

    # An error nothing expected is an answer, not a crash.
    original = sb.agent.list_projects
    sb.agent.list_projects = lambda: 1 / 0
    sb.agent.log.disabled = True  # its details go to the log, not in this report
    try:
        has(sb.tool(TOOL, {"action": "list_projects"}), "✗ Erreur imprévue", "ZeroDivisionError")
    finally:
        sb.agent.list_projects = original
        sb.agent.log.disabled = False

    # A project whose folder was moved is told, not just gone from the list.
    root.rename(root.with_name("ailleurs"))
    listed = get(sb, "/projects")
    expect(not listed["projects"], "the project is no longer listed", listed)
    has(str(listed["warnings"]), "introuvable", "Projet test")


# --- Bugs found by reading the code (0.0.73): each stays fixed ----------------------------------------------

@check
def look_alike_names(sb: Sandbox) -> None:
    """Two projects whose names give the same kanban board: the second is refused, the first keeps its board."""
    long = "Remplacement de la solution de gestion des laboratoires"
    first = sb.new_project(long + " A")
    boards = {p.name for p in (Path(sb.info()["hermes_home"]) / "kanban" / "boards").iterdir()}
    answer = sb.tool(TOOL, {"action": "create", "name": long + " B", "parent": str(sb.work)})
    has(answer, "Nothing created", "board")
    expect(not (sb.work / (long + " B")).exists(), "no folder is left", answer)
    post(sb, f"/workspace/{first['id']}/delete", {"confirm": long + " A"})
    expect(boards, "the first project had a board")
    ok(sb.tool(TOOL, {"action": "create", "name": long + " B", "parent": str(sb.work)}))


@check
def later_steps_wait_their_turn(sb: Sandbox) -> None:
    """card_start and card_wait on a later step say no, instead of ✓, and the board keeps one open step."""
    project = sb.new_project()
    for action in ("card_start", "card_wait"):
        has(sb.tool(TOOL, {"action": action, "project": project["folder"], "card": "besoin", "summary": "x"}), "✗")
        board = cards(sb, project, 1)
        expect([c["status"] for c in board[1:]] == ["todo"] * (len(board) - 1), "the later steps stay to do", board)


@check
def chats_with_accents(sb: Sandbox) -> None:
    """« Supprimer » finds the chats of a project whose path has capital accents, and keeps those it shares."""
    import sqlite3
    first, other = sb.new_project("Évaluation VMware"), sb.new_project("École numérique")
    db = Path(sb.info()["hermes_home"]) / "profiles" / "uqac" / "state.db"
    texts = {"mine": first["folder"], "json": json.dumps({"project": first["folder"]}),
             "tool-call": json.dumps([{"arguments": json.dumps({"path": first["folder"] + "\\\\AGENTS.md"})}]),
             "shared": f"{first['folder']}, puis {other['folder']}",
             "shared-text": f"{other['folder']} et {first['folder']}",
             "shared-json": json.dumps([first["folder"], other["folder"]]), "none": "bonjour"}
    conn = sqlite3.connect(db)
    conn.execute("CREATE TABLE IF NOT EXISTS sessions (id TEXT PRIMARY KEY, display_name TEXT, message_count INTEGER)")
    conn.execute("CREATE TABLE IF NOT EXISTS messages (session_id TEXT, content TEXT, tool_calls TEXT)")
    for sid, text in texts.items():
        conn.execute("INSERT INTO sessions (id, display_name, message_count) VALUES (?, ?, 1)", (sid, sid))
        conn.execute("INSERT INTO messages (session_id, content) VALUES (?, ?)", (sid, text))
    conn.commit()
    conn.close()
    found = {c["id"] for c in get(sb, f"/workspace/{first['id']}/delete-plan")["chats"]}
    expect(found == {"mine", "json", "tool-call"}, "the chats about this project only", found)


@check
def small_inputs(sb: Sandbox) -> None:
    """An empty path copies nothing; a URL with parentheses is kept; a control character leaves Word files readable."""
    from xml.etree import ElementTree
    project = sb.new_project()
    base, root = {"project": project["folder"]}, Path(project["folder"])
    here = os.getcwd()
    os.chdir(sb.write("ailleurs/secret.txt", "x").rsplit("secret.txt", 1)[0])  # what an empty path would copy
    try:
        has(sb.tool(TOOL, {**base, "action": "save_file"}), "✗")
    finally:
        os.chdir(here)
    expect(not list((root / sb.agent.PHASE_FOLDERS[0] / "userfileinput").iterdir()), "nothing is copied")
    url = "https://fr.wikipedia.org/wiki/LIMS_(logiciel)"
    for _ in range(2):
        sb.tool(TOOL, {**base, "action": "web_refs", "refs": [{"url": url, "title": "LIMS", "note": "définition (courte)"}]})
    expect(sb.agent.web_refs(root, 1) == [("LIMS", url, "définition (courte)")], "the page, once", sb.agent.web_refs(root, 1))
    ok(sb.tool(TOOL, {**base, "action": "write_fiche", "fiche": {**sb.sample("fiche"), "difficultes": "Collé\x02 du PDF"}}))
    with zipfile.ZipFile(next((root / sb.agent.PHASE_FOLDERS[0]).glob("FI_*.docx"))) as z:
        ElementTree.fromstring(z.read("word/document.xml"))
    ok(sb.tool(TOOL, {**base, "action": "save_state", "step": "1a", "next": "Continuer"}))
    note = get(sb, f"/workspace/{project['id']}/phases")["phases"][0]["resume"]
    expect(not note.get("pending"), "no question waits for the user", note)


@check
def restart_twice(sb: Sandbox) -> None:
    """A phase restarted twice in the same minute: both sets of files are archived, none replaces the other."""
    project = sb.new_project()
    base, root = {"project": project["folder"]}, Path(project["folder"])
    for title in ("Un", "Deux"):
        ok(sb.tool(TOOL, {**base, "action": "write_fiche", "fiche": {**sb.sample("fiche"), "titre": title}, "short_title": "Labo"}))
        ok(sb.tool(TOOL, {**base, "action": "restart_phase", "phase": 1}))
    kept = list((root / sb.agent.PHASE_FOLDERS[0] / "_archive").glob("*/FI_*.docx"))
    expect(len(kept) == 2, "both versions are in the archives", kept)


@check
def question_rounds_follow(sb: Sandbox) -> None:
    """Rounds of questions keep one file name and rising versions; the page reads the last one, letters and section."""
    project = sb.new_project()
    base = f"/workspace/{project['id']}/cadrage"
    question = {"text": "Pour quand ?", "recommended": "a", "section": "Échéance",
                "choices": [{"letter": "a", "label": "Automne"}, {"letter": "b", "label": "Hiver"}]}
    names = [post(sb, base + "/round", {"questions": [{**question, "text": f"Ronde {n} ?"}]})["file"] for n in range(1, 13)]
    expect(names == [f"cadrageQuestionsV0.{n}.md" for n in range(1, 13)], "the file names", names)
    first = get(sb, base)["files"][0]
    post(sb, base + "/answer", {"path": names[-1], "qid": first["questions"][0]["id"], "letter": "B"})
    names.append(post(sb, base + "/round", {"questions": [{**question, "text": "Ronde **13** ?"}]})["file"])
    files = get(sb, base)["files"]
    expect(files[0]["clarity"]["answered"] == 0, "the new round does not get an earlier round's answer", files)
    expect([f["path"] for f in files] == [names[-1]], "only the last version", files)
    seen = files[0]["questions"][0]
    expect((seen["text"], seen["section"], len(seen["choices"]), seen["recommended"]) == ("Ronde 13 ?", "Échéance", 2, "A"),
           "the question read back", seen)


@check
def resume_note_whole(sb: Sandbox) -> None:
    """A resume note whose text has headings or the note's own labels is read back whole, and leaves nothing behind."""
    project = sb.new_project()
    root = Path(project["folder"])
    note = {"action": "save_state", "project": project["folder"], "step": "1a", "next": "Rédiger", "pending": ["Quand ?"],
            "summary": "Vu :\n## Besoin\nÉtape : autre chose\n# Fin"}
    ok(sb.tool(TOOL, note))
    before = (root / "AGENTS.md").read_text(encoding="utf-8")
    ok(sb.tool(TOOL, note))
    after = (root / "AGENTS.md").read_text(encoding="utf-8")
    expect(len(after.splitlines()) == len(before.splitlines()), "saving again replaces the note", after)
    state = sb.agent.read_state(root)
    expect((state["step"], state["next"], state["pending"]) == ("1a", "Rédiger", "- Quand ?"), "every field", state)
    has(state["summary"], "Besoin", "autre chose", "Fin")


@check
def project_paths(sb: Sandbox) -> None:
    """A document read by its path in the project; a folder named like a Windows variable; a phase line that is gone."""
    project = sb.new_project("Budget %TEMP% 2027")
    base, root = {"project": project["folder"]}, Path(project["folder"])
    ok(sb.tool(TOOL, {**base, "action": "write_fiche", "fiche": sb.sample("fiche"), "short_title": "Labo"}))
    path = next((root / sb.agent.PHASE_FOLDERS[0]).glob("FI_*.docx")).relative_to(root).as_posix()
    has(sb.tool(TOOL, {**base, "action": "read_fiche", "path": path}), "Texte actuel du document")
    agents_md = root / "AGENTS.md"
    lines = agents_md.read_text(encoding="utf-8").splitlines()
    agents_md.write_text("\n".join(l for l in lines if not l.startswith(("Phase courante", "Tableau kanban"))), encoding="utf-8")
    ok(sb.tool(TOOL, {**base, "action": "start_phase", "phase": 2}))
    expect(get(sb, f"/workspace/{project['id']}/phases")["current"] == 2, "the project is in phase 2",
           agents_md.read_text(encoding="utf-8"))
    agents_md.write_text("\ufeff# Autre titre\n" + agents_md.read_text(encoding="utf-8").split("\n", 1)[1], encoding="utf-8")
    expect(sb.agent._project_name(root) == "Autre titre", "the title is read after a BOM", sb.agent._project_name(root))
    reply = post(sb, f"/workspace/{project['id']}/delete", {"confirm": "Autre titre"})
    expect(reply["ok"] and not root.exists(), "the project is deleted", reply)


@check
def setup_tool_schema(sb: Sandbox) -> None:
    """Every action the setup tool asks the agent to call is in the schema the model receives."""
    fields = sb.context.tools["uqac_setup"]["schema"]["parameters"]["properties"]
    expect("backup_folder" in fields["action"]["enum"] and "name" in fields, "backup_folder and its name", fields)


# --- The dashboard routes ---------------------------------------------------------------------------------

@check
def cadrage_routes(sb: Sandbox) -> None:
    """The question rounds and answers: saved, read back, replaced; each bad input has its error code."""
    project = sb.new_project()
    base = f"/workspace/{project['id']}/cadrage"
    question = {"text": "Pour quand ?", "recommended": "A",
                "choices": [{"letter": "A", "label": "Automne"}, {"letter": "B", "label": "Hiver"}]}
    post(sb, base + "/round", {"questions": [question] * 6}, 400, "too_many")
    post(sb, base + "/round", {"questions": [{**question, "recommended": "D"}]}, 400, "bad_rec")
    post(sb, base + "/round", {"questions": [{**question, "choices": question["choices"][:1]}]}, 400, "bad_choice")
    path = post(sb, base + "/round", {"questions": [question]})["file"]
    answer = {"path": path, "qid": "Q1"}
    post(sb, base + "/answer", {**answer, "letter": "C"}, 400, "bad_choice")
    post(sb, base + "/answer", answer, 400, "empty")
    post(sb, base + "/answer", {**answer, "qid": "Q9", "letter": "A"}, 400, "bad_question")
    post(sb, base + "/answer", {**answer, "path": "../AGENTS.md", "letter": "A"}, 400, "bad_path")
    post(sb, base + "/answer", {**answer, "other": "x" * 2001}, 400, "too_long")
    post(sb, base + "/answer", {**answer, "letter": "A"})
    post(sb, base + "/answer", {**answer, "letter": "B", "other": "ou plus tard"})
    state = get(sb, base)["files"][0]
    expect(state["answers"]["Q1"]["answer"] == "B. Hiver ; Autre : ou plus tard", "the last answer counts", state)
    expect(state["clarity"]["answered"] == 1, "the clarity report", state)
    expect(sb.api("GET", "/workspace/unknown/cadrage")["status"] == 404, "an unknown project")


@check
def installation_alerts(sb: Sandbox) -> None:
    """The home warns about the installation only for what UQAC projects need, never for another plugin turned off."""
    sb.reset(agent_installed=False)
    has(" ".join(get(sb, "/setup")["issues"]), "L'agent « uqac » n'est pas installé", "/uqac init")
    sb.reset()
    agent = next(a for a in sb.agent.existing_agents() if a.name == "uqac")
    names = [sb.agent.PLUGIN_NAME, "memory-wiki", "sourcebook", "autre"]
    for name in names:
        (agent.home / "plugins" / name).mkdir(parents=True, exist_ok=True)
        manifest = agent.home / "plugins" / name / "plugin.yaml"
        if not manifest.is_file():
            manifest.write_text(f"name: {name}\nversion: 1.0.0\n", encoding="utf-8")
    config = agent.home / "config.yaml"

    def issues(enabled: list[str], updates: list[str] = []) -> list[str]:  # noqa: B006 — only read
        data = sb.agent._read_yaml(config)
        data["plugins"] = {**(data.get("plugins") or {}), "enabled": enabled}
        config.write_text(json.dumps(data), encoding="utf-8")
        (agent.home / "plugin-update-checks").mkdir(exist_ok=True)
        (agent.home / "plugin-update-checks" / "results.json").write_text(json.dumps(
            [{"name": n, "current": "", "latest": "b" * 40, "update_available": True} for n in updates]), encoding="utf-8")
        return get(sb, "/setup")["issues"]
    expect(issues(names) == [], "all in order: no alert", issues(names))
    expect(issues(names[:3], ["autre", "sourcebook"]) == [], "another plugin turned off, other updates: no alert")
    found = issues(["memory-wiki"])
    expect(len(found) == 2 and "UQAC" in found[0].upper() and "sourcebook" in found[1] and all("désactivé" in f for f in found),
           "what UQAC needs is turned off", found)
    found = issues(names, [names[0]])
    expect(len(found) == 1 and "nouvelle version du plugin UQAC" in found[0], "an update waits", found)


@check
def page_routes(sb: Sandbox) -> None:
    """What the UQAC Projets page calls: cards, comments, documents, opening files; nothing outside the project."""
    project = sb.new_project()
    base = f"/workspace/{project['id']}"
    card = cards(sb, project, 1)[0]
    home = next(p for p in get(sb, "/projects")["projects"] if p["id"] == project["id"])
    expect(home["next_step"] == card["title"] and home["approve"] is False, "the home gives the next action", home)
    post(sb, base + "/card", {"phase": 1, "task": card["id"]}, 400, "empty")
    post(sb, base + "/card", {"phase": 9, "task": card["id"], "title": "x"}, 400, "bad_phase")
    post(sb, base + "/card/comment", {"phase": 1, "task": card["id"], "body": "Bonjour"})
    post(sb, base + "/card", {"phase": 1, "task": card["id"], "title": "Nouveau titre"})
    detail = get(sb, base + "/card", phase=1, task=card["id"])
    has(str(detail), "Bonjour", "Nouveau titre")
    post(sb, base + "/card", {"phase": 1, "task": card["id"], "status": "done"})
    expect(cards(sb, project, 1)[1]["current"], "a step finished in the page makes the next one current")
    expect("Projet test" in get(sb, base + "/document", path="AGENTS.md")["text"], "a document is shown")
    expect(sb.api("GET", base + "/document", query={"path": "../../secret.md"})["status"] == 404, "outside is refused")
    post(sb, base + "/open", {"what": "folder"})
    expect(guard.calls[-1]["kind"] == "open", "the folder is opened", guard.calls)
    post(sb, base + "/open", {"what": "file", "path": "../.."}, 404, "not_found")
    post(sb, base + "/open", {"what": "fiche"}, 404, "not_found")
    expect(sb.api("GET", base + "/audio", query={"phase": 1, "number": 1, "card": "../x"})["status"] == 404, "bad key")


REPORT = """Fichier : x.docx

## Texte actuel du document

# Dossier d'affaires
| Code du projet | À attribuer |
| Approuvé par | À préciser |
### 1.1. Contexte
Coût annuel actuel : À préciser. Les colonnes restent « À préciser » tant que tout manque.
#### Jalons stratégiques
| Numéro du jalon | Description | Date de fin |
| 1 | Départ | 2027-03-31 |
| 2 | Arrivée | À préciser |
### 5.1. Coût total (en k$)
| Catégorie | Rémunération | Total k$ | % |
| Étape de réalisation — phase d'exécution |  |  |  |
| Gestion de projet | À préciser | À préciser | À préciser |
| Grand total | À préciser | À préciser | À préciser |
#### Solutions envisagées
| Options | Adéquation avec les besoins | Éléments à considérer |
| 1. S1 Alpha (recommandée) | Bonne : oui | Coût : À préciser k$ / Durée : 3 mois |
| 2. S2 Bêta | Partielle : non | Coût : 12 k$ / Durée : 6 mois |
| 3. S20 Gamma | Élevée : oui | Coût : 90 k$ / Durée : 9 mois |
### 2.2. Solution recommandée
Solution de rechange : S2 Bêta, si Alpha échoue (hypothèse à confirmer).

## Commentaires (0)

Aucun commentaire.
"""


@check
def document_reading(sb: Sandbox) -> None:
    """What the page reads in a deliverable: what is « À préciser » without the computed totals, solutions, dates."""
    dr = sb.module("doc_review")
    doc = dr.blocks(REPORT)
    found = [(m["section"], m["label"], m["fields"], m["kind"]) for m in dr.missing(doc)]
    wanted = [("Dossier d'affaires", "Code du projet", [], "other"), ("Dossier d'affaires", "Approuvé par", [], "people"),
              ("1.1. Contexte", "Coût annuel actuel", [], "costs"),
              ("Jalons stratégiques", "Arrivée", ["Date de fin"], "dates"),
              ("5.1. Coût total (en k$)", "phase d'exécution · Gestion de projet", ["Rémunération"], "costs"),
              ("Solutions envisagées", "S1 Alpha (recommandée)", ["Coût"], "costs")]
    expect(found == wanted, "the entries « À préciser »", "\n".join(map(str, found)))
    compared = dr.solutions(doc)
    expect([(o["name"], o["recommended"], o["fallback"], o["level"]) for o in compared["options"]] ==
           [("S1 Alpha", True, False, 2), ("S2 Bêta", False, True, 1), ("S20 Gamma", False, False, 3)], "options", compared)
    expect(compared["options"][0]["values"]["Coût"] == "À préciser", "no « À préciser k$ »", compared["options"][0])
    expect(dr.deadline(doc) == "2027-03-31" and dr.hypotheses(doc) == 1, "last date, hypotheses", dr.deadline(doc))


@check
def people_concerned(sb: Sandbox) -> None:
    """The people of the project on the page, each with what they do: from the fiche, then the dossier d'affaires."""
    project = sb.new_project()
    base, route = {"project": project["folder"], "short_title": "Labo"}, f"/workspace/{project['id']}/phases"
    expect(get(sb, route)["summary"]["people"] == [], "nobody before the fiche")
    fiche = {**sb.sample("fiche"), "promotrice_nom": "Ann Roy", "promotrice_courriel": "ann@example.org", "promotrice_service": "STI",
             "initiatrice_nom": "Ann Roy", "mandataire_nom": "À préciser (un membre du STI ; hypothèse à confirmer)",
             "parties_prenantes": ["Bibliothèque — responsabilité : Met à l'essai la solution", "Labo — Vice-rectorat", "Registrariat (hypothèse à confirmer)"]}
    ok(sb.tool(TOOL, {**base, "action": "write_fiche", "fiche": fiche}))
    ann, lead, library, labo, registrar = get(sb, route)["summary"]["people"]
    expect(ann["roles"] == ["Personne promotrice", "Personne initiatrice"] and len(ann["responsibilities"]) == 2
           and (ann["email"], ann["service"]) == ("ann@example.org", "STI"), "one entry for two roles", ann)
    expect(lead["unknown"] and lead["to_confirm"] and lead["name"] == "À préciser (un membre du STI)", "an unknown name stays", lead)
    expect((library["name"], library["responsibilities"]) == ("Bibliothèque", ["Met à l'essai la solution"]), "its duty", library)
    expect(labo["name"] == "Labo — Vice-rectorat", "a dash in a name is not a duty", labo)
    expect(registrar["name"] == "Registrariat" and registrar["to_confirm"] and registrar["responsibilities"] == ["Bénéficie du projet"],
           "a group without a duty", registrar)
    affaires = {**sb.sample("affaires"), "parties_prenantes": [{"partie": "Finances (nom À préciser)", "roles": "• Budget\n• Suivi"}]}
    ok(sb.tool(TOOL, {**base, "action": "write_affaires", "affaires": affaires}))
    last = get(sb, route)["summary"]["people"][5:]
    expect([(p["name"], p["unknown"], p["group"], p["responsibilities"]) for p in last] == [("Finances", True, "execution", ["Budget", "Suivi"])],
           "who carries the project out", last)


@check
def page_review(sb: Sandbox) -> None:
    """Reading, completing and approving a deliverable in the page: bound to the version shown, done by the agent."""
    project = sb.new_project()
    folder, base = project["folder"], f"/workspace/{project['id']}"
    expect(get(sb, base + "/review")["document"] is None, "no document yet")
    fiche = {**sb.sample("fiche"), "titre": "Essai de relecture", "promoteur": ""}
    ok(sb.tool(TOOL, {"action": "write_fiche", "project": folder, "fiche": fiche, "short_title": "Essai"}))
    doc = get(sb, base + "/review", kind="fiche")["document"]
    expect(doc["readable"] and doc["version"] == "V1" and any(b["type"] == "heading" for b in doc["blocks"]), "document", doc)
    ask = {"document": "fiche", "file": doc["file"], "sha": doc["sha"]}
    post(sb, base + "/request", {**ask, "kind": "approval"}, 409, "not_now")  # its step is not the current one
    post(sb, base + "/request", {**ask, "kind": "values", "items": [{"label": "Nom", "value": "  "}]}, 400, "empty")
    post(sb, base + "/request", {**ask, "kind": "nope"}, 400, "bad_kind")
    post(sb, base + "/request", {**ask, "sha": "0", "kind": "values", "items": [{"label": "a", "value": "b"}]}, 409, "changed")
    trick = "Julie Tremblay\n## Autre\nStatut : traitée"
    made = post(sb, base + "/request", {**ask, "kind": "values", "items": [
        {"section": "Personnes", "label": "Personne promotrice — Nom", "value": trick}]})["request"]
    expect(made["open"] and made["count"] == 1, "the user's text cannot change the request", made)
    report = sb.tool(TOOL, {"action": "resume", "project": folder})
    has(report, "Demandes de la page UQAC Projets à traiter (1)", made["path"], "Julie Tremblay ## Autre")
    expect("⚠" not in report.split("Demandes de la page")[1].split("## Tableau")[0], "the document is the same", report)
    has(sb.tool(TOOL, {"action": "page_request_done", "project": folder, "path": "../x.md", "summary": "x"}), "✗")
    has(sb.tool(TOOL, {"action": "page_request_done", "project": folder, "path": made["path"]}), "✗")
    ok(sb.tool(TOOL, {"action": "page_request_done", "project": folder, "path": made["path"], "summary": "Nom ajouté."}))
    seen = get(sb, base + "/phases")["summary"]
    expect(not seen["requests"][0]["open"] and seen["requests"][0]["result"] == "Nom ajouté.", "closed", seen["requests"])
    expect(seen["missing"]["fiche"] == len(doc["missing"]), "the count of « À préciser »", seen["missing"])
    post(sb, base + "/request/cancel", {"path": made["path"]}, 409, "closed")

    for card in cards(sb, project, 1):
        if card["key"].startswith("approbation"):
            break
        finish_step(sb, folder, card["key"])
    expect(get(sb, base + "/review", kind="fiche")["document"]["approval"]["can"], "the approval step is the current one")
    listed = next(p for p in get(sb, "/projects")["projects"] if p["id"] == project["id"])
    expect(listed["approve"] and listed["next_step"] == card["title"], "« À faire aujourd'hui » offers the approval", listed)
    first = post(sb, base + "/request", {**ask, "kind": "approval"})["request"]
    post(sb, base + "/request", {**ask, "kind": "approval"}, 409, "not_now")  # once is enough
    post(sb, base + "/request/cancel", {"path": first["path"]})
    second = post(sb, base + "/request", {**ask, "kind": "approval"})["request"]
    expect(second["path"] != first["path"], "a new request never replaces another", second)
    ok(sb.tool(TOOL, {"action": "write_fiche", "project": folder, "fiche": fiche, "short_title": "Essai"}))  # V2
    has(sb.tool(TOOL, {"action": "resume", "project": folder}), "a changé depuis cette demande", "N'enregistre PAS")
    post(sb, base + "/request", {**ask, "kind": "values", "items": [{"label": "a", "value": "b"}]}, 409, "changed")
    home = next(p for p in get(sb, "/projects")["projects"] if p["id"] == project["id"])
    expect(not home["approve"], "decided in the page: the approval is no longer offered", home)
    expect(home["requests"] == 1 and home["missing"] and home["phase_spans"][0]["phase"] == 1, "the home's card", home)


@check
def delete_project(sb: Sandbox) -> None:
    """« Supprimer » needs the exact name, then removes the folder, boards and entry of that project only."""
    other, project = sb.new_project("Autre"), sb.new_project("À supprimer")
    base = f"/workspace/{project['id']}"
    plan = get(sb, base + "/delete-plan")
    has(str(plan), "a-supprimer")
    post(sb, base + "/delete", {"confirm": "autre chose"}, 400, "not_confirmed")
    expect(Path(project["folder"]).is_dir(), "nothing is deleted without the name")
    report = post(sb, base + "/delete", {"confirm": "À supprimer"})
    expect(report["ok"] and not Path(project["folder"]).exists(), "the folder is deleted", report)
    left = [p["name"] for p in get(sb, "/projects")["projects"]]
    expect(left == ["Autre"] and Path(other["folder"]).is_dir(), "the other project stays", left)


@check
def page_from_another_agent(sb: Sandbox) -> None:
    """The page opened from the default agent: the uqac agent's project listed once, not « lost », and deletable."""
    project = sb.new_project()
    home = Path(sb.info()["hermes_home"])
    recover = next(m for _n, m in list(sys.modules.items()) if "_last_recover" in vars(m))
    usual = os.environ["HERMES_HOME"]
    os.environ["HERMES_HOME"] = str(home)
    try:
        recover._last_recover = -1000.0
        listed = get(sb, "/projects")
        expect([p["id"] for p in listed["projects"]] == [project["id"]], "the same project, once", listed)
        expect(listed["warnings"] == [], "nothing was lost", listed["warnings"])
        entries = get(sb, f"/workspace/{project['id']}/delete-plan")
        expect(str(entries).count(project["id"]) == 1, "one entry, no copy", entries)
        expect("'agent': 'uqac'" in str(entries), "the entry is the uqac agent's", entries)
        report = post(sb, f"/workspace/{project['id']}/delete", {"confirm": "Projet test"})
        expect(report["ok"], "it is deleted", report)
    finally:
        os.environ["HERMES_HOME"] = usual
    left = [db for db in home.rglob("projects.db") if project["id"] in str(sb.agent._project_paths(db))]
    expect(not left, "no entry is left in Hermes", left)


# --- The harness itself ------------------------------------------------------------------------------------

@check
def ai_interfaces(sb: Sandbox) -> None:
    """The MCP server and the HTTP API of the harness answer, and the HTTP API refuses other sites."""
    import anyio
    from starlette.testclient import TestClient
    import http_api
    import mcp_api

    async def talk() -> tuple[set[str], str, str]:
        from mcp import Client
        async with Client(mcp_api.build(sb)) as client:
            listed = {t.name for t in (await client.list_tools()).tools}
            reply = await client.call_tool("call_plugin_tool", {"name": TOOL, "arguments": {"action": "list_projects"}})
            wrong = await client.call_tool("read_file", {"path": str(REPO / "README.md")})
            return listed, str(reply.content), str(wrong.content)

    names, reply, error = anyio.run(talk)
    has(error, "PermissionError", "outside the sandbox")
    expect({"guide", "reset", "call_plugin_tool", "uqac_command", "dashboard_api", "run_checks"} <= names, "tools", names)
    direct = sb.tool(TOOL, {"action": "list_projects"})
    expect(direct.splitlines()[0][:40] in reply, "the MCP answer is the tool's", reply)

    client = TestClient(http_api.build(sb), base_url="http://127.0.0.1:8765")
    expect(client.get("/test/info").json()["work_folder"] == str(sb.work), "info")
    made = client.post("/test/project", json={"name": "Par HTTP"}).json()
    listed = client.get(API_PREFIX + "/projects").json()["projects"]
    expect([p["id"] for p in listed] == [made["id"]], "the plugin's own routes are served", listed)
    expect(client.post("/test/tool/none", json={}).status_code == 400, "an unknown tool is a 400")
    expect(client.get("/test/info", headers={"Host": "evil.example"}).status_code == 400, "another host is refused")
    expect(client.post("/test/reset", json={}, headers={"Origin": "https://evil.example"}).status_code == 403,
           "another site is refused")


# --- Running -------------------------------------------------------------------------------------------------

def run(sandbox: Sandbox, names: list[str]) -> list[dict[str, Any]]:
    results = []
    for name in names:
        start = time.perf_counter()
        result: dict[str, Any] = {"check": name, "proves": (CHECKS[name].__doc__ or "").strip(), "ok": True}
        try:
            sandbox.reset()
            CHECKS[name](sandbox)
        except Exception as exc:  # noqa: BLE001 — every failure is reported
            where = [f for f in traceback.extract_tb(exc.__traceback__)][-6:]
            result.update(ok=False, error=f"{type(exc).__name__}: {exc}",
                          where=[f"{Path(f.filename).name}:{f.lineno} {f.line}" for f in where])
        result["seconds"] = round(time.perf_counter() - start, 2)
        results.append(result)
    return results
