"""The presentation video of a finished phase: 2 to 3 minutes, in French, for the client and UQAC management.

The agent writes a scenario (scenes: on-screen text, narration, sources) from the documents of that phase only; this
module checks it, the user approves it, then it is rendered in the background:

    <phase folder>/video/scenario.json                              the scenario being prepared, and its approval
    <phase folder>/video/etat.json                                  the user's choice and the state of the rendering
    <phase folder>/video/<AAAAMMJJ>_<CODE>_Presentation_V<n>.mp4    the video, with its scenario beside it (.json)

The slides are this module's own HTML, turned into a video by HyperFrames, which only « /uqac init video » installs, in
<Hermes>/plugin-data/uqac-project-management/video-renderer/. Background pictures may come from the ComfyUI of this
computer, when config.yaml says so:

    plugins:
      entries:
        uqac-project-management:
          video:
            comfyui: http://127.0.0.1:8188
            image_workflow: <a ComfyUI workflow in API format that makes a picture from a prompt>
            clip_workflow: <the same for a short clip, for the opening>

Openspec: openspec/specs/phase-video.
"""

from __future__ import annotations

import contextlib
import contextvars
import hashlib
import html
import json
import os
import re
import shutil
import subprocess
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path
from typing import Any

HYPERFRAMES, GSAP = "0.10.85", "3.15.1"
NODE_MIN = (22, 19)
FOLDER = "video"
MIN_S, MAX_S = 120, 180
LEAD_S, TAIL_S = 0.35, 0.8  # silence before and after each scene's narration
MIN_SCENES, MAX_SCENES = 5, 14
RENDER_TIMEOUT_S = 20 * 60
PICTURES_MAX = 6
PICTURE_TIMEOUT_S = 240
READABLE = {".docx", ".md", ".txt", ".csv"}
LEFT_OUT = {FOLDER, "_archive", "comparaisons"}  # folders of a phase that are not its documents
APPROVE, CORRECT, LATER, NEVER = "Approuver", "Corriger", "Plus tard", "Pas pour cette phase"
ASKED, CORRECTION = "demandée", "correction"  # « offer » in etat.json: what the user asked for in the page
CORRECTION_MAX = 2000
HUES = {1: "#6366f1", 2: "#8b5cf6", 3: "#b84fd3", 4: "#dc4f93", 5: "#ea6a57", 6: "#d98e2b"}  # desktop/plugin.js PHASE_LOOK
SKIES = {1: "#4b48cc", 2: "#6b3fd4", 3: "#9638b8", 4: "#bb367c", 5: "#c2463c", 6: "#a8611c"}
INSTALL_HINT = "/uqac init video"

# Scene kind → its fields: (longest text, needed) for a text; (fewest, most, item) for a list, where the item is a
# longest text or fields of its own.
KINDS: dict[str, dict[str, Any]] = {
    "titre": {"titre": (70, True), "sous_titre": (130, False)},
    "points": {"titre": (60, True), "points": (2, 5, 95)},
    "chiffres": {"titre": (60, True), "chiffres": (1, 4, {"valeur": (14, True), "libelle": (60, True)})},
    "comparaison": {"titre": (60, True), "colonnes": (2, 3, {"nom": (40, True), "points": (1, 4, 50), "retenue": bool})},
    "etapes": {"titre": (60, True), "etapes": (2, 6, {"nom": (36, True), "detail": (60, False)})},
    "decision": {"titre": (60, True), "decision": (160, True), "raisons": (0, 3, 95)},
    "suite": {"titre": (60, True), "points": (1, 4, 95)},
}
NARRATION = (40, 600)
IMAGE_MAX = 200


def _ua() -> Any:
    """uqac_agent; the dashboard replaces this function with its own copy of the module."""
    try:
        from . import uqac_agent
    except ImportError:
        import uqac_agent  # type: ignore[no-redef]
    return uqac_agent


def _audio() -> Any:
    """step_audio; the dashboard replaces this one too."""
    from . import step_audio
    return step_audio


# --- Files --------------------------------------------------------------------------------------------------

def _phase_dir(root: Path, phase: int) -> Path:
    return root / _ua().PHASE_FOLDERS[phase - 1]


def _read(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (FileNotFoundError, NotADirectoryError):
        return {}
    except (OSError, ValueError) as exc:
        _ua().warn(f"Fichier de la vidéo illisible : {path}", exc)
        return {}


def _write(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.name}.{os.getpid()}-{threading.get_ident()}.tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
    for attempt in range(20):  # Windows refuses to replace a file the page is reading at that moment
        try:
            os.replace(tmp, path)
            return
        except PermissionError:
            if attempt == 19:
                tmp.unlink(missing_ok=True)
                raise
            time.sleep(0.05)


_STATE_LOCK = threading.RLock()


def _state_file(root: Path, phase: int) -> Path:
    return _phase_dir(root, phase) / FOLDER / "etat.json"


def _scenario_file(root: Path, phase: int) -> Path:
    return _phase_dir(root, phase) / FOLDER / "scenario.json"


def _update_state(root: Path, phase: int, **values: Any) -> dict[str, Any]:
    with _STATE_LOCK:
        state = {**_read(_state_file(root, phase)), **values}
        _write(_state_file(root, phase), state)
        return state


def _sha(scenes: Any) -> str:
    return hashlib.sha256(json.dumps(scenes, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()


def _version(path: Path) -> int:
    m = re.search(r"_V(\d+)$", path.stem)
    return int(m.group(1)) if m else 0


def _deliverables(root: Path, phase: int) -> list[Path]:
    """The latest version of each Word deliverable of the phase."""
    folder, found = _phase_dir(root, phase), []
    for item in _ua().DELIVERABLES:
        if item.phase == phase:
            versions = [p for p in folder.glob(f"{item.code}_*_V*.docx") if _version(p)]
            if versions:
                found.append(max(versions, key=_version))
    return found


def _marks(root: Path, phase: int) -> dict[str, str]:
    """What the deliverables are now, to know later that a video is out of date."""
    marks = {}
    for path in _deliverables(root, phase):
        try:
            marks[path.name] = hashlib.sha256(path.read_bytes()).hexdigest()
        except OSError as exc:
            _ua().warn(f"{path.name} est illisible (ouvert dans Word ?)", exc)
            marks[path.name] = ""
    return marks


def sources(root: Path, phase: int) -> list[Path]:
    """The files of the phase a scene may come from: its latest deliverables, summaries, notes and documents."""
    folder, latest, out = _phase_dir(root, phase), _deliverables(root, phase), []
    codes = tuple(f"{d.code}_" for d in _ua().DELIVERABLES)
    for path in sorted(folder.rglob("*")):
        parts = path.relative_to(folder).parts
        if (not path.is_file() or path.suffix.lower() not in READABLE or parts[0] in LEFT_OUT
                or any(p.startswith((".", "~$")) for p in parts)):
            continue
        if len(parts) == 1 and path.name.startswith(codes) and _version(path) and path not in latest:
            continue  # an earlier version of a deliverable
        out.append(path)
    return latest + [p for p in out if p not in latest]


# --- The scenario: what the agent sends, checked --------------------------------------------------------------

_NUMBER = re.compile(r"\d{1,3}(?:[ \u00a0\u2009\u202f]\d{3})+(?!\d)(?:[.,]\d+)?|\d+(?:[.,]\d+)?")


def numbers(text: str) -> dict[str, str]:
    """The numbers of a text: {the same for every way of writing it: as written}. « 48 000,00 » is « 48000 »."""
    found = {}
    for m in _NUMBER.finditer(text):
        whole, _, part = re.sub(r"[ \u00a0\u2009\u202f]", "", m.group()).replace(",", ".").partition(".")
        part = part.rstrip("0")
        found.setdefault((whole.lstrip("0") or "0") + (f".{part}" if part else ""), m.group())
    return found


def _source_text(path: Path) -> str:
    if path.suffix.lower() == ".docx":
        from . import fiche_docx
        return fiche_docx.read(path)
    return path.read_text(encoding="utf-8", errors="replace")


def _clean(value: Any) -> str:
    return " ".join(str(value if value is not None else "").split())


def _check_fields(given: dict[str, Any], fields: dict[str, Any], where: str, errors: list[str]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for name, rule in fields.items():
        value = given.get(name)
        if rule is bool:
            out[name] = value is True
        elif len(rule) == 2:
            longest, needed = rule
            text = _clean(value)
            if needed and not text:
                errors.append(f"{where} : « {name} » manque.")
            if len(text) > longest:
                errors.append(f"{where} : « {name} » a {len(text)} caractères, {longest} au plus.")
            out[name] = text
        else:
            fewest, most, item = rule
            values = value if isinstance(value, list) else [] if value in (None, "") else [value]
            if not fewest <= len(values) <= most:
                errors.append(f"{where} : « {name} » a {len(values)} élément(s), il en faut de {fewest} à {most}.")
            out[name] = []
            for n, one in enumerate(values, 1):
                spot = f"{where}, « {name} » {n}"
                if isinstance(item, dict):
                    if not isinstance(one, dict):
                        errors.append(f"{spot} : il faut les champs {', '.join(item)}.")
                        continue
                    out[name].append(_check_fields(one, item, spot, errors))
                else:
                    text = _clean(one)
                    if not text or len(text) > item:
                        errors.append(f"{spot} : {len(text)} caractères, de 1 à {item}.")
                    out[name].append(text)
    return out


def _texts(value: Any) -> list[str]:
    if isinstance(value, dict):
        return [t for v in value.values() for t in _texts(v)]
    if isinstance(value, list):
        return [t for v in value for t in _texts(v)]
    return [value] if isinstance(value, str) else []


def _inside_phase(root: Path, phase: int, given: Any) -> Path | None:
    """A source as the agent names it: from the phase folder, from the project, or in full."""
    folder, text = _phase_dir(root, phase).resolve(), str(given or "").strip().replace("\\", "/")
    for base in (folder, root.resolve()):
        try:
            path = (base / text).resolve()
            path.relative_to(folder)
        except (ValueError, OSError):
            continue
        if text and path.is_file():
            return path
    return None


def check_scenario(root: Path, phase: int, scenes: Any) -> tuple[list[dict[str, Any]], list[str]]:
    """(the scenes, cleaned; what is wrong with them)."""
    if isinstance(scenes, str):
        try:
            scenes = json.loads(scenes)
        except ValueError:
            scenes = None
    if not isinstance(scenes, list) or not all(isinstance(s, dict) for s in scenes):
        return [], ["« scenes » doit être la liste des scènes."]
    errors: list[str] = []
    if not MIN_SCENES <= len(scenes) <= MAX_SCENES:
        errors.append(f"{len(scenes)} scène(s) : il en faut de {MIN_SCENES} à {MAX_SCENES}.")
    if scenes and (scenes[0].get("kind") != "titre" or scenes[-1].get("kind") != "suite"):
        errors.append("La première scène est « titre » et la dernière est « suite ».")
    allowed = {p.resolve() for p in sources(root, phase)}
    known: dict[Path, dict[str, str]] = {}
    own_name = re.compile(rf"(?<!\w){re.escape(_ua()._project_name(root))}(?!\w)")
    out = []
    for n, scene in enumerate(scenes, 1):
        where, kind = f"Scène {n}", str(scene.get("kind") or "")
        if kind not in KINDS:
            errors.append(f"{where} : « kind » doit être {', '.join(KINDS)}.")
            continue
        extra = set(scene) - set(KINDS[kind]) - {"kind", "narration", "sources", "image"}
        if extra:
            errors.append(f"{where} ({kind}) : champ(s) inconnu(s) : {', '.join(sorted(extra))}.")
        shown = _check_fields(scene, KINDS[kind], where, errors)
        narration = _clean(scene.get("narration"))
        if not NARRATION[0] <= len(narration) <= NARRATION[1]:
            errors.append(f"{where} : « narration » a {len(narration)} caractères, de {NARRATION[0]} à {NARRATION[1]}.")
        image = _clean(scene.get("image"))
        if len(image) > IMAGE_MAX or re.search(r"\d", image):
            errors.append(f"{where} : « image » décrit un décor, sans chiffre, en {IMAGE_MAX} caractères au plus.")
        named = scene.get("sources") if isinstance(scene.get("sources"), list) else [scene.get("sources")]
        paths = []
        for source in [s for s in named if s]:
            path = _inside_phase(root, phase, source)
            if path is None:
                errors.append(f"{where} : « {source} » n'est pas un fichier de {_ua().PHASE_FOLDERS[phase - 1]}/.")
            elif path not in allowed:
                errors.append(f"{where} : « {source} » n'est pas une source permise (ancienne version, archive, ou format que "
                              "le plugin ne lit pas) ; voir video_brief.")
            else:
                paths.append(path)
        if not [s for s in named if s]:
            errors.append(f"{where} : « sources » manque.")
        said = " \n ".join([*_texts(shown), narration])
        if re.search(r"\w\.(?:docx?|md|txt|pdf|xlsx?|csv|pptx?)\b", said, re.I):
            errors.append(f"{where} : pas de nom de fichier dans la vidéo.")
        found: dict[str, str] = {}
        for path in paths:
            if path not in known:
                try:
                    known[path] = numbers(_source_text(path))
                except Exception as exc:  # noqa: BLE001 — a damaged or locked document: told, never guessed
                    known[path] = {}
                    errors.append(f"{where} : « {path.name} » est illisible ({exc}).")
            found.update(known[path])
        bare = re.sub(r"(?i)\bphase\s+\d\b", " ", own_name.sub(" ", said))
        missing = [written for value, written in numbers(bare).items() if value not in found]
        if missing and paths:
            errors.append(f"{where} : nombre(s) absent(s) de ses sources : " + ", ".join(f"« {m} »" for m in missing) + ".")
        folder = _phase_dir(root, phase).resolve()
        out.append({"kind": kind, **shown, "narration": narration, "image": image,
                    "sources": [p.relative_to(folder).as_posix() for p in paths]})
    return out, errors


def _refusal(root: Path, phase: int, finished: bool | None = None) -> str:
    """Why no video can be made of this phase now; "" when it can. *finished*: when the caller read the board."""
    ua = _ua()
    if not (ua.phase_finished(root, phase) if finished is None else finished):
        return f"✗ La phase {phase} · {ua._phase_name(phase)} n'est pas terminée : sa vidéo se fait après sa dernière étape."
    if not ua.has_phase_summary(root, phase):
        return f"✗ La phase {phase} n'a pas encore son résumé (phase_summary) : sa vidéo se fait après."
    return ""


def _limits() -> str:
    def told(rule: Any) -> str:
        if rule is bool:
            return "true/false"
        if len(rule) == 2:
            return f"≤ {rule[0]} car." + ("" if rule[1] else ", facultatif")
        item = rule[2]
        inner = "{" + ", ".join(f"{k}: {told(v)}" for k, v in item.items()) + "}" if isinstance(item, dict) else f"≤ {item} car."
        return f"liste de {rule[0]} à {rule[1]} × {inner}"
    return "\n".join(f"- {kind} : " + " ; ".join(f"{k} ({told(v)})" for k, v in fields.items()) for kind, fields in KINDS.items())


def brief(root: Path, phase: int) -> str:
    """``video_brief``: what the agent needs to write the scenario."""
    if refused := _refusal(root, phase):
        return refused
    ua, folder = _ua(), _phase_dir(root, phase)
    files = "\n".join(f"- {p.relative_to(folder).as_posix()}" for p in sources(root, phase))
    pictures = "" if not settings().get("comfyui") else (
        f"\n- image (facultatif, {PICTURES_MAX} scènes au plus) : en anglais, un décor lié au sujet, sans personne reconnaissable, "
        "nom, chiffre ni texte ; le ComfyUI de l'ordinateur le dessine derrière la diapositive.")
    return (f"✓ Vidéo de la phase {phase} · {ua._phase_name(phase)} du projet « {ua._project_name(root)} »\n\n"
            "Public : le client et la direction de l'UQAC, qui n'ont pas lu les documents. En français, mots simples.\n"
            "Contenu, dans l'ordre : le besoin ; ce qui a été décidé et pourquoi ; le résultat de la phase ; ce qui reste à préciser ; "
            "la suite.\n"
            "À laisser de côté : noms de fichiers, noms des étapes internes, questions et réponses brutes, commentaires de travail, "
            "tout ce qui ne regarde pas le client.\n\n"
            f"Sources permises, dans {folder.name}/ seulement (le livrable d'abord ; lis-les avant d'écrire) :\n{files}\n"
            "Un PDF ou un classeur : sers-toi de ce que les notes et le livrable en disent.\n\n"
            f"Durée : {MIN_S} à {MAX_S} secondes, soit environ 1 900 à 2 500 caractères de narration en tout. "
            f"{MIN_SCENES} à {MAX_SCENES} scènes, la première « titre », la dernière « suite ».\n"
            f"Genres de scène et limites :\n{_limits()}\n"
            f"Chaque scène a aussi :\n- narration ({NARRATION[0]} à {NARRATION[1]} car.) : des phrases à dire, sans liste, sigle inexpliqué ni "
            f"markdown\n- sources : les fichiers d'où elle vient{pictures}\n\n"
            "Nombres : en chiffres, et seulement ceux qu'une source de la scène contient ; un compte que tu fais toi-même s'écrit en "
            "lettres. Une valeur « À préciser », « déduit » ou « hypothèse » se laisse de côté ou se dit comme telle, sans montant.\n\n"
            "Then call video_scenario with « scenes »." + _current_text(root, phase))


def _current_text(root: Path, phase: int) -> str:
    """The text already written, for a correction: only what the user asks changes."""
    kept, asked = _read(_scenario_file(root, phase)), _read(_state_file(root, phase))
    if not kept.get("scenes") or not (asked.get("offer") == CORRECTION or kept.get("approved") != kept.get("sha")):
        return ""
    wish = f" The user asked in the page for this correction: « {asked.get('correction')} »." if asked.get("offer") == CORRECTION else ""
    return (f"\n\nA text is already written.{wish} Start from its scenes and change only what is asked:\n"
            + json.dumps(kept["scenes"], ensure_ascii=False))


def _voice_label() -> str:
    try:
        chosen = _audio().voice_setting()
    except Exception:  # noqa: BLE001 — told when the narration is recorded
        chosen = {}
    return (f"{chosen.get('voice') or chosen.get('model')} ({chosen['provider']})" if chosen
            else "voix québécoise de Microsoft (le texte de la narration est envoyé à Microsoft)")


def _shown(scene: dict[str, Any]) -> list[str]:
    """What a slide shows, line by line, its title first."""
    shown = []
    for name in KINDS[scene["kind"]]:
        value = scene.get(name)
        if isinstance(value, str) and value:
            shown.append(value)
        for one in value if isinstance(value, list) else []:
            if isinstance(one, dict):
                parts = [one.get("valeur") or one.get("nom") or "", one.get("libelle") or one.get("detail") or "",
                         " ; ".join(one.get("points") or [])]
                shown.append("• " + " : ".join(p for p in parts if p) + (" (retenue)" if one.get("retenue") else ""))
            else:
                shown.append(f"• {one}")
    return shown


def _scene_text(n: int, scene: dict[str, Any]) -> str:
    return (f"SCÈNE {n}\nÀ l'écran :\n" + "\n".join(_shown(scene)) + f"\nNarration : {scene['narration']}"
            + (f"\nDécor dessiné par IA : {scene['image']}" if scene.get("image") else "")
            + f"\nSources : {', '.join(scene['sources'])}")


def save_scenario(root: Path, phase: int, scenes: Any) -> str:
    """``video_scenario``: check and keep the scenario; returns the question to ask."""
    if refused := _refusal(root, phase):
        return refused
    clean, errors = check_scenario(root, phase, scenes)
    if errors:
        return "✗ Scénario refusé, rien n'est enregistré :\n" + "\n".join(f"- {e}" for e in errors) + "\nCorrect it and call video_scenario again."
    _write(_scenario_file(root, phase), {
        "project": _ua()._project_name(root), "phase": phase, "written": time.time(), "deliverables": _marks(root, phase),
        "sha": _sha(clean), "approved": "", "scenes": clean})
    if _read(_state_file(root, phase)).get("offer") in (ASKED, CORRECTION):  # done: the text now waits for the user
        _update_state(root, phase, offer="", correction="")
    spoken = sum(len(s["narration"]) for s in clean)
    about = round(spoken / 15.5 + len(clean) * (LEAD_S + TAIL_S))
    text = "\n\n".join(_scene_text(n, s) for n, s in enumerate(clean, 1))
    return (f"✓ Scénario enregistré : {len(clean)} scènes, environ {about} s (à mesurer sur la voix ; limites {MIN_S} à {MAX_S} s).\n"
            + (f"The estimate is out of the limits: consider {'shortening' if about > MAX_S else 'lengthening'} it before asking.\n"
               if not MIN_S <= about <= MAX_S else "")
            + f"The user has not seen it. Call clarify with ONE question, choices [« {APPROVE} », « {CORRECT} », « {LATER} »]. Its "
            "« question » is the whole text between the two lines, word for word:\n-----\n"
            f"Vidéo de la phase {phase} : scénario\n\n{text}\n\nVoix : {_voice_label()}\n\nCe scénario est-il juste, et peut-il être "
            f"montré au client et à la direction ?\n-----\n« {APPROVE} »: video_render with « gate » = the answer. « {CORRECT} »: "
            f"video_scenario again with the corrected scenes. « {LATER} »: video_status with « gate » = the answer.")


# --- The renderer: installed by « /uqac init video » only -----------------------------------------------------------

def _data_dir() -> Path:
    return _ua()._root_home() / "plugin-data" / _ua().PLUGIN_NAME


def renderer_dir() -> Path:
    return _data_dir() / "video-renderer"


def renderer_ready() -> bool:
    folder = renderer_dir()
    return (_read(folder / "installed.json").get("hyperframes") == HYPERFRAMES
            and (folder / "node_modules" / "hyperframes" / "bin" / "hyperframes.mjs").is_file())


def _run(cmd: list[str], cwd: Path, timeout: int) -> tuple[int, str]:
    """Run a program of the renderer, without a window, offline when it renders, without telemetry; its whole process
    tree is stopped after *timeout* seconds."""
    env = {**os.environ, "HYPERFRAMES_NO_TELEMETRY": "1", "DO_NOT_TRACK": "1", "HYPERFRAMES_NO_UPDATE_CHECK": "1",
           "HYPERFRAMES_CACHE_DIR": str(renderer_dir() / "cache")}
    if "render" in cmd:  # a slide needs nothing from the network
        env.update(HTTP_PROXY="http://127.0.0.1:9", HTTPS_PROXY="http://127.0.0.1:9")
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0)
    with tempfile.TemporaryFile() as log:
        try:
            proc = subprocess.Popen(cmd, cwd=str(cwd), env=env, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                                    creationflags=flags, start_new_session=os.name != "nt")
        except OSError as exc:
            return 127, str(exc)
        try:
            code = proc.wait(timeout)
        except subprocess.TimeoutExpired:
            if os.name == "nt":
                subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)], capture_output=True, creationflags=flags)
            else:
                import signal
                os.killpg(proc.pid, signal.SIGKILL)
            proc.wait(30)
            code = 124
        log.seek(0)
        text = re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", log.read().decode("utf-8", errors="replace"))
    return code, (f"arrêté après {timeout} s\n" if code == 124 else "") + text.strip()


def _tail(text: str, lines: int = 6) -> str:
    return "\n".join([line for line in text.splitlines() if line.strip()][-lines:])


def _hyperframes(args: list[str], cwd: Path, timeout: int) -> tuple[int, str]:
    script = renderer_dir() / "node_modules" / "hyperframes" / "bin" / "hyperframes.mjs"
    return _run([shutil.which("node") or "node", str(script), *args], cwd, timeout)


def missing_programs() -> list[str]:
    """What the renderer needs and this computer lacks, with how to get it."""
    lacking = []
    node = shutil.which("node")
    found = _run([node, "--version"], Path(tempfile.gettempdir()), 30)[1] if node else ""
    version = tuple(int(n) for n in re.findall(r"\d+", found)[:2])
    if version < NODE_MIN or not shutil.which("npm"):
        lacking.append(f"Node.js {NODE_MIN[0]}.{NODE_MIN[1]} ou plus récent ({found or 'absent'}) : winget install OpenJS.NodeJS.LTS")
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        lacking.append("FFmpeg (absent) : winget install Gyan.FFmpeg")
    return lacking


def install_renderer() -> str:
    """« /uqac init video », once the user approved: HyperFrames and its browser in the plugin's data, tried once."""
    if renderer_ready():
        return "✓ Vidéos des phases : déjà installé."
    if lacking := missing_programs():
        return ("✗ Vidéos des phases : rien n'est installé, il manque :\n" + "\n".join(f"  - {m}" for m in lacking)
                + f"\n   Installez-le, redémarrez Hermes Desktop, puis tapez {INSTALL_HINT}.")
    folder = renderer_dir()
    folder.mkdir(parents=True, exist_ok=True)
    _write(folder / "package.json", {"name": "uqac-video-renderer", "private": True,
                                     "dependencies": {"hyperframes": HYPERFRAMES, "gsap": GSAP}})
    retry = f"\n   Réessayez {INSTALL_HINT}."
    code, out = _run([shutil.which("npm") or "npm", "install", "--no-audit", "--no-fund", "--ignore-scripts"], folder, 600)
    if code:
        return f"✗ Vidéos des phases : téléchargement échoué (code {code}) :\n{_tail(out)}{retry}"
    code, out = _hyperframes(["browser", "ensure"], folder, 600)
    if code:
        return f"✗ Vidéos des phases : navigateur du moteur vidéo non installé (code {code}) :\n{_tail(out)}{retry}"
    trial = Path(tempfile.mkdtemp(prefix="uqac-video-"))
    try:
        page([{"kind": "titre", "titre": "Essai", "sous_titre": ""}], [2.0], [None], 1, "Essai", "Essai", trial)
        render(trial, trial / "essai.mp4")
    except Exception as exc:  # noqa: BLE001 — told to the user
        return f"✗ Vidéos des phases : installé, mais l'essai a échoué :\n{exc}{retry}"
    finally:
        shutil.rmtree(trial, ignore_errors=True)
    _write(folder / "installed.json", {"hyperframes": HYPERFRAMES, "gsap": GSAP, "installed": time.time()})
    return ("✓ Vidéos des phases : installé et essayé. À la fin d'une phase, l'agent vous proposera sa vidéo ; pour une phase déjà "
            "terminée, demandez-la dans la page UQAC Projets.")


def render(project: Path, output: Path) -> None:
    """The slides of *project* (index.html) as an .mp4: the only place that knows the renderer's command line."""
    code, out = _hyperframes(["render", str(project), "-o", str(output), "--fps", "30", "--quality", "delivery", "--workers", "4",
                              "--refuse-outside-files", "--quiet"], project, RENDER_TIMEOUT_S)
    if code or not output.is_file() or not output.stat().st_size:
        raise RuntimeError(f"le moteur vidéo a échoué (code {code}) : {_tail(out, 4) or 'aucun détail'}")


def duration(path: Path) -> float:
    code, out = _run([shutil.which("ffprobe") or "ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                      str(path)], path.parent, 60)
    try:
        return float(out.strip().splitlines()[-1])
    except (ValueError, IndexError):
        raise RuntimeError(f"durée de {path.name} illisible (code {code}) : {_tail(out, 2)}") from None


# --- The slides -----------------------------------------------------------------------------------------------------

# Sizes chosen so that a scene filled to the limits of KINDS fits: look at testing/render_sample.py after a change.
_CSS = """
*{box-sizing:border-box;margin:0}body{margin:0}
#stage{position:relative;width:1920px;height:1080px;overflow:hidden;background:#f7f7fc;font-family:"Segoe UI",sans-serif;color:#1c1d2b}
.blob{position:absolute;border-radius:50%;filter:blur(90px)}
.scene{position:absolute;inset:0}
.in{position:absolute;inset:0;padding:130px 130px 70px;display:flex;flex-direction:column;justify-content:center;gap:44px}
.bg{position:absolute;inset:0;width:1920px;height:1080px;object-fit:cover}
.veil{position:absolute;inset:0;background:rgba(248,248,253,.92)}
.dark .veil{background:rgba(18,14,44,.66)}
.sky{position:absolute;inset:0;background:var(--sky)}
.top{position:absolute;left:130px;right:130px;top:64px;display:flex;justify-content:space-between;font-size:28px;font-weight:600;color:var(--sky)}
.dark .top{color:#fff}
.foot{position:absolute;left:0;bottom:0;height:12px;background:var(--hue)}
h1{font-size:112px;line-height:1.1;font-weight:700;color:#fff;max-width:1600px}
.sub{font-size:48px;line-height:1.35;color:#fff;max-width:1450px}
h2{font-size:58px;line-height:1.15;font-weight:700;color:var(--sky);max-width:1660px}
ul{list-style:none;padding:0;display:flex;flex-direction:column;gap:24px}
li{display:flex;gap:28px;align-items:flex-start;font-size:40px;line-height:1.3}
li i{flex:none;width:22px;height:22px;border-radius:7px;margin-top:15px;background:var(--hue)}
.grid{display:grid;gap:36px}
.card{background:#fff;border-radius:28px;padding:32px;border-top:12px solid var(--hue);box-shadow:0 18px 50px -20px rgba(30,25,80,.35)}
.val{font-size:92px;line-height:1.1;font-weight:700;color:var(--sky);white-space:nowrap;font-variant-numeric:tabular-nums}
.grid.of3 .val{font-size:60px}.grid.of4 .val{font-size:42px}
.lab{font-size:38px;line-height:1.3;margin-top:20px}.grid.of4 .lab{font-size:33px}
.name{font-size:38px;line-height:1.2;font-weight:700;color:var(--sky)}
.card li{font-size:30px;gap:18px}.card ul{gap:14px;margin-top:20px}.card li i{width:13px;height:13px;margin-top:13px;border-radius:4px}
.kept{background:var(--sky);border-color:var(--sky);color:#fff}.kept .name{color:#fff}.kept li i{background:#fff}
.tag{display:inline-block;margin-top:20px;font-size:26px;font-weight:700;background:#fff;color:var(--sky);border-radius:99px;padding:8px 26px}
.num{width:62px;height:62px;border-radius:50%;background:var(--sky);color:#fff;font-size:32px;font-weight:700;display:flex;align-items:center;justify-content:center;margin-bottom:16px}
.steps .card{padding:28px}.steps .name{font-size:34px}.steps .lab{font-size:29px;margin-top:10px}
.big{background:var(--sky);color:#fff;border-radius:34px;padding:44px 56px;font-size:48px;line-height:1.28;font-weight:600}
.big+ul li{font-size:36px}.big+ul{gap:18px}.big+ul li i{margin-top:12px}
h2+ul:not(:has(li:nth-child(4))) li{font-size:50px}h2+ul:not(:has(li:nth-child(4))) li i{margin-top:22px}
.note{position:absolute;right:130px;bottom:30px;font-size:26px;color:#4a4b5e}
"""


def _slide(scene: dict[str, Any]) -> str:
    e = lambda text: html.escape(str(text or ""))
    bullets = lambda items, cls="a": "<ul>" + "".join(f'<li class="{cls}"><i></i><span>{e(p)}</span></li>' for p in items) + "</ul>"
    kind = scene["kind"]
    if kind == "titre":
        return f'<h1 class="a">{e(scene["titre"])}</h1>' + (f'<p class="sub a">{e(scene["sous_titre"])}</p>' if scene.get("sous_titre") else "")
    head = f'<h2 class="a">{e(scene["titre"])}</h2>'
    if kind in ("points", "suite"):
        return head + bullets(scene["points"])
    grid = lambda n, cards, cls="", columns=0: (f'<div class="grid {cls} of{n}" style="grid-template-columns:repeat({columns or n},minmax(0,1fr))">'
                                                + "".join(cards) + "</div>")
    if kind == "chiffres":
        return head + grid(len(scene["chiffres"]), [f'<div class="card a"><div class="val">{e(c["valeur"])}</div><div class="lab">{e(c["libelle"])}</div></div>'
                                                    for c in scene["chiffres"]])
    if kind == "comparaison":
        return head + grid(len(scene["colonnes"]), [
            f'<div class="card a{" kept" if c["retenue"] else ""}"><div class="name">{e(c["nom"])}</div>{bullets(c["points"], "")}'
            + ('<span class="tag">Choix retenu</span>' if c["retenue"] else "") + "</div>" for c in scene["colonnes"]])
    if kind == "etapes":
        steps = scene["etapes"]
        return head + grid(len(steps), [f'<div class="card a"><div class="num">{n}</div><div class="name">{e(s["nom"])}</div>'
                                        + (f'<div class="lab">{e(s["detail"])}</div>' if s.get("detail") else "") + "</div>"
                                        for n, s in enumerate(steps, 1)], "steps", 3 if len(steps) > 4 else 0)
    return head + f'<div class="big a">{e(scene["decision"])}</div>' + (bullets(scene["raisons"]) if scene.get("raisons") else "")


def page(scenes: list[dict[str, Any]], lengths: list[float], sounds: list[Path | None], phase: int, project: str, phase_name: str,
         folder: Path, pictures: dict[int, str] | None = None, clip: str = "") -> None:
    """Write index.html in *folder*. *lengths*: each scene's seconds; *pictures*: scene index → file in *folder*."""
    pictures, total = pictures or {}, round(sum(lengths), 3)
    shutil.copyfile(renderer_dir() / "node_modules" / "gsap" / "dist" / "gsap.min.js", folder / "gsap.min.js")
    e, body, moves, start = html.escape, [], [], 0.0
    for n, (scene, length, sound) in enumerate(zip(scenes, lengths, sounds)):
        at = f'data-start="{start:.3f}" data-duration="{length:.3f}"'
        dark = scene["kind"] == "titre"
        back = '<div class="sky"></div>' if dark else ""
        if n in pictures:
            back += f'<img class="bg" src="{e(pictures[n])}"><div class="veil"></div>'
        if n == 0 and clip:  # a video is never inside a timed element: beside the scene, under it
            body.append(f'<video id="clip" class="bg" {at} data-track-index="2" src="{e(clip)}" muted playsinline></video>')
            back = '<div class="veil"></div>'
        note = ('<div class="note a">Images de décor créées par intelligence artificielle</div>'
                if n == len(scenes) - 1 and (pictures or clip) else "")
        body.append(f'<div id="s{n}" class="clip scene{" dark" if dark else ""}" {at} data-track-index="0">{back}<div class="in">{_slide(scene)}</div>'
                    f'<div class="top"><span>{e(project)}</span><span>Phase {phase} · {e(phase_name)}</span></div>{note}</div>')
        if sound:
            body.append(f'<audio id="a{n}" data-start="{start + LEAD_S:.3f}" data-duration="{length - LEAD_S - TAIL_S:.3f}" data-track-index="1" '
                        f'data-volume="1" src="{e(sound.name)}"></audio>')
        moves.append(f'tl.from("#s{n} .a",{{opacity:0,y:36,duration:.6,ease:"power3.out",stagger:.22}},{start + 0.15:.3f});')
        if n < len(scenes) - 1:
            moves.append(f'tl.to("#s{n} .in",{{opacity:0,duration:.3,ease:"power1.in"}},{start + length - 0.32:.3f});')
        start += length
    moves.append(f'tl.fromTo("#foot",{{width:0}},{{width:1920,duration:{total},ease:"none"}},0);')
    (folder / "index.html").write_text(
        f'<!doctype html><html lang="fr"><head><meta charset="utf-8"><style>{_CSS}</style></head><body>'
        f'<div id="stage" data-composition-id="root" data-start="0" data-duration="{total}" data-width="1920" data-height="1080" '
        f'style="--hue:{HUES[phase]};--sky:{SKIES[phase]}">'
        f'<div class="blob" style="width:900px;height:900px;right:-260px;top:-360px;background:{HUES[phase]}2e"></div>'
        f'<div class="blob" style="width:760px;height:760px;left:-280px;bottom:-380px;background:{HUES[phase]}24"></div>'
        + "\n".join(body) + '<div id="foot" class="foot"></div></div><script src="gsap.min.js"></script><script>'
        'window.__timelines=window.__timelines||{};const tl=gsap.timeline({paused:true});' + "".join(moves)
        + 'window.__timelines["root"]=tl;</script></body></html>', encoding="utf-8")


# --- Pictures from the ComfyUI of this computer ------------------------------------------------------------------------

STYLE = (", soft modern editorial illustration, calm colours, wide empty space, no text, no letters, no numbers, no logo, "
         "no recognizable person")
GPU_ADVICE = ("la carte graphique manque de mémoire : libérez-la (par exemple en arrêtant le modèle de langue local), puis refaites "
              "la vidéo si vous voulez des images")


def settings() -> dict[str, Any]:
    """« video: » of the plugin's entry in config.yaml (this agent's, else Hermes's main one)."""
    ua = _ua()
    for home in dict.fromkeys((ua._current_home(), ua._root_home())):
        entries = (ua._read_yaml(home / "config.yaml").get("plugins") or {}).get("entries") or {}
        found = (entries.get(ua.PLUGIN_NAME) or {}).get("video")
        if isinstance(found, dict):
            return found
    return {}


class ComfyUI:
    """The user's own ComfyUI, over its HTTP API. Never started, stopped or given another address than this computer."""

    def __init__(self, address: str) -> None:
        parts = urllib.parse.urlsplit(address if "://" in address else f"http://{address}")
        if parts.hostname not in ("127.0.0.1", "localhost", "::1") or parts.scheme != "http":
            raise ValueError(f"« {address} » n'est pas sur cet ordinateur : seul un ComfyUI local est utilisé")
        self.base = f"http://{parts.netloc}"
        self._open = urllib.request.build_opener(urllib.request.ProxyHandler({})).open

    def _call(self, path: str, body: Any = None, timeout: float = 15) -> bytes:
        data = None if body is None else json.dumps(body).encode("utf-8")
        request = urllib.request.Request(self.base + path, data=data, headers={"Content-Type": "application/json"} if data else {})
        try:
            with self._open(request, timeout=timeout) as answer:
                return answer.read()
        except urllib.error.HTTPError as exc:
            raise RuntimeError(f"ComfyUI a répondu {exc.code} : {exc.read()[:300].decode('utf-8', errors='replace')}") from None

    def check(self) -> None:
        try:
            self._call("/system_stats", timeout=5)
        except OSError:
            raise RuntimeError("ComfyUI ne répond pas (il n'est pas démarré ?)") from None

    @staticmethod
    def fill(workflow: dict[str, Any], prompt: str, seed: int, size: tuple[int, int] | None) -> dict[str, Any]:
        """The user's workflow with this prompt, seed and size; its first prompt field is the picture's."""
        nodes = json.loads(json.dumps(workflow.get("prompt") if isinstance(workflow.get("prompt"), dict) else workflow))
        written = False
        for node in nodes.values():
            given = node.get("inputs") if isinstance(node, dict) else None
            if not isinstance(given, dict):
                continue
            field = next((f for f in ("prompt", "text") if isinstance(given.get(f), str)), None)
            if field and not written:
                given[field], written = prompt, True
            for name in ("seed", "noise_seed"):
                if isinstance(given.get(name), int):
                    given[name] = seed
            if size and isinstance(given.get("width"), int) and isinstance(given.get("height"), int):
                given["width"], given["height"] = size
            if isinstance(given.get("filename_prefix"), str):
                given["filename_prefix"] = "uqac_video"
        if not written:
            raise RuntimeError("le workflow n'a pas de champ « prompt » ou « text » (il doit être au format API)")
        return nodes

    def make(self, workflow: Path, prompt: str, seed: int, target: Path, size: tuple[int, int] | None = None) -> Path:
        """Run *workflow* and save its first file as *target* with the file's own extension."""
        nodes = self.fill(json.loads(workflow.read_text(encoding="utf-8")), prompt, seed, size)
        run = json.loads(self._call("/prompt", {"prompt": nodes}))["prompt_id"]
        end = time.monotonic() + PICTURE_TIMEOUT_S
        while True:
            entry = json.loads(self._call(f"/history/{run}")).get(run)
            if entry:
                break
            if time.monotonic() > end:
                self._call("/queue", {"delete": [run]})
                raise RuntimeError(f"ComfyUI n'a pas fini après {PICTURE_TIMEOUT_S} s")
            time.sleep(1)
        status = entry.get("status") or {}
        if status.get("status_str") == "error":
            told = json.dumps(status.get("messages") or [], ensure_ascii=False)
            if re.search(r"out ?of ?memory|OutOfMemory", told, re.I):
                raise RuntimeError(GPU_ADVICE)
            m = re.search(r'"exception_message": "([^"]{1,200})', told)
            raise RuntimeError(f"ComfyUI a échoué : {m.group(1) if m else 'erreur inconnue'}")
        files = [f for out in (entry.get("outputs") or {}).values() for kind in out.values() if isinstance(kind, list)
                 for f in kind if isinstance(f, dict) and f.get("filename")]
        if not files:
            raise RuntimeError("ComfyUI n'a rendu aucun fichier")
        query = urllib.parse.urlencode({k: files[0].get(k) or "" for k in ("filename", "subfolder", "type")})
        path = target.with_suffix(Path(files[0]["filename"]).suffix.lower())
        path.write_bytes(self._call(f"/view?{query}", timeout=60))
        return path


def _loop(clip: Path, seconds: float) -> Path:
    """A clip of 2 or 3 seconds played forward and back, slowly, for the length of a scene."""
    out = clip.with_name("ouverture.mp4")
    chain = "[0:v]split[a][b];[b]reverse[r];[a][r]concat=n=2,setpts=1.6*PTS,fps=30,scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080[v]"
    ffmpeg = shutil.which("ffmpeg") or "ffmpeg"
    once = clip.with_name("aller-retour.mp4")
    encode = ["-an", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-g", "30"]
    for cmd in ([ffmpeg, "-v", "error", "-y", "-i", str(clip), "-filter_complex", chain, "-map", "[v]", *encode, str(once)],
                [ffmpeg, "-v", "error", "-y", "-stream_loop", "-1", "-i", str(once), "-t", f"{seconds:.3f}", *encode, str(out)]):
        code, text = _run(cmd, clip.parent, 180)
        if code:
            raise RuntimeError(f"clip d'ouverture illisible : {_tail(text, 2)}")
    return out


def make_pictures(scenes: list[dict[str, Any]], lengths: list[float], folder: Path) -> tuple[dict[int, str], str, list[str]]:
    """(scene index → picture, the opening clip or "", what went wrong). The first failure stops the pictures."""
    chosen = settings()
    wanted = [n for n, s in enumerate(scenes) if s.get("image")]
    if not chosen.get("comfyui") or not wanted:
        return {}, "", []
    pictures: dict[int, str] = {}
    clip = ""
    try:
        comfy = ComfyUI(str(chosen["comfyui"]))
        comfy.check()
        seed = int(_sha(scenes)[:8], 16)
        if chosen.get("image_workflow"):
            for n in wanted[:PICTURES_MAX]:
                pictures[n] = comfy.make(Path(str(chosen["image_workflow"])), scenes[n]["image"] + STYLE, seed + n, folder / f"image{n}",
                                         (1344, 768)).name
        if chosen.get("clip_workflow") and scenes[0].get("image"):
            made = comfy.make(Path(str(chosen["clip_workflow"])), scenes[0]["image"] + STYLE + ", slow camera movement", seed, folder / "clip")
            clip = _loop(made, lengths[0]).name
    except Exception as exc:  # noqa: BLE001 — decoration only: the video is made without it
        return pictures, clip, [f"Images de décor {'incomplètes' if pictures else 'absentes'} : {exc}"]
    return pictures, clip, []


# --- The rendering, in the background, one at a time on this computer ------------------------------------------------------

class _Busy(Exception):
    pass


class _OneAtATime:
    """A lock the system frees by itself when its process ends, whatever the reason."""

    def __init__(self) -> None:
        self.path = _data_dir() / "video.lock"
        self.file: Any = None

    def take(self) -> "_OneAtATime":
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.file = open(self.path, "a+b")
        try:
            if os.name == "nt":
                import msvcrt
                self.file.seek(0)
                msvcrt.locking(self.file.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(self.file, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            self.file.close()
            raise _Busy from None
        return self

    def free(self) -> None:
        if os.name == "nt":
            import msvcrt
            self.file.seek(0)
            msvcrt.locking(self.file.fileno(), msvcrt.LK_UNLCK, 1)
        self.file.close()


def _current_job() -> dict[str, Any] | None:
    """The rendering under way on this computer, or None."""
    try:
        _OneAtATime().take().free()
        return None
    except _Busy:
        return _read(_data_dir() / "video-en-cours.json") or {}


def _is_current(job: dict[str, Any] | None, root: Path, phase: int) -> bool:
    return bool(job) and job.get("phase") == phase and os.path.normcase(str(job.get("folder"))) == os.path.normcase(str(root))


STAGES = {"attente": "en attente", "narration": "enregistrement de la voix", "images": "création des images de décor",
          "rendu": "création de la vidéo", "terminee": "terminée", "echec": "échouée", "interrompue": "interrompue"}
RUNNING = ("attente", "narration", "images", "rendu")


def job_state(root: Path, phase: int) -> dict[str, Any]:
    """etat.json, with a rendering whose process is gone read as interrupted."""
    state = _read(_state_file(root, phase))
    if state.get("stage") in RUNNING and not _is_current(_current_job(), root, phase):
        state = _read(_state_file(root, phase))  # it may have ended between the two readings
        if state.get("stage") in RUNNING:
            state["stage"] = "interrompue"
    return state


def _record(scenes: list[dict[str, Any]], folder: Path) -> tuple[list[Path], list[str]]:
    paths, instead, errors = _audio().record_all([s["narration"] for s in scenes], folder)
    if not paths:
        raise RuntimeError("aucune voix disponible (" + " ; ".join(errors) + ")")
    return paths, [f"{errors[0]}. Narration enregistrée avec une autre voix ({instead})."] if instead else []


class _Gone(Exception):
    """The phase was restarted, or the project deleted, during the rendering: nothing is written there any more."""


def _work(root: Path, phase: int, scenario: dict[str, Any]) -> None:
    ua, scenes = _ua(), scenario["scenes"]

    def tell(**values: Any) -> None:
        if not _scenario_file(root, phase).is_file():
            raise _Gone
        _update_state(root, phase, **values)

    base, target = _data_dir() / "video-travail", _phase_dir(root, phase) / FOLDER
    shutil.rmtree(base, ignore_errors=True)  # what an interrupted rendering left: only one runs at a time
    for part in target.glob("*.part"):
        part.unlink(missing_ok=True)
    base.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="v-", dir=base))
    try:
        tell(stage="narration")
        sounds, warnings = _record(scenes, folder)
        lengths = [round(duration(s) + LEAD_S + TAIL_S, 3) for s in sounds]
        total = sum(lengths)
        if not MIN_S <= total <= MAX_S:
            each = ", ".join(f"scène {n} : {x:.0f} s" for n, x in enumerate(lengths, 1))
            raise RuntimeError(f"la narration dure {total:.0f} s, il faut de {MIN_S} à {MAX_S} s ({each}). Le scénario est à "
                               + ("raccourcir" if total > MAX_S else "allonger"))
        tell(stage="images")
        pictures, clip, problems = make_pictures(scenes, lengths, folder)
        warnings += problems
        tell(stage="rendu", warnings=warnings)
        page(scenes, lengths, sounds, phase, ua._project_name(root), ua._phase_name(phase), folder, pictures, clip)
        made = folder / "video.mp4"
        render(folder, made)
        tell()
        number = max((_version(p) for p in target.glob("*_Presentation_V*.*")), default=0) + 1
        name = f"{datetime.now():%Y%m%d}_{ua.PHASE_CODES[phase - 1]}_Presentation_V{number}"
        part = target / f"{name}.part"
        try:
            shutil.copyfile(made, part)
            _write(target / f"{name}.json", {**scenario, "seconds": round(total), "made": time.time(),
                                             "pictures": len(pictures), "clip": bool(clip), "warnings": warnings})
            os.replace(part, target / f"{name}.mp4")
        except OSError:
            part.unlink(missing_ok=True)
            (target / f"{name}.json").unlink(missing_ok=True)
            raise
        tell(stage="terminee", finished=time.time(), error="")
    except _Gone:
        ua.log.info("uqac: phase %s of %s went away during its video", phase, root)
    except Exception as exc:  # noqa: BLE001 — in a thread: told by the page and by video_status
        ua.log.warning("uqac: video of phase %s of %s failed", phase, root, exc_info=True)
        with contextlib.suppress(_Gone):
            tell(stage="echec", error=str(exc) or type(exc).__name__, finished=time.time())
    finally:
        shutil.rmtree(folder, ignore_errors=True)


def start(root: Path, phase: int, gate: str = "", wait: bool = False, finished: bool | None = None, sha: str = "") -> str:
    """``video_render`` and the page's « Approuver »: start the rendering of the approved scenario. *wait*: for the checks;
    *finished*: when the caller read the board; *sha*: the text the user read in the page, which must be the current one."""
    if refused := _refusal(root, phase, finished):
        return refused
    if not renderer_ready():
        return f"✗ Le moteur vidéo n'est pas installé : l'usager tape {INSTALL_HINT}. Rien n'a été lancé."
    scenario = _read(_scenario_file(root, phase))
    if not scenario.get("scenes"):
        return "✗ Pas encore de scénario : video_brief, puis video_scenario."
    if sha and sha != scenario.get("sha"):
        return "✗ Le texte a changé depuis que vous l'avez lu : relisez-le, puis approuvez-le."
    if _sha(scenario["scenes"]) != scenario.get("sha"):
        return "✗ Le scénario a changé depuis qu'il a été montré : video_scenario de nouveau, puis demande l'accord de l'usager."
    if (gate or "").strip().lower().startswith(APPROVE.lower()):
        scenario["approved"] = scenario["sha"]
        _write(_scenario_file(root, phase), scenario)
    if scenario.get("approved") != scenario["sha"]:
        return f"✗ L'usager n'a pas approuvé ce scénario : demande-le-lui (clarify), puis « gate » = « {APPROVE} »."
    lock = None
    for attempt in range(4):  # the page looks at the lock for an instant at each refresh
        try:
            lock = _OneAtATime().take()
            break
        except _Busy:
            time.sleep(0.15)
    if lock is None:
        job = _current_job() or {}
        return (f"✗ Une autre vidéo est en cours de création : projet « {job.get('project', '?')} », phase {job.get('phase', '?')}. "
                "À relancer quand elle sera finie ; le texte reste approuvé.")
    try:
        _write(_data_dir() / "video-en-cours.json", {"project": _ua()._project_name(root), "folder": str(root), "phase": phase,
                                                     "started": time.time()})
        _update_state(root, phase, stage="attente", started=time.time(), finished=None, error="", warnings=[], offer="",
                      correction="")
    except BaseException:
        lock.free()
        raise

    def run() -> None:
        try:
            _work(root, phase, scenario)
        finally:
            lock.free()

    context = contextvars.copy_context()  # the thread keeps this agent's Hermes home
    worker = threading.Thread(target=context.run, args=(run,), name=f"uqac-video-{phase}", daemon=True)
    worker.start()
    if wait:
        worker.join()
    return ("✓ Vidéo lancée : elle se crée en arrière-plan, en une à cinq minutes (plus avec des images). Tell the user that its progress and "
            "« Regarder » are in the UQAC Projets page, at the phase; then go on with the project. video_status says where it stands.")


# --- Where each phase's video stands ----------------------------------------------------------------------------------------

def view(root: Path, phase: int, cards: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """The phase's video, for the page and for video_status. *cards*: the phase's steps, to know that one was redone."""
    folder = _phase_dir(root, phase) / FOLDER
    videos = sorted((p for p in folder.glob("*_Presentation_V*.mp4") if _version(p)), key=_version)
    state = job_state(root, phase) if folder.is_dir() else {}
    out: dict[str, Any] = {"ready": renderer_ready(), "stage": state.get("stage") or "", "stage_label": STAGES.get(state.get("stage") or "", ""),
                           "running": state.get("stage") in RUNNING, "error": state.get("error") or "", "warnings": state.get("warnings") or [],
                           "started": state.get("started"), "offer": state.get("offer") or "", "file": None, "text": None}
    kept = _read(_scenario_file(root, phase))
    if videos:
        last, about = videos[-1], _read(videos[-1].with_suffix(".json"))
        redone = [c for c in cards or [] if c.get("status") != "done" or float(c.get("completed_at") or 0) > float(about.get("written") or 0) + 1]
        out["file"] = {"name": last.name, "path": last.relative_to(root).as_posix(), "version": _version(last), "seconds": about.get("seconds"),
                       "made": about.get("made") or last.stat().st_mtime,
                       "outdated": bool(about) and (about.get("deliverables") != _marks(root, phase) or bool(redone))}
    if kept.get("scenes"):  # the text, to read and approve in the page
        made = _read(videos[-1].with_suffix(".json")).get("sha") if videos else None
        out["text"] = {"sha": kept.get("sha"), "waiting": kept.get("approved") != kept.get("sha"), "made": made == kept.get("sha"),
                       "written": kept.get("written"), "outdated": kept.get("deliverables") != _marks(root, phase), "voice": _voice_label(),
                       "slides": [{"lines": _shown(s), "narration": s["narration"], "image": s.get("image") or "", "sources": s["sources"]}
                                  for s in kept["scenes"]]}
    return out


def status(root: Path, phase: int, gate: str = "") -> str:
    """``video_status``: keep « Plus tard » or « Pas pour cette phase », or say where the video stands."""
    answer = (gate or "").strip()
    chosen = next((c for c in (LATER, NEVER) if answer.lower().startswith(c.lower())), "")
    if answer and not chosen:
        return f"✗ « gate » : « {LATER} » ou « {NEVER} »."
    if chosen:
        _update_state(root, phase, offer=chosen)
        return (f"✓ Vidéo de la phase {phase} : « {chosen} », noté. " + ("Do not offer it again. " if chosen == NEVER else "")
                + "Go on with the project; the user can still ask for it in the UQAC Projets page.")
    v = view(root, phase, _ua()._board_cards(root, phase) if _ua().phase_finished(root, phase) else [{"status": "todo"}])
    lines = [f"✓ Vidéo de la phase {phase}"]
    if v["file"]:
        f = v["file"]
        lines.append(f"- Dernière version : {f['path']}" + (f" ({f['seconds']} s)" if f["seconds"] else "") + (" — PAS À JOUR" if f["outdated"] else ""))
    if v["stage"]:
        lines.append(f"- Dernière création : {v['stage_label']}" + (f" : {v['error']}" if v["error"] else ""))
    if v["stage"] == "interrompue":
        lines.append("- Hermes s'est arrêté pendant la création : video_render la relance, sans nouvel accord.")
    lines += [f"⚠ {w}" for w in v["warnings"]]
    if v["text"] and v["text"]["waiting"]:
        lines.append("- Un texte attend l'approbation de l'usager, qui peut le lire et l'approuver dans la page UQAC Projets.")
    if len(lines) == 1:
        lines.append("- Pas encore de vidéo.")
    if not v["ready"]:
        lines.append(f"- Moteur vidéo non installé : {INSTALL_HINT}.")
    return "\n".join(lines)


def offer(root: Path, phase: int) -> str:
    """What follows a phase's summary: the question on its video, or once, how to have videos."""
    state = _read(_state_file(root, phase))
    if state.get("offer") == NEVER or state.get("stage"):
        return ""
    if renderer_ready():
        return ("\nThen offer the phase's presentation video (2 to 3 minutes, for the client and UQAC management) with ONE clarify question: "
                f"« Créer la vidéo de présentation de la phase {phase} ? », choices [« Créer la vidéo », « {LATER} », « {NEVER} »]. « Créer la "
                f"vidéo »: video_brief with « phase » {phase}. Otherwise video_status with « phase » {phase} and « gate » = the answer. The next "
                "phase never waits for the video.")
    told = _data_dir() / "video-conseil.json"
    if told.is_file():
        return ""
    _write(told, {"told": time.time()})
    return (f"\nTell the user, once and without a question: {INSTALL_HINT} adds a presentation video of each finished phase, for the client "
            "and management.")


def ask_from_page(root: Path, phase: int, finished: bool, correction: str | None = None) -> str:
    """The page's « Créer la vidéo », or « Demander une correction » of its text: kept for the agent, which reads it at « resume ». Returns why not, or ""."""
    if refused := _refusal(root, phase, finished):
        return refused.removeprefix("✗ ")
    if not renderer_ready():
        return f"Le moteur vidéo n'est pas installé : tapez {INSTALL_HINT} dans une conversation."
    if job_state(root, phase).get("stage") in RUNNING:
        return "La vidéo de cette phase est déjà en cours de création."
    kept = _read(_scenario_file(root, phase))
    if correction is None and kept.get("scenes") and kept.get("approved") != kept.get("sha"):
        return "Un texte attend déjà votre approbation : lisez-le, puis approuvez-le ou demandez une correction."
    if correction is None:
        _update_state(root, phase, offer=ASKED)
        return ""
    if not kept.get("scenes"):
        return "Cette vidéo n'a pas encore de texte."
    correction = correction.strip()
    if not 3 <= len(correction) <= CORRECTION_MAX:
        return f"Dites ce qu'il faut changer, en {CORRECTION_MAX} caractères au plus."
    _update_state(root, phase, offer=CORRECTION, correction=correction)
    return ""


def resume_lines(root: Path) -> list[str]:
    """The videos that wait for the agent, for the « resume » report."""
    lines = []
    for phase, folder in enumerate(_ua().PHASE_FOLDERS, 1):
        if not (root / folder / FOLDER).is_dir():
            continue
        state = job_state(root, phase)
        kept = _read(_scenario_file(root, phase))
        if state.get("offer") == CORRECTION:
            lines.append(f"- Phase {phase} : l'usager vient de demander dans la page une correction du texte de sa vidéo : « {state.get('correction')} ». "
                         f"Fais-la d'abord : video_brief avec « phase » {phase} (il redonne le texte actuel), puis video_scenario.")
        elif state.get("offer") == ASKED:
            lines.append(f"- Phase {phase} : l'usager vient de demander sa vidéo dans la page. Fais-la d'abord : video_brief avec « phase » {phase}.")
        elif state.get("stage") == "echec":
            lines.append(f"- Phase {phase} : la vidéo a échoué : {state.get('error')}. Dis-le à l'usager et propose de corriger.")
        elif state.get("stage") == "interrompue":
            lines.append(f"- Phase {phase} : création interrompue ; propose de la relancer (video_render, déjà approuvée).")
        elif kept.get("scenes") and kept.get("approved") != kept.get("sha") and state.get("offer") != NEVER:
            lines.append(f"- Phase {phase} : le texte de la vidéo attend l'approbation de l'usager. Rappelle-lui qu'il peut le lire et l'approuver "
                         "dans la page UQAC Projets (« Vidéo de présentation »). N'en écris pas un autre.")
    return ["", "## Vidéos de présentation des phases", *lines] if lines else []


