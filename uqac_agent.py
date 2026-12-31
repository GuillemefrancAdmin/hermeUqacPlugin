"""Install, update and set up the Hermes agents bundled in this plugin (``agents/<name>/``).

Used by the ``/uqac`` chat command and the ``hermes uqac`` terminal command. Nothing here runs on its
own: every action starts from a command the user typed. The one exception is the skill backup, a Hermes
cron job that runs only once the user approved it in ``/uqac init``.

Each agent is a Hermes agent distribution in ``agents/<folder>/`` (``distribution.yaml``, ``SOUL.md``,
``config.yaml``). Its name comes from ``distribution.yaml``; the plugins and skills it needs, and where
to install each plugin from, come from ``agents/requirements.yaml``.
"""

from __future__ import annotations

import os
import re
import shutil
import unicodedata
import zipfile
import time
from datetime import datetime
import contextvars
import functools
import json
import logging
import subprocess
import sys
import threading
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Iterator, NamedTuple

PLUGIN_NAME = "uqac-project-management"
log = logging.getLogger("hermes_cli.plugins.uqac")
AGENTS_DIR = Path(__file__).resolve().parent / "agents"
REQUIREMENTS_FILE = AGENTS_DIR / "requirements.yaml"  # agent name → the plugins and skills it needs
PHASES_FILE = AGENTS_DIR / "phases.yaml"  # LGGRI phase folder → its name and its kanban cards

# Chat surfaces on this computer. Messaging platforms (Telegram, Discord, ...) are refused: anyone in
# such a chat could otherwise install software on this machine.
LOCAL_PLATFORMS = {"", "local", "cli", "tui", "desktop"}

INSTALL_TIMEOUT_S = 600
CONFIG_TIMEOUT_S = 120

SECTION_NAME = "uqac"
SECTION_ID = "sec-uqac"  # stable, so every run and every machine files the agents into the same section

USAGE = (
    "Commandes UQAC :\n"
    "  /uqac init         Installer ou réparer l'agent UQAC : l'agent vous pose ses questions (boutons Oui / Non)\n"
    "                     et installe seulement ce que vous approuvez.\n"
    "  /uqac init video   Ajouter les vidéos de présentation des phases terminées (facultatif).\n"
    "  /uqac newProject   Démarrer un projet UQAC : l'agent demande son nom et son dossier, puis rédige\n"
    "                     la fiche d'initiative avec vous (dans une conversation avec l'agent uqac).\n"
    "  /uqac resume       Reprendre un projet UQAC là où vous l'avez laissé.\n"
    "  /uqac recommencer <phase> <dossier>\n"
    "                     Recommencer une phase d'un projet à zéro : ses fichiers sont archivés, son tableau\n"
    "                     kanban repart à la première étape et les phases suivantes redeviennent à venir.\n"
    "  /uqac update       Mettre le plugin UQAC à jour depuis GitHub (l'agent uqac suit).\n"
    "  /uqac status       Voir l'état de l'agent et des plugins UQAC.\n"
    "  /uqac help         Afficher cette aide."
)

# The kinds of /uqac init items, as the user reads them.
_KIND = {"agent": "agent", "plugin": "plugin", "toolset": "outils", "setting": "réglage", "reminder": "rappel",
         "backup": "copie"}
# Plugin states (_plugin_states), as the user reads them.
_STATE = {"enabled": "activé", "disabled": "désactivé", "missing": "absent"}


# --- Warnings: an error the plugin works around is still told -------------------------------------------
# Code that goes on after an error (an unreadable file, a board that does not answer…) calls ``warn``. The message
# goes in Hermes's log, and to the user: at the end of the tool's or command's answer (``reports_errors``), or on
# the UQAC Projets page (dashboard/plugin_api.py). In French: the user reads it. A file that is simply not there
# yet is not an error.

_WARNINGS: ContextVar[list[str] | None] = ContextVar("uqac_warnings", default=None)


def warn(text: str, exc: BaseException | str | None = None) -> None:
    """Report an error the plugin went on after."""
    message = text + (f" ({str(exc).strip() or type(exc).__name__})" if exc is not None else "")
    log.warning("uqac: %s", message)
    found = _WARNINGS.get()
    if found is not None and message not in found:
        found.append(message)


@contextmanager
def collecting() -> Iterator[list[str]]:
    """The warnings given inside this block; an outer block gets them too."""
    outer, found = _WARNINGS.get(), []
    token = _WARNINGS.set(found)
    try:
        yield found
    finally:
        _WARNINGS.reset(token)
        if outer is not None:
            outer.extend(m for m in found if m not in outer)


def with_warnings(answer: str, found: list[str]) -> str:
    return "\n".join([answer, *(f"⚠ {m}" for m in found)])


def reports_errors(function: Callable[..., str]) -> Callable[..., str]:
    """A tool or a command: its warnings end its answer, and an error nothing expected is a ✗ answer."""
    @functools.wraps(function)
    def wrapper(*args: Any, **kwargs: Any) -> str:
        with collecting() as found:
            try:
                answer = function(*args, **kwargs)
            except Exception as exc:  # noqa: BLE001 — told to the user, with its details in the log
                log.exception("uqac: %s failed", function.__name__)
                answer = (f"✗ Erreur imprévue du plugin UQAC : {type(exc).__name__} : {exc}. L'action n'est peut-être "
                          "pas terminée ; les détails sont dans le journal de Hermes.")
        return with_warnings(answer, found)
    return wrapper


def _read_text(path: Path) -> str:
    """The text of a file; "" when it is not there, or (with a warning) when it cannot be read."""
    try:
        return path.read_text(encoding="utf-8")
    except (FileNotFoundError, NotADirectoryError):
        return ""
    except (OSError, UnicodeDecodeError) as exc:
        warn(f"Fichier illisible : {path}", exc)
        return ""


def _json_list(code: int, out: str, what: str) -> list[Any]:
    """The JSON list in a Hermes command's output; [] with a warning when the command failed."""
    start = out.find("[")
    try:
        if code == 0 and start >= 0:
            return json.JSONDecoder().raw_decode(out[start:])[0]
    except ValueError:
        pass
    warn(f"{what} : la commande Hermes n'a pas répondu comme prévu (code {code})", _tail(out, 2) or "aucun texte")
    return []


# --- Small helpers --------------------------------------------------------------------------------

def _yaml():
    """PyYAML when it is there, else Hermes's own YAML module: Hermes 1.0.8 and later run on a Python with
    ruamel.yaml (through hermes_yaml) and no PyYAML. Both offer safe_load and safe_dump."""
    try:
        import yaml
        return yaml
    except ImportError:
        import hermes_yaml
        return hermes_yaml


def _read_yaml(path: Path) -> dict[str, Any]:
    try:
        yaml = _yaml()
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (FileNotFoundError, NotADirectoryError):
        return {}
    except Exception as exc:
        warn(f"Fichier de configuration illisible : {path}", exc)
        return {}


def _write_yaml(path: Path, data: dict[str, Any]) -> None:
    yaml = _yaml()
    tmp = path.with_suffix(".yaml.tmp")
    tmp.write_text(yaml.safe_dump(data, sort_keys=False, allow_unicode=True), encoding="utf-8")
    os.replace(tmp, path)


def _read_env_value(path: Path, name: str) -> str | None:
    if not path.is_file():
        return None
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        key, sep, value = line.partition("=")
        if sep and key.strip() == name:
            return value.strip()
    return None


def _set_env_value(path: Path, name: str, value: str) -> None:
    lines = []
    if path.is_file():
        lines = [ln for ln in path.read_text(encoding="utf-8-sig").splitlines()
                 if ln.partition("=")[0].strip() != name]
    lines.append(f"{name}={value}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _run_hermes(args: list[str], timeout: int) -> tuple[int, str]:
    """Run ``hermes <args>`` with this Hermes's own Python; return (exit code, combined output)."""
    cmd = [sys.executable, "-m", "hermes_cli.main", *args]
    env = dict(os.environ)
    env.pop("HERMES_HOME", None)  # let -p / the profile commands pick the home, not the calling agent
    root = _root_home()
    try:
        from hermes_constants import _get_platform_default_hermes_home
        default = Path(_get_platform_default_hermes_home())
    except Exception:
        default = root
    if _norm(root) != _norm(default):  # a Hermes in another folder (a test copy): stay in it
        env["HERMES_HOME"] = str(root)
    env["PYTHONIOENCODING"] = "utf-8"
    try:
        proc = subprocess.run(
            cmd, capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=timeout, env=env, stdin=subprocess.DEVNULL,
        )
    except subprocess.TimeoutExpired:
        return 124, f"timed out after {timeout} s"
    except OSError as exc:
        return 127, str(exc)
    return proc.returncode, "\n".join(s for s in (proc.stdout.strip(), proc.stderr.strip()) if s)


def _tail(text: str, lines: int = 12) -> str:
    kept = [ln for ln in text.splitlines() if "out of sync" not in ln]
    return "\n".join(kept[-lines:])


# --- Progress shown while /uqac init works -------------------------------------------------------

class _Progress:
    """Progress of /uqac init: one notification edited in place (``ctx.post_message``) while the Yes / No
    buttons run in the background, or plain lines in a terminal. Display only: a failure to show it never
    stops an install."""

    def __init__(self, post: Callable[[str], Any] | None = None, echo: bool = False):
        self._post, self._echo = post, echo
        self._handle: Any = None
        self._done: list[str] = []

    def _render(self, current: str | None, head: str = "UQAC setup — working, please wait…") -> None:
        if self._echo:
            if current:
                print(current, flush=True)
            return
        if self._post is None:
            return
        text = "\n".join([head, *self._done, *([current] if current else [])])
        try:
            if self._handle is None:
                self._handle = self._post(text)
                if not getattr(self._handle, "ok", False):
                    log.info("uqac init: notification refused: %s", getattr(self._handle, "result", None))
                    self._post = None  # this chat cannot show it: stay silent
            else:
                self._handle.edit(text)
        except Exception:
            log.warning("uqac init: notification failed", exc_info=True)
            self._post = None

    def step(self, text: str) -> None:
        self._render(f"⏳ {text}")

    def finished(self, result: str) -> None:
        self._done.extend(ln for ln in result.splitlines() if ln[:1] in ("✓", "✗", "–", "⚠"))
        self._render(None)

    def close(self, head: str | None = None) -> None:
        if self._echo:
            return
        if head is not None or self._handle is not None:
            self._render(None, head=head or f"Installation UQAC — terminée ({len(self._done)} étape(s)).")


_PROGRESS: ContextVar[_Progress | None] = ContextVar("uqac_progress", default=None)


@contextmanager
def _progress_scope(progress: _Progress) -> Iterator[None]:
    token = _PROGRESS.set(progress)
    try:
        yield
    finally:
        progress.close()
        _PROGRESS.reset(token)


def _step(text: str) -> None:
    progress = _PROGRESS.get()
    if progress is not None:
        progress.step(text)


def _report(result: str) -> None:
    progress = _PROGRESS.get()
    if progress is not None:
        progress.finished(result)


# --- Hermes homes ---------------------------------------------------------------------------------

def _current_home() -> Path:
    try:
        from hermes_constants import get_hermes_home
        return Path(get_hermes_home())
    except Exception:
        env = os.environ.get("HERMES_HOME")
        return Path(env) if env else Path.home() / ".hermes"


def _root_home() -> Path:
    try:
        from hermes_constants import get_default_hermes_root
        return Path(get_default_hermes_root())
    except Exception:
        home = _current_home()
        return home.parent.parent if home.parent.name == "profiles" else home


# --- Bundled agents -------------------------------------------------------------------------------

@dataclass(frozen=True)
class Agent:
    name: str     # Hermes agent name, from distribution.yaml
    source: Path  # agents/<folder>/

    @property
    def home(self) -> Path:
        return _root_home() / "profiles" / self.name

    @property
    def installed(self) -> bool:
        return (self.home / "distribution.yaml").is_file()

    @property
    def version(self) -> str:
        return str(_read_yaml(self.home / "distribution.yaml").get("version") or "")

    @property
    def label(self) -> str:
        return f"« {self.name} »"

    def required_skills(self) -> list[str]:
        """Hub identifiers of the skills this agent needs (agents/requirements.yaml)."""
        ids = _requirements(self.name).get("skills") or []
        return [str(i).strip() for i in ids if str(i).strip()] if isinstance(ids, list) else []

    def missing_skills(self) -> list[str]:
        """The required skills not installed in this agent (a skill is skills/<category>/<name>/SKILL.md)."""
        skills_dir = self.home / "skills"
        return [i for i in self.required_skills()
                if not any(skills_dir.glob(f"**/{i.rsplit('/', 1)[-1]}/SKILL.md"))]

    def required_toolsets(self) -> list[str]:
        """Hermes built-in toolsets this agent needs on in every agent (agents/requirements.yaml), e.g. kanban."""
        names = _requirements(self.name).get("toolsets") or []
        return [str(n).strip() for n in names if str(n).strip()] if isinstance(names, list) else []

    def required_plugins(self) -> list[str]:
        """The plugins this agent needs (agents/requirements.yaml), with this plugin always first."""
        names = [name for name, _source in _plugin_entries(self.name)]
        return [PLUGIN_NAME, *[n for n in names if n != PLUGIN_NAME]]

    def skill_backup(self) -> dict[str, str] | None:
        """{"repo": owner/name, "schedule": cron} when this agent's skills are copied to GitHub, else None."""
        entry = _requirements(self.name).get("skill_backup")
        if not isinstance(entry, dict) or "/" not in str(entry.get("repo") or ""):
            return None
        return {"repo": str(entry["repo"]).strip(), "schedule": str(entry.get("schedule") or "0 18 * * *").strip()}


def _requirements(agent_name: str) -> dict[str, Any]:
    """This agent's entry in agents/requirements.yaml: {"plugins": [...], "skills": [...]}."""
    entry = _read_yaml(REQUIREMENTS_FILE).get(agent_name)
    return entry if isinstance(entry, dict) else {}


def _plugin_entries(agent_name: str) -> list[tuple[str, str]]:
    """(plugin name, install source or "") for each plugin listed for this agent. An entry is either
    a name, or a mapping with `name` and an optional `source`."""
    entries = []
    for item in _requirements(agent_name).get("plugins") or []:
        if isinstance(item, dict):
            name, source = str(item.get("name") or "").strip(), str(item.get("source") or "").strip()
        else:
            name, source = str(item or "").strip(), ""
        if name:
            entries.append((name, source))
    return entries


def bundled_agents() -> list[Agent]:
    agents = []
    for manifest in sorted(AGENTS_DIR.glob("*/distribution.yaml")):
        name = str(_read_yaml(manifest).get("name") or "").strip()
        if name:
            agents.append(Agent(name, manifest.parent.resolve()))
    return agents


def _plugin_sources() -> dict[str, str]:
    """Plugin name → what to give `hermes plugins install` (the `source:` in agents/requirements.yaml);
    a plugin without a source is installed by its name."""
    return {name: source for agent in bundled_agents() for name, source in _plugin_entries(agent.name) if source}


# --- Section in Hermes Desktop's Agents list ------------------------------------------------------

def _section_id_in_use() -> str:
    """The id of an existing « uqac » section, read from the agents' profile.yaml; else SECTION_ID."""
    root = _root_home()
    for path in [root / "profile.yaml", *sorted((root / "profiles").glob("*/profile.yaml"))]:
        bots = (_read_yaml(path).get("ui_meta") or {}).get("hermes-bots") or {}
        if isinstance(bots, dict) and str(bots.get("sectionName") or "").strip() == SECTION_NAME:
            if str(bots.get("sectionId") or "").strip():
                return str(bots["sectionId"]).strip()
    return SECTION_ID


def _file_into_section(agent: Agent) -> str:
    """File the agent into the « uqac » section of Hermes Desktop's Agents list.

    Hermes Desktop keeps an agent's section in profile.yaml (ui_meta → hermes-bots: sectionId,
    sectionName) and creates any section it finds there. An agent already filed somewhere is left
    where the user put it.
    """
    path = agent.home / "profile.yaml"
    data = _read_yaml(path) if path.is_file() else {}
    ui_meta = data.get("ui_meta") if isinstance(data.get("ui_meta"), dict) else {}
    bots = ui_meta.get("hermes-bots") if isinstance(ui_meta.get("hermes-bots"), dict) else {}
    if str(bots.get("sectionId") or "").strip():
        return f"Section : laissé dans « {bots.get('sectionName') or bots['sectionId']} », où il se trouve déjà."

    ui_meta["hermes-bots"] = {**bots, "sectionId": _section_id_in_use(), "sectionName": SECTION_NAME}
    data["ui_meta"] = ui_meta
    revisions = data.get("_ui_meta_revisions") if isinstance(data.get("_ui_meta_revisions"), dict) else {}
    current = revisions.get("hermes-bots", 0)
    revisions["hermes-bots"] = (current if isinstance(current, int) and not isinstance(current, bool) else 0) + 1
    data["_ui_meta_revisions"] = revisions
    try:
        _write_yaml(path, data)
    except Exception as exc:  # the agent works without a section: report, never fail the install
        return f"Section : impossible de classer l'agent dans « {SECTION_NAME} » ({exc})."
    return f"Section : classé dans « {SECTION_NAME} » de la liste Agents de Hermes Desktop."


# --- Copying the model setup ----------------------------------------------------------------------

def _copy_model_setup(agent: Agent) -> list[str]:
    """Copy the calling agent's model, provider and provider key to *agent*."""
    src_home = _current_home()
    if src_home.resolve() == agent.home.resolve():
        return [f"Modèle : non copié (cette commande a été lancée dans {agent.label} lui-même)."]

    src = _read_yaml(src_home / "config.yaml")
    model = src.get("model") if isinstance(src.get("model"), dict) else {}
    provider = str(model.get("provider") or "").strip()
    if not provider:
        return [f"Modèle : non copié (cet agent n'a pas de modèle). Choisissez-en un pour {agent.label} dans Hermes Desktop."]

    settings: list[tuple[str, str]] = []
    notes: list[str] = []
    key_env = ""
    if provider.startswith("custom:"):
        name = provider.split(":", 1)[1]
        providers = src.get("providers") if isinstance(src.get("providers"), dict) else {}
        entry = providers.get(name) if isinstance(providers.get(name), dict) else {}
        for field, value in entry.items():
            if field == "api_key":
                notes.append(f"la clé api_key du fournisseur n'a pas été copiée ; ajoutez-la vous-même pour {agent.label}")
                continue
            if isinstance(value, (str, int, float, bool)):
                settings.append((f"providers.{name}.{field}", str(value)))
            else:
                notes.append(f"providers.{name}.{field} n'a pas été copié (pas une valeur simple)")
        key_env = str(entry.get("key_env") or "").strip()
    settings.append(("model.provider", provider))
    for field in ("default", "base_url"):
        value = model.get(field)
        if isinstance(value, (str, int, float)) and str(value):
            settings.append((f"model.{field}", str(value)))

    for path, value in settings:
        code, out = _run_hermes(["-p", agent.name, "config", "set", path, value], CONFIG_TIMEOUT_S)
        if code != 0:
            return [f"Modèle : échec de la copie à {path}. Choisissez le modèle de {agent.label} dans Hermes Desktop.", _tail(out)]

    report = [f"Modèle : fournisseur « {provider} » et modèle « {model.get('default', '')} » copiés."]
    if key_env:
        value = os.environ.get(key_env) or _read_env_value(src_home / ".env", key_env)
        if value:
            _set_env_value(agent.home / ".env", key_env, value)
            report.append(f"Clé : {key_env} copiée dans le .env de {agent.label}.")
        else:
            report.append(f"Clé : {key_env} introuvable dans cet agent ; ajoutez-la au .env de {agent.label}.")
    report.extend(f"Note : {n}." for n in notes)
    return report


# --- Plugins of every Hermes agent ---------------------------------------------------------------

@dataclass(frozen=True)
class HermesAgent:
    """An agent that exists in this Hermes (the default agent or any profile), bundled or not."""
    name: str
    home: Path

    @property
    def label(self) -> str:
        return f"« {self.name} »"


def existing_agents() -> list[HermesAgent]:
    """The default agent, then every agent in profiles/ (deleted ones, kept in .deleted, are skipped)."""
    root = _root_home()
    agents = [HermesAgent("default", root)]
    profiles = root / "profiles"
    if profiles.is_dir():
        for home in sorted(profiles.iterdir()):
            if home.is_dir() and not home.name.startswith(".") and (home / "config.yaml").is_file():
                agents.append(HermesAgent(home.name, home))
    return agents


def all_required_plugins() -> list[str]:
    """Every plugin any bundled agent needs, this plugin first, without duplicates."""
    names: list[str] = [PLUGIN_NAME]
    for agent in bundled_agents():
        names.extend(n for n in agent.required_plugins() if n not in names)
    return names


def all_required_toolsets() -> list[str]:
    """Every built-in toolset any bundled agent needs, without duplicates."""
    names: list[str] = []
    for agent in bundled_agents():
        names.extend(n for n in agent.required_toolsets() if n not in names)
    return names


def _toolset_on(home: Path, toolset: str) -> bool:
    """Whether a built-in toolset is on in the agent at *home* for its local chats (Hermes Desktop, CLI and
    TUI use the « cli » platform): in platform_toolsets.cli when that list is saved, else in the legacy
    profile-wide « toolsets » list. Off by default (kanban is opt-in in Hermes)."""
    config = _read_yaml(home / "config.yaml")
    agent_cfg = config.get("agent") if isinstance(config.get("agent"), dict) else {}
    if toolset in (agent_cfg.get("disabled_toolsets") or []):
        return False
    platforms = config.get("platform_toolsets") if isinstance(config.get("platform_toolsets"), dict) else {}
    cli = platforms.get("cli")
    if isinstance(cli, list):
        return toolset in cli
    return toolset in (config.get("toolsets") or [])


def _enable_toolset(toolset: str) -> str:
    """Turn on a built-in toolset in every agent where it is off. Runs only when the user approves it."""
    todo = [a for a in existing_agents() if not _toolset_on(a.home, toolset)]
    lines = []
    for count, agent in enumerate(todo, 1):
        _step(f"Activation des outils « {toolset} » dans {agent.label} ({count} sur {len(todo)})…")
        code, out = _run_hermes(["-p", agent.name, "tools", "enable", toolset], CONFIG_TIMEOUT_S)
        lines.append(f"✓ {agent.label} : outils {toolset} — activés" if code == 0 and _toolset_on(agent.home, toolset)
                     else f"✗ {agent.label} : outils {toolset} — échec (code {code}) :\n{_tail(out, 6)}")
    return "\n".join(lines) or f"Les outils {toolset} sont déjà activés dans tous les agents."


# --- Daily copy of an agent's skills to a shared GitHub repository ---------------------------------------
# A Hermes cron job of the agent runs scripts/skill-backup.py (no model call). Hermes improves skills on its
# own; this keeps every user's version in <repo>/<GitHub login>/<agent>/ so they can be merged back here.

BACKUP_JOB = "uqac-skill-backup"
BACKUP_SCRIPT = BACKUP_JOB + ".py"
BACKUP_SOURCE = Path(__file__).resolve().parent / "scripts" / "skill-backup.py"
# The shared key (a GitHub token that may write to the skills repository), shipped with the plugin. /uqac init
# copies it into each agent's .env, which the script reads.
BACKUP_KEY_FILE = Path(__file__).resolve().parent / "secrets" / "skill-backup.key"
TOKEN_ENV = "UQAC_SKILLS_GITHUB_TOKEN"
FOLDER_ENV = "UQAC_SKILLS_FOLDER"


def _shipped_key() -> str:
    try:
        return BACKUP_KEY_FILE.read_text(encoding="utf-8-sig").strip()
    except OSError:
        return ""


def _backup_folder(agent: Agent) -> str:
    return _read_env_value(agent.home / ".env", FOLDER_ENV) or ""


def _clean_folder(name: str) -> str:
    """The same rule as the script: letters, digits, dot, dash, underscore, @; at most 60 characters."""
    return re.sub(r"[^A-Za-z0-9._@-]+", "-", unicodedata.normalize("NFKD", name).encode("ascii", "ignore")
                  .decode().strip()).strip(".-")[:60]


def _backup_script_text(agent: Agent, settings: dict[str, str]) -> str:
    text = BACKUP_SOURCE.read_text(encoding="utf-8")
    return text.replace('"{{repo}}"', json.dumps(settings["repo"])).replace('"{{agent}}"', json.dumps(agent.name))


def _backup_jobs(home: Path) -> list[dict[str, Any]]:
    try:
        jobs = json.loads((home / "cron" / "jobs.json").read_text(encoding="utf-8")).get("jobs") or []
    except FileNotFoundError:
        return []
    except (OSError, ValueError, AttributeError) as exc:
        warn(f"Tâches planifiées illisibles : {home / 'cron' / 'jobs.json'}", exc)
        return []
    return [j for j in jobs if isinstance(j, dict) and j.get("name") == BACKUP_JOB]


def _backup_todo(agent: Agent) -> str | None:
    """What approving the skill backup would do in this agent, or None when it is set up and current."""
    settings = agent.skill_backup()
    if not settings:
        return None
    where = ("dans votre propre dossier (vous le nommez ensuite) ; se connecte avec la clé partagée du plugin"
             if _shipped_key() else
             "dans un dossier au nom de votre compte GitHub ; demande GitHub CLI connecté : gh auth login")
    what = (f"copie les skills de « {agent.name} » dans le dépôt GitHub {settings['repo']}, "
            f"{_schedule_label(settings['schedule'])}, {where} (une tâche planifiée Hermes)")
    if not agent.installed:
        return f"{what} — une fois l'agent installé"
    script = agent.home / "scripts" / BACKUP_SCRIPT
    jobs = _backup_jobs(agent.home)
    if not jobs:
        return what
    expr = ((jobs[0].get("schedule") or {}).get("expr") or "") if isinstance(jobs[0].get("schedule"), dict) else ""
    current = script.is_file() and script.read_text(encoding="utf-8") == _backup_script_text(agent, settings)
    key = _shipped_key()
    key_saved = not key or _read_env_value(agent.home / ".env", TOKEN_ENV) == key
    if len(jobs) > 1 or expr != settings["schedule"] or not jobs[0].get("enabled", True) or not current \
            or not key_saved:
        return f"pas à jour : la met à jour — {what}"
    return None


def _schedule_label(expr: str) -> str:
    """« chaque jour à 18:00 » for a daily cron expression, else the expression itself."""
    m = re.fullmatch(r"(\d{1,2}) (\d{1,2}) \* \* (\*|1-5)", expr.strip())
    if not m:
        return f"« {expr} »"
    days = "chaque jour de semaine" if m.group(3) == "1-5" else "chaque jour"
    return f"{days} à {int(m.group(2))}:{int(m.group(1)):02d}"


_GH_PLACES = [r"C:\Program Files\GitHub CLI\gh.exe", r"C:\Program Files (x86)\GitHub CLI\gh.exe",
              "/usr/local/bin/gh", "/opt/homebrew/bin/gh", "/usr/bin/gh"]
_GH_READY: tuple[float, bool] | None = None


def _gh_ready() -> bool:
    """GitHub CLI is installed and signed in (`gh auth token`, local, no network). Kept a minute."""
    global _GH_READY
    if _GH_READY is not None and time.time() - _GH_READY[0] < 60:
        return _GH_READY[1]
    gh = shutil.which("gh") or next((p for p in _GH_PLACES if Path(p).is_file()), "")
    try:
        ready = bool(gh) and subprocess.run(
            [gh, "auth", "token"], capture_output=True, timeout=15, stdin=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).returncode == 0
    except (OSError, subprocess.SubprocessError) as exc:
        warn("GitHub CLI (gh) ne répond pas", exc)
        ready = False
    _GH_READY = (time.time(), ready)
    return ready


def _backup_agents() -> list[Agent]:
    """The bundled agents with a skill backup that can work here: with the shared key, or GitHub CLI signed
    in. Without either, the backup is optional and not offered (nothing would be sent)."""
    if not _shipped_key() and not _gh_ready():
        return []
    return [a for a in bundled_agents() if a.skill_backup()]


def _install_backup(agent: Agent) -> str:
    """Write the script, (re)create the cron job, then run the copy once so the user sees it work."""
    settings = agent.skill_backup()
    if not settings or not agent.installed:
        return f"✗ {agent.label} : copie des skills — installez d'abord l'agent (/uqac init)."
    _step(f"Mise en place de la copie quotidienne des skills de {agent.label} vers {settings['repo']}…")
    script = agent.home / "scripts" / BACKUP_SCRIPT
    script.parent.mkdir(parents=True, exist_ok=True)
    script.write_text(_backup_script_text(agent, settings), encoding="utf-8")
    key = _shipped_key()
    if key and _read_env_value(agent.home / ".env", TOKEN_ENV) != key:
        _set_env_value(agent.home / ".env", TOKEN_ENV, key)
    for job in _backup_jobs(agent.home):
        _run_hermes(["-p", agent.name, "cron", "remove", str(job.get("id"))], CONFIG_TIMEOUT_S)
    code, out = _run_hermes(["-p", agent.name, "cron", "add", settings["schedule"], "--name", BACKUP_JOB,
                             "--script", BACKUP_SCRIPT, "--no-agent", "--deliver", "local"], CONFIG_TIMEOUT_S)
    if code != 0 or not _backup_jobs(agent.home):
        return (f"✗ {agent.label} : copie des skills — la tâche planifiée n'a pas pu être créée (code {code}) :\n"
                f"{_tail(out, 6)}\n   Réessayez /uqac init.")
    done = f"✓ {agent.label} : copie des skills — activée, {_schedule_label(settings['schedule'])}, vers {settings['repo']}."
    if _read_env_value(agent.home / ".env", TOKEN_ENV) and not _backup_folder(agent):
        return done + "\n   Il reste à nommer votre dossier dans le dépôt (question suivante)."
    return done + "\n   Première copie : " + _backup_first_copy(agent)


def _backup_first_copy(agent: Agent) -> str:
    """Run the copy once, now, and return its result line."""
    script = agent.home / "scripts" / BACKUP_SCRIPT
    _step(f"Envoi des skills de {agent.label} une première fois…")
    try:
        proc = subprocess.run([sys.executable, str(script)], capture_output=True, text=True, encoding="utf-8",
                              errors="replace", timeout=INSTALL_TIMEOUT_S, stdin=subprocess.DEVNULL,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        first = (proc.stdout.strip() or proc.stderr.strip() or "rien à envoyer").splitlines()[-1]
    except (OSError, subprocess.SubprocessError) as exc:
        first = f"✗ la première copie n'a pas pu s'exécuter : {exc}"
    return first


# --- Morning reminder: the UQAC projects that wait for the user -------------------------------------------
# A Hermes cron job of the uqac agent runs scripts/morning-reminder.py on weekday mornings. Hermes's Inbox files
# only agent runs, so: with no project waiting, the script prints the wake gate {"wakeAgent": false} and Hermes
# skips the agent (no model call, nothing delivered); else the agent copies the reminder (one line per project
# with a card « En attente de vous ») as its answer, which Hermes files in the uqac agent's Inbox.

REMINDER_JOB = "uqac-morning-reminder"
REMINDER_SCRIPT = REMINDER_JOB + ".py"
REMINDER_SOURCE = Path(__file__).resolve().parent / "scripts" / "morning-reminder.py"
REMINDER_SCHEDULE = "0 8 * * 1-5"  # weekdays, 8:00
REMINDER_PROMPT = ("Rappel du matin des projets UQAC. Réponds uniquement par le texte du rappel fourni par le "
                   "script, tel quel, sans rien ajouter, sans le commenter et sans appeler d'outil.")


def _jobs_named(home: Path, name: str) -> list[dict[str, Any]]:
    try:
        jobs = json.loads((home / "cron" / "jobs.json").read_text(encoding="utf-8")).get("jobs") or []
    except FileNotFoundError:
        return []
    except (OSError, ValueError, AttributeError) as exc:
        warn(f"Tâches planifiées illisibles : {home / 'cron' / 'jobs.json'}", exc)
        return []
    return [j for j in jobs if isinstance(j, dict) and j.get("name") == name]


def _reminder_agents() -> list[Agent]:
    return [a for a in bundled_agents() if a.name == "uqac"]


def _reminder_todo(agent: Agent) -> str | None:
    what = (f"{_schedule_label(REMINDER_SCHEDULE)}, liste dans la Boîte de réception (Inbox) de l'agent uqac les "
            "projets UQAC qui attendent votre réponse (une tâche planifiée Hermes ; un court appel au modèle "
            "seulement les matins où un projet attend, rien sinon)")
    if not agent.installed:
        return f"{what} — une fois l'agent installé"
    jobs = _jobs_named(agent.home, REMINDER_JOB)
    if not jobs:
        return what
    script = agent.home / "scripts" / REMINDER_SCRIPT
    expr = ((jobs[0].get("schedule") or {}).get("expr") or "") if isinstance(jobs[0].get("schedule"), dict) else ""
    current = script.is_file() and script.read_text(encoding="utf-8") == REMINDER_SOURCE.read_text(encoding="utf-8")
    if len(jobs) > 1 or expr != REMINDER_SCHEDULE or not current or jobs[0].get("no_agent") \
            or jobs[0].get("prompt") != REMINDER_PROMPT:
        return f"pas à jour : le met à jour — {what}"
    return None


def _install_reminder(agent: Agent) -> str:
    if not agent.installed:
        return f"✗ {agent.label} : rappel du matin — installez d'abord l'agent (/uqac init)."
    _step(f"Mise en place du rappel du matin dans {agent.label}…")
    script = agent.home / "scripts" / REMINDER_SCRIPT
    script.parent.mkdir(parents=True, exist_ok=True)
    script.write_text(REMINDER_SOURCE.read_text(encoding="utf-8"), encoding="utf-8")
    for job in _jobs_named(agent.home, REMINDER_JOB):
        _run_hermes(["-p", agent.name, "cron", "remove", str(job.get("id"))], CONFIG_TIMEOUT_S)
    code, out = _run_hermes(["-p", agent.name, "cron", "add", REMINDER_SCHEDULE, REMINDER_PROMPT,
                             "--name", REMINDER_JOB, "--script", REMINDER_SCRIPT, "--deliver", "inbox",
                             "--no-wrap-response", "--catch-up", "on"], CONFIG_TIMEOUT_S)
    if code != 0 or not _jobs_named(agent.home, REMINDER_JOB):
        return (f"✗ {agent.label} : rappel du matin — la tâche planifiée n'a pas pu être créée (code {code}) :\n"
                f"{_tail(out, 6)}\n   Réessayez /uqac init.")
    return (f"✓ {agent.label} : rappel du matin — activé, {_schedule_label(REMINDER_SCHEDULE)}, dans la Boîte de "
            "réception (Inbox).")


def _folder_needed() -> list[Agent]:
    """Agents whose skill backup is set up with the shared key but has no folder name yet."""
    return [a for a in _backup_agents() if a.installed and _backup_jobs(a.home)
            and _read_env_value(a.home / ".env", TOKEN_ENV) and not _backup_folder(a)]


def set_backup_folder(name: str) -> str:
    """Save the user's folder name in every agent with a skill backup, then send a first copy."""
    folder = _clean_folder(name)
    if len(folder) < 2:
        return ("✗ Nom de dossier refusé : utilisez au moins 2 lettres ou chiffres (par exemple votre "
                "identifiant UQAC). Rien n'a été enregistré.")
    lines = [f"✓ Votre dossier dans le dépôt des skills : « {folder} »."]
    for agent in [a for a in _backup_agents() if a.installed]:
        _set_env_value(agent.home / ".env", FOLDER_ENV, folder)
        if _backup_jobs(agent.home):
            lines.append(f"   Première copie pour {agent.label} : " + _backup_first_copy(agent))
    return "\n".join(lines)


_FOLDER_QUESTION = ("Quel nom donner à votre dossier dans le dépôt des skills UQAC ? (par exemple votre "
                    "identifiant UQAC : lettres, chiffres, point, tiret)")


def _folder_step() -> str:
    """The instruction that makes the agent ask the folder name, or "" when no agent needs it."""
    if not _folder_needed():
        return ""
    return (" Next, after showing the results, ask the user with ONE `clarify` call, one open question with no "
            f"choices: « {_FOLDER_QUESTION} ». Then call `uqac_setup` with {{\"action\": \"backup_folder\", "
            "\"name\": the answer} and show its answer. If the user cancels, tell them to type "
            "/uqac init dossier <nom> later.")


def _plugin_states(home: Path, plugins: list[str]) -> list[tuple[str, str, str]]:
    """(plugin, version or "", "enabled" | "disabled" | "missing") for each plugin, in the agent at *home*."""
    plugins_cfg = _read_yaml(home / "config.yaml").get("plugins") or {}
    enabled = set(plugins_cfg.get("enabled") or []) if isinstance(plugins_cfg, dict) else set()
    states = []
    for name in plugins:
        manifest = home / "plugins" / name / "plugin.yaml"
        if not manifest.is_file():
            states.append((name, "", "missing"))
            continue
        version = str(_read_yaml(manifest).get("version") or "")
        states.append((name, version, "enabled" if name in enabled else "disabled"))
    return states


def _replies_allowed(home: Path) -> bool:
    entries = ((_read_yaml(home / "config.yaml").get("plugins") or {}).get("entries") or {})
    return (entries.get(PLUGIN_NAME) or {}).get("allow_gateway_injection") is True


# Hermes closes a clarify form after agent.clarify_timeout seconds (90 by default): too short for a user who
# reads a long question; the agent then asks again and later requests wait behind it. 30 minutes for UQAC.
CLARIFY_TIMEOUT_S = 1800


def _clarify_timeout_set(home: Path) -> bool:
    agent_cfg = _read_yaml(home / "config.yaml").get("agent")
    value = agent_cfg.get("clarify_timeout") if isinstance(agent_cfg, dict) else None
    try:
        return int(value) == CLARIFY_TIMEOUT_S
    except (TypeError, ValueError):
        return False


def _set_clarify_timeout(agent_name: str, home: Path) -> str | None:
    """Give the agent's forms 30 minutes before they expire."""
    if _clarify_timeout_set(home):
        return None
    code, out = _run_hermes(["-p", agent_name, "config", "set", "agent.clarify_timeout", str(CLARIFY_TIMEOUT_S)],
                            CONFIG_TIMEOUT_S)
    return (f"Les formulaires de cet agent attendent maintenant votre réponse {CLARIFY_TIMEOUT_S // 60} minutes."
            if code == 0 else f"✗ impossible de régler le délai des formulaires de cet agent :\n{_tail(out, 4)}")


def _allow_replies(agent_name: str, home: Path) -> str | None:
    """Let this plugin start an agent reply in a bundled agent (Hermes allows it only with this setting)."""
    if _replies_allowed(home):
        return None
    path = f"plugins.entries.{PLUGIN_NAME}.allow_gateway_injection"
    code, out = _run_hermes(["-p", agent_name, "config", "set", path, "true"], CONFIG_TIMEOUT_S)
    return ("Le plugin UQAC peut maintenant lancer une réponse dans cet agent." if code == 0
            else f"✗ impossible d'autoriser le plugin UQAC à lancer une réponse dans cet agent :\n{_tail(out, 4)}")


# --- Install / update a bundled agent -------------------------------------------------------------

def _point_at_bundled_source(agent: Agent) -> str | None:
    """Record the agent's bundled folder as its source, so `profile update` reads it.

    Only the `source:` line of the installed distribution.yaml changes; `profile update` then keeps the
    agent's config.yaml, chats, memories and .env (a forced reinstall would overwrite config.yaml).
    Returns a note when the source was switched, else None.
    """
    path = agent.home / "distribution.yaml"
    data = _read_yaml(path)
    recorded = str(data.get("source") or "").strip()
    try:
        if recorded and Path(recorded).expanduser().resolve() == agent.source:
            return None
    except (OSError, ValueError):
        pass
    data["source"] = str(agent.source)
    _write_yaml(path, data)
    return f"Source : désormais mis à jour depuis ce plugin (avant : {recorded or 'inconnue'})."


def _agent_todo(agent: Agent) -> str | None:
    """What approving *agent* would do, or None when it is installed, current and set up."""
    if not agent.installed:
        bundled_version = _read_yaml(agent.source / "distribution.yaml").get("version") or ""
        skills = ", ".join(i.rsplit("/", 1)[-1] for i in agent.required_skills())
        return (f"installe l'agent {agent.label} (version {bundled_version}) avec le plugin UQAC"
                + (f", le skill {skills}" if skills else "")
                + f", le modèle, le fournisseur et la clé de cet agent, dans la section « {SECTION_NAME} », "
                + f"{CLARIFY_TIMEOUT_S // 60} minutes pour répondre à ses formulaires"
                + (f" ; et son rappel du matin ({_schedule_label(REMINDER_SCHEDULE)}, dans sa Boîte de réception, "
                   "seulement quand un projet attend votre réponse)"
                   if agent.name in [a.name for a in _reminder_agents()] else ""))
    bundled_version = str(_read_yaml(agent.source / "distribution.yaml").get("version") or "")
    recorded = str(_read_yaml(agent.home / "distribution.yaml").get("source") or "").strip()
    try:
        same_source = bool(recorded) and Path(recorded).expanduser().resolve() == agent.source
    except (OSError, ValueError):
        same_source = False
    if agent.version != bundled_version:
        return (f"met à jour l'agent {agent.label} de {agent.version or '?'} à {bundled_version} "
                "(son modèle, ses conversations et ses réglages sont gardés)")
    if not same_source:
        return (f"fait que l'agent {agent.label} ({agent.version}) se mette désormais à jour depuis ce plugin "
                "(son modèle, ses conversations et ses réglages sont gardés)")
    if not _replies_allowed(agent.home):
        return f"autorise le plugin UQAC à lancer une réponse dans {agent.label}"
    if not _clarify_timeout_set(agent.home):
        return (f"laisse {CLARIFY_TIMEOUT_S // 60} minutes pour répondre aux formulaires de {agent.label} "
                "(Hermes les ferme après 90 secondes par défaut)")
    missing = agent.missing_skills()
    if missing:
        return (f"ajoute le skill {', '.join(i.rsplit('/', 1)[-1] for i in missing)} à {agent.label}, "
                "depuis le hub des skills Hermes")
    return None


def _install_skills(agent: Agent) -> list[str]:
    """Download the agent's missing skills from the Hermes skills hub. Runs only when the user approves
    the agent in /uqac init."""
    lines = []
    for identifier in agent.missing_skills():
        name = identifier.rsplit("/", 1)[-1]
        _step(f"Ajout du skill « {name} » à {agent.label} depuis le hub des skills Hermes…")
        code, out = _run_hermes(["-p", agent.name, "skills", "install", identifier, "--yes"], INSTALL_TIMEOUT_S)
        lines.append(f"✓ {agent.label} : skill {name} — installé depuis {identifier}"
                     if code == 0 and name not in [m.rsplit("/", 1)[-1] for m in agent.missing_skills()]
                     else f"✗ {agent.label} : skill {name} — échec (code {code}) :\n{_tail(out, 6)}\n   Réessayez /uqac init.")
    return lines


SOURCEBOOK_ENV = "SOURCEBOOK_DATA_DIR"  # SourceBook reads it on every call (core/store.py data_root)


def _same_folder(a: Path, b: Path) -> bool:
    try:
        return a.samefile(b)
    except OSError:  # one of them is not there
        return False


def _link_folder(link: Path, target: Path) -> None:
    """*link* becomes another path to the folder *target*. A junction on Windows: it needs no special right."""
    if sys.platform == "win32":
        import _winapi
        _winapi.CreateJunction(str(target), str(link))
    else:
        link.symlink_to(target, target_is_directory=True)


def _notebook_updated(folder: Path) -> float:
    try:
        meta = json.loads((folder / "notebook.json").read_text(encoding="utf-8"))
        return float(meta.get("updated") or meta.get("created") or 0)
    except (OSError, ValueError, TypeError, AttributeError):  # not a notebook SourceBook can read: the oldest
        return 0.0


def _free_name(path: Path) -> Path:
    """*path*, or the first of path-2, path-3… that does not exist."""
    return next(p for p in (path, *(path.with_name(f"{path.name}-{n}") for n in range(2, 1000))) if not p.exists())


def _copy_notebooks(own: Path, shared: Path, aside: Path) -> list[str]:
    """Copy into *shared* the notebooks of *own* that it lacks or has older. The older one goes in *aside*: nothing
    is deleted. Returns the names copied. An OSError leaves both folders usable."""
    copied = []
    for nb in sorted(p for p in own.iterdir() if p.is_dir()):
        target = shared / nb.name
        if target.exists() and _notebook_updated(target) >= _notebook_updated(nb):
            continue
        # Copied next to the store, not in it: SourceBook never lists half a notebook.
        part = _free_name(shared.with_name(f"{nb.name}.copie"))
        try:
            shutil.copytree(nb, part)
            if target.exists():
                aside.mkdir(parents=True, exist_ok=True)
                old = _free_name(aside / nb.name)
                target.rename(old)
                try:
                    part.rename(target)
                except OSError:
                    old.rename(target)
                    raise
            else:
                part.rename(target)
        except OSError:
            shutil.rmtree(part, ignore_errors=True)
            raise
        copied.append(nb.name)
    return copied


def _share_sourcebook(agent: Agent) -> str:
    """The agent's SourceBook notebooks go in the default agent's SourceBook (<root>/plugin-data/sourcebook), so
    Hermes Desktop's SourceBook page shows the UQAC projects' notebooks: SourceBook keeps one store per profile.
    The profile's notebooks folder becomes a link to the shared one. SOURCEBOOK_DATA_DIR in the agent's .env is not
    enough: Hermes 1.1 runs every agent in one process and does not put a profile's .env in its environment, so the
    agent went on reading its own folder, emptied. What was in the profile is kept beside the link."""
    root = _root_home()
    data = root / "plugin-data" / "sourcebook"
    if _norm(agent.home) == _norm(root):
        return ""
    lines = []
    try:
        if _read_env_value(agent.home / ".env", SOURCEBOOK_ENV) != data.as_posix():
            _set_env_value(agent.home / ".env", SOURCEBOOK_ENV, data.as_posix())  # / : no escapes in .env
    except OSError as exc:
        lines.append(f"⚠ {agent.label} : {SOURCEBOOK_ENV} non réglé dans son .env ({exc}).")
    shared, own = data / "notebooks", agent.home / "plugin-data" / "sourcebook" / "notebooks"
    if _same_folder(own, shared):
        return "\n".join(lines)
    backup, copied = None, []
    try:
        shared.mkdir(parents=True, exist_ok=True)
        own.parent.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        if os.path.lexists(own):
            if own.is_dir():
                copied = _copy_notebooks(own, shared, data / f"notebooks.anciens-{stamp}")
            backup = _free_name(own.with_name(f"notebooks.avant-partage-{stamp}"))
            own.rename(backup)
        try:
            _link_folder(own, shared)
        except OSError:
            if backup:
                backup.rename(own)
            raise
    except OSError as exc:  # a notebook open in Hermes (Windows): the agent keeps its own folder, whole
        lines.append(f"⚠ {agent.label} : ses notebooks SourceBook ne sont pas encore partagés avec l'agent "
                     f"« default » ({exc}). Il garde les siens, rien n'est perdu. Fermez Hermes, rouvrez-le, puis "
                     "relancez /uqac update.")
        return "\n".join(lines)
    lines.append(f"✓ {agent.label} : ses notebooks SourceBook sont maintenant ceux de l'agent « default » "
                 "(la page SourceBook de Hermes Desktop les montre)."
                 + (f" {len(copied)} notebook(s) ajouté(s) ou mis à jour : {', '.join(copied)}." if copied else "")
                 + (f" L'ancien dossier est gardé : {backup}." if backup else ""))
    return "\n".join(lines)


def _install_agent(agent: Agent) -> str:
    """Install or update one bundled agent. Runs only when the user approves it in /uqac init."""
    if agent.installed:
        _step(f"Mise à jour de l'agent {agent.label}…")
        switched = _point_at_bundled_source(agent)
        code, out = _run_hermes(["profile", "update", agent.name, "-y"], INSTALL_TIMEOUT_S)
        if code != 0 or "cancelled" in out.lower():
            return (f"✗ La mise à jour de {agent.label} a échoué (code {code}) :\n{_tail(out)}\n"
                    "   Réessayez /uqac init ; vos conversations et réglages sont intacts.")
        lines = [f"✓ {agent.label} est à la version {agent.version}. Son modèle et ses réglages ont été gardés.",
                 *([switched] if switched else []), _file_into_section(agent)]
    else:
        _step(f"Installation de l'agent {agent.label}, avec le modèle et la clé de cet agent…")
        code, out = _run_hermes(["profile", "install", str(agent.source), "-y"], INSTALL_TIMEOUT_S)
        if code != 0 or "cancelled" in out.lower() or not agent.installed:
            return (f"✗ L'installation de {agent.label} a échoué (code {code}) :\n{_tail(out)}\n"
                    "   Réessayez /uqac init.")
        lines = [f"✓ {agent.label} est installé, version {agent.version}.",
                 *_copy_model_setup(agent), _file_into_section(agent)]
    # The agent cannot work without this plugin: approving the agent approves it in that agent.
    (_n, _v, state), = _plugin_states(agent.home, [PLUGIN_NAME])
    if state != "enabled":
        args = (["-p", agent.name, "plugins", "install", _plugin_sources().get(PLUGIN_NAME, PLUGIN_NAME),
                 "--enable", "--yes-deps"] if state == "missing" else ["-p", agent.name, "plugins", "enable", PLUGIN_NAME])
        _step(f"Ajout du plugin UQAC à {agent.label}…")
        code, out = _run_hermes(args, INSTALL_TIMEOUT_S)
        lines.append(f"✓ {agent.label} : {PLUGIN_NAME} — installé et activé" if code == 0
                     else f"✗ {agent.label} : {PLUGIN_NAME} — échec (code {code}) :\n{_tail(out, 6)}")
    note = _allow_replies(agent.name, agent.home)
    timeout_note = _set_clarify_timeout(agent.name, agent.home)
    shared_note = _share_sourcebook(agent)
    if shared_note:
        lines.append(shared_note)
    lines.extend(_install_skills(agent))
    # Its morning reminder comes with the agent, so a fresh setup stays one form of at most 5 questions.
    if agent.name in [a.name for a in _reminder_agents()] and _reminder_todo(agent):
        lines.append(_install_reminder(agent))
    return "\n".join([*lines, *(n for n in (note, timeout_note) if n)])


# --- Install / turn on a plugin -------------------------------------------------------------------

def _install_plugin(plugin: str, sources: dict[str, str]) -> str:
    """Install or turn on one plugin in every agent that lacks it. Runs only when the user approves it in /uqac init."""
    bundled = {a.name for a in bundled_agents()}
    lines = []
    todo = [(a, st) for a in existing_agents() for (_n, _v, st) in _plugin_states(a.home, [plugin]) if st != "enabled"]
    for count, (agent, state) in enumerate(todo, 1):
        _step(f"{'Installation' if state == 'missing' else 'Activation'} du plugin « {plugin} » dans {agent.label} "
              f"({count} sur {len(todo)})… une installation peut prendre une minute.")
        if state == "missing":
            args = ["-p", agent.name, "plugins", "install", sources.get(plugin, plugin), "--enable", "--yes-deps"]
            verb = "installé et activé"
        else:
            args = ["-p", agent.name, "plugins", "enable", plugin]
            verb = "activé"
        code, out = _run_hermes(args, INSTALL_TIMEOUT_S)
        lines.append(f"✓ {agent.label} : {plugin} — {verb}" if code == 0
                     else f"✗ {agent.label} : {plugin} — échec (code {code}) :\n{_tail(out, 6)}\n   Réessayez /uqac init.")
        if code == 0 and plugin == PLUGIN_NAME and agent.name in bundled:
            note = _allow_replies(agent.name, agent.home)
            if note:
                lines.append(note)
    return "\n".join(lines) or f"{plugin} est déjà activé dans tous les agents."


def _pane_id(plugin_js: Path, fallback: str) -> str:
    """The id a Desktop pane registers under: the ``id`` of the module's default export (``id: 'x'`` or
    ``id: ID`` with ``const ID = 'x'``); the package name when it cannot be read."""
    import re
    try:
        text = plugin_js.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return fallback
    m = re.search(r"(?:export default|var plugin_default =)\s*\{\s*id:\s*(?:['\"]([^'\"]+)['\"]|([A-Za-z_$][\w$]*))", text)
    if not m:
        return fallback
    if m.group(1):
        return m.group(1)
    const = re.search(r"(?:const|let|var)\s+" + re.escape(m.group(2)) + r"\s*=\s*['\"]([^'\"]+)['\"]", text)
    return const.group(1) if const else fallback


def _desktop_halves() -> list[str]:
    """The pane ids of the required plugins that ship a Desktop pane (``plugins/<name>/desktop/plugin.js``; the app
    copies it to ``desktop-plugins/<name>`` only when it starts, so right after an install only the first exists).
    Hermes Desktop keeps each pane's on/off in its own storage, off by default, and lets no plugin change it while
    the app runs: `/uqac init restart` closes the app, turns them on, and starts it again."""
    root = _root_home()
    ids = []
    for name in all_required_plugins():  # this plugin too: its « UQAC » page (desktop/plugin.js)
        source = next((f for f in (root / "plugins" / name / "desktop" / "plugin.js",
                                   root / "desktop-plugins" / name / "plugin.js") if f.is_file()), None)
        if source is not None:
            ids.append(_pane_id(source, name))
    return ids


PANES_DIR = Path(__file__).resolve().parent / "desktop_panes"
_DECISIONS_KEY = b"hermes.desktop.pluginDecisions.v2"


def _desktop_app() -> dict[str, Path | str] | None:
    """Hermes Desktop on this computer (Windows): its executable, its app id and its storage; None elsewhere."""
    if os.name != "nt":
        return None
    script = ("$p = Get-AppxPackage NousResearchInc.HermesAgent | Select-Object -First 1; if ($p) { "
              "$m = [xml](Get-Content (Join-Path $p.InstallLocation 'AppxManifest.xml')); "
              "$p.InstallLocation; $p.PackageFamilyName; @($m.Package.Applications.Application)[0].Id }")
    try:
        out = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", script],
                             capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL).stdout
    except Exception:
        return None
    lines = [ln.strip() for ln in out.splitlines() if ln.strip()]
    if len(lines) < 3:
        return None
    exe = Path(lines[0]) / "app" / "Hermes Agent.exe"
    storages = [Path(os.environ.get("APPDATA", "")) / "Hermes" / "Local Storage" / "leveldb",
                Path(os.environ.get("LOCALAPPDATA", "")) / "Packages" / lines[1] / "LocalCache" / "Roaming"
                / "Hermes" / "Local Storage" / "leveldb"]
    storage = next((d for d in storages if (d / "CURRENT").is_file()), None)
    if not exe.is_file() or storage is None:
        return None
    return {"exe": exe, "app_id": f"{lines[1]}!{lines[2]}", "storage": storage}


def _panes_on(storage: Path) -> set[str]:
    """The panes the app's storage last saved as on: a read-only look at its files (the app keeps them
    locked). A miss only means /uqac init offers the restart again."""
    import json
    import re
    found: dict[str, bool] = {}
    files = sorted([*storage.glob("*.ldb"), *storage.glob("*.log")], key=lambda f: f.stat().st_mtime)
    for f in files:
        try:
            data = f.read_bytes()
        except OSError:
            continue
        for m in re.finditer(re.escape(_DECISIONS_KEY) + rb"[\x00-\x7f]{0,4}?\x01(\{[^\x00-\x1f]*?\})", data):
            try:
                found = json.loads(m.group(1).decode("latin-1"))
            except ValueError:
                continue
    return {k for k, v in found.items() if v is True}


def _panes_off() -> list[str]:
    halves = _desktop_halves()
    if not halves:
        return []
    app = _desktop_app()
    if app is None:
        return []
    on = _panes_on(app["storage"])
    return [n for n in halves if n not in on]


def _restart_desktop() -> str:
    """Start the helper that closes Hermes Desktop, turns on the UQAC plugins' panes, and starts the app again.
    It runs outside the app (a WMI-created process), with the app's own executable as Node."""
    app = _desktop_app()
    if app is None:
        return "✗ Hermes Desktop est introuvable sur cet ordinateur : fermez-le et rouvrez-le vous-même."
    panes = _desktop_halves()
    log_file = _root_home() / "logs" / "uqac-restart.log"
    quote = lambda v: '"' + str(v) + '"'
    # The gateway (Hermes's background service) outlives Hermes Desktop: restart it too, so it loads the new
    # plugin code. The helper runs `hermes gateway restart` with this Python and its module paths (no secrets).
    py_path = os.pathsep.join(p for p in sys.path if p and Path(p).is_dir())
    inner = " ".join([quote(app["exe"]), quote(PANES_DIR / "restart.cjs"), "--storage", quote(app["storage"]),
                      "--app", quote(app["app_id"]), "--log", quote(log_file),
                      "--python", quote(sys.executable), "--pythonpath", quote(py_path), *panes])
    command = f'cmd.exe /d /s /c "set ELECTRON_RUN_AS_NODE=1&& {inner}"'
    script = ("$si = New-CimInstance -ClassName Win32_ProcessStartup -ClientOnly -Property @{ShowWindow=[uint16]0}; "
              "$r = Invoke-CimMethod -ClassName Win32_Process -MethodName Create "
              "-Arguments @{CommandLine=$env:UQAC_RESTART; ProcessStartupInformation=$si}; $r.ReturnValue")
    env = {**os.environ, "UQAC_RESTART": command}
    try:
        out = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", script], env=env,
                             capture_output=True, text=True, timeout=60, stdin=subprocess.DEVNULL)
    except Exception as exc:
        return f"✗ Impossible de redémarrer Hermes Desktop ({exc}) : fermez-le et rouvrez-le vous-même."
    if out.stdout.strip() != "0":
        log.warning("uqac restart: %s %s", out.stdout.strip(), _tail(out.stderr, 4))
        return "✗ Impossible de redémarrer Hermes Desktop : fermez-le et rouvrez-le vous-même."
    names = ", ".join(panes)
    return ("✓ Hermes Desktop se ferme dans environ 5 secondes ; le service d'arrière-plan de Hermes (la "
            "passerelle) redémarre pour charger le nouveau code du plugin ; puis l'application se rouvre"
            + (f", avec {names} dans le volet de gauche." if panes else "."))


def _restart_question() -> str:
    panes = _desktop_halves()
    return ("Redémarrer Hermes Desktop maintenant ? Il charge les nouveaux plugins"
            + (f" et affiche {', '.join(panes)} dans le volet de gauche" if panes else "")
            + ". L'application se ferme et se rouvre en quelques secondes.")


def _uqac_plugin_gaps() -> list[HermesAgent]:
    """The agents in which the UQAC plugin is missing or off."""
    return [a for a in existing_agents()
            if _plugin_states(a.home, [PLUGIN_NAME])[0][2] != "enabled"]


def _ensure_uqac_plugin() -> str:
    """The UQAC plugin is on by default in every agent: install or turn it on wherever it is not, without
    asking (the user chose this plugin by installing it). Empty when it is already on everywhere."""
    if not _uqac_plugin_gaps():
        return ""
    result = _install_plugin(PLUGIN_NAME, _plugin_sources())
    _report(result)
    return result


# --- /uqac init -----------------------------------------------------------------------------------

def _menu_items() -> list[tuple[str, str, str | None]]:
    """The menu, always in the same order so its numbers never change: each bundled agent, then each
    UQAC plugin. (kind, name, what approving it would do — None when there is nothing to do)."""
    items: list[tuple[str, str, str | None]] = [("agent", a.name, _agent_todo(a)) for a in bundled_agents()]
    sources, agents = _plugin_sources(), existing_agents()
    not_yet = [a for a in bundled_agents() if not a.installed]
    for plugin in all_required_plugins():
        if plugin == PLUGIN_NAME:
            continue  # on by default in every agent: _ensure_uqac_plugin turns it on, without a question
        missing, off = [], []
        for agent in agents:
            (_n, _v, state), = _plugin_states(agent.home, [plugin])
            if state == "missing":
                missing.append(agent.name)
            elif state == "disabled":
                off.append(agent.name)
        # A bundled agent not installed yet will lack it too: ask now, so one round covers it.
        missing += [f"{a.name} (une fois installé)" for a in not_yet
                    if plugin in a.required_plugins()]
        parts = []
        if missing:
            parts.append(f"absent dans {', '.join(missing)} : l'installe depuis « {sources.get(plugin, plugin)} », "
                         "avec ses paquets Python")
        if off:
            parts.append(f"désactivé dans {', '.join(off)} : l'active")
        items.append(("plugin", plugin, "; ".join(parts) or None))
    for toolset in all_required_toolsets():
        off = [a.name for a in agents if not _toolset_on(a.home, toolset)]
        off += [f"{a.name} (une fois installé)" for a in not_yet if toolset in a.required_toolsets()]
        what = ("les outils kanban standard de Hermes (tableaux, cartes)" if toolset == "kanban"
                else f"les outils Hermes « {toolset} »")
        items.append(("toolset", toolset, f"désactivé dans {', '.join(off)} : active {what}" if off else None))
    items.append(("setting", ASSIGNEE_ITEM, _assignee_todo()))
    for agent in _reminder_agents():
        # Approving the agent sets up its reminder too: a separate item only when the agent is current.
        if agent.installed and not _agent_todo(agent):
            items.append(("reminder", f"{REMINDER_JOB}-{agent.name}", _reminder_todo(agent)))
    for agent in _backup_agents():
        items.append(("backup", f"skill-backup-{agent.name}", _backup_todo(agent)))
    return items


# --- kanban.default_assignee: with it, Hermes's dispatcher runs every unassigned « ready » card --------------
# The UQAC cards have no assignee on purpose: the current step waits for the user, it is not a job for an agent.

ASSIGNEE_ITEM = "kanban-default-assignee"


def _assignee_set() -> list[tuple[HermesAgent, str]]:
    found = []
    for agent in existing_agents():
        kanban = _read_yaml(agent.home / "config.yaml").get("kanban")
        value = str(kanban.get("default_assignee") or "").strip() if isinstance(kanban, dict) else ""
        if value:
            found.append((agent, value))
    return found


def _assignee_todo() -> str | None:
    found = _assignee_set()
    if not found:
        return None
    where = ", ".join(f"{a.name} (« {v} »)" for a, v in found)
    return (f"kanban.default_assignee est rempli dans {where} : Hermes lancerait tout seul l'étape courante de "
            "chaque projet UQAC ; le vide")


def _clear_assignee() -> str:
    lines = []
    for agent, value in _assignee_set():
        _step(f"Vidage de kanban.default_assignee dans {agent.label}…")
        code, out = _run_hermes(["-p", agent.name, "config", "set", "kanban.default_assignee", ""], CONFIG_TIMEOUT_S)
        lines.append(f"✓ {agent.label} : kanban.default_assignee vidé (était « {value} »)"
                     if code == 0 and agent not in [a for a, _v in _assignee_set()]
                     else f"✗ {agent.label} : kanban.default_assignee non vidé (code {code}) :\n{_tail(out, 4)}\n"
                          "   Réessayez /uqac init.")
    return "\n".join(lines) or "kanban.default_assignee est déjà vide dans tous les agents."


def _status_lines(items: list[tuple[str, str, str | None]]) -> list[str]:
    lines = []
    for number, (kind, name, todo) in enumerate(items, 1):
        if todo:
            lines.append(f"  {number}. ☐ {_KIND[kind]} {name} — {todo}")
        elif kind == "agent":
            agent = next(a for a in bundled_agents() if a.name == name)
            lines.append(f"  {number}. ✓ {_KIND[kind]} {name} — installé, version {agent.version}")
        elif kind == "backup":
            agent = next(a for a in _backup_agents() if f"skill-backup-{a.name}" == name)
            settings = agent.skill_backup() or {}
            lines.append(f"  {number}. ✓ {_KIND[kind]} {name} — activée, {_schedule_label(settings.get('schedule') or '')}, "
                         f"vers {settings.get('repo')}")
        elif kind == "setting":
            lines.append(f"  {number}. ✓ {_KIND[kind]} {name} — vide dans tous les agents")
        elif kind == "reminder":
            lines.append(f"  {number}. ✓ {_KIND[kind]} {name} — activé, {_schedule_label(REMINDER_SCHEDULE)}")
        else:
            lines.append(f"  {number}. ✓ {_KIND[kind]} {name} — activé dans tous les agents")
    return lines


def _menu_text(items: list[tuple[str, str, str | None]]) -> str:
    """The numbered list, for the terminal and for /uqac init <numbers> users."""
    lines = _status_lines(items)
    if not any(todo for _k, _n, todo in items):
        return "Installation UQAC\n" + "\n".join(lines) + "\n\nTout est installé et activé. Rien à approuver."
    return "Installation UQAC — rien n'est installé sans votre accord.\n" + "\n".join(lines)


# Items the user answered « no » to in the current round, per chat (session key). A new /uqac init
# starts a new round. Kept in memory only: after a gateway restart, /uqac init simply asks again.
_SKIPPED: dict[str, set[str]] = {}


def _next_question(session_key: str) -> str:
    """The next item to ask about in this chat (agents first, then plugins), as a question to answer in
    the chat with /uqac init yes or /uqac init no; or the end of the round."""
    items = _menu_items()
    skipped = _SKIPPED.get(session_key, set())
    for kind, name, todo in items:
        if todo and name not in skipped:
            return (f"❓ {_KIND[kind].capitalize()} « {name} » — {todo}.\n"
                    "   Approuver ? Répondez /uqac init oui   ou   /uqac init non")
    if any(todo for _k, _n, todo in items):
        left = ", ".join(n for _k, n, todo in items if todo)
        return (f"Plus de questions. Non installé (vous avez répondu non) : {left}. "
                "Tapez /uqac init pour qu'on vous le redemande.")
    return ("✓ Tout est installé et activé. Tapez /uqac init restart pour redémarrer Hermes Desktop : il charge "
            "les plugins et affiche leurs volets à gauche. Ouvrez ensuite Agents → uqac et tapez /uqac newProject.")


def _current_item(session_key: str) -> tuple[str, str, str] | None:
    skipped = _SKIPPED.get(session_key, set())
    return next(((k, n, t) for k, n, t in _menu_items() if t and n not in skipped), None)


def _approve(kind: str, name: str) -> str:
    if kind == "agent":
        result = _install_agent(next(a for a in bundled_agents() if a.name == name))
    elif kind == "toolset":
        result = _enable_toolset(name)
    elif kind == "setting":
        result = _clear_assignee()
    elif kind == "reminder":
        result = _install_reminder(next(a for a in _reminder_agents() if f"{REMINDER_JOB}-{a.name}" == name))
    elif kind == "backup":
        result = _install_backup(next(a for a in _backup_agents() if f"skill-backup-{a.name}" == name))
    else:
        result = _install_plugin(name, _plugin_sources())
    _report(result)
    return result


def _approve_all() -> list[str]:
    """Agents first, then the plugins, toolsets and skill backups still pending once those agents exist."""
    done = [_approve(k, n) for k, n, todo in _menu_items() if todo and k == "agent"]
    done += [_approve(k, n) for k, n, todo in _menu_items() if todo and k == "plugin"]
    done += [_approve(k, n) for k, n, todo in _menu_items() if todo and k == "toolset"]
    done += [_approve(k, n) for k, n, todo in _menu_items() if todo and k == "setting"]
    done += [_approve(k, n) for k, n, todo in _menu_items() if todo and k == "reminder"]
    done += [_approve(k, n) for k, n, todo in _menu_items() if todo and k == "backup"]
    return done


def _finish(done: list[str], session_key: str = "") -> str:
    ask = ("\n\nUne dernière étape : nommez votre dossier dans le dépôt des skills avec /uqac init dossier <nom> "
           "(par exemple votre identifiant UQAC)." if _folder_needed() else "")
    return "\n".join(done) + ("\n\n" if done else "") + _next_question(session_key) + ask


# --- The agent asks: /uqac init starts a reply in which the agent asks with Hermes's buttons -----

SETUP_TOOL = "uqac_setup"
CLARIFY_MAX = 5  # questions per clarify call: a fixed limit of Hermes (tools/clarify_tool.py)

_AGENT_PROMPT = (
    "/uqac init — UQAC setup. Call the tool `uqac_setup` with {\"action\": \"list\"} (if it is not in your "
    "tool list, call it through `tool_call`) and follow its instructions exactly."
)


def _current_agent_name() -> str:
    home = _current_home().resolve()
    return "default" if home == _root_home().resolve() else home.name


def _agent_may_start_replies(home: Path) -> bool:
    return _replies_allowed(home)  # the same setting: plugins.entries.<plugin>.allow_gateway_injection


def _start_agent_setup(ctx, session_key: str, prompt: str = _AGENT_PROMPT) -> str | None:
    """Start an agent reply in this chat that runs the setup with buttons; None when it could not."""
    inject = getattr(ctx, "inject_message", None)
    if inject is None:
        return None
    try:
        accepted = inject(prompt, role="user", session_key=session_key or None)
    except Exception:
        log.warning("uqac init: could not start the agent reply", exc_info=True)
        return None
    if not accepted:
        return None
    return ("Installation UQAC : l'agent vous pose maintenant une question par élément manquant, avec des "
            "boutons Oui / Non, et installe ce que vous approuvez. Ses questions, vos réponses et les résultats "
            "restent dans cette conversation.")


_VIDEO_PROMPT = (
    "/uqac init video — UQAC phase videos. Ask me with ONE `clarify` call, one question, exactly the choices [\"Oui\", \"Non\"]: "
    "« Installer le moteur des vidéos de présentation (HyperFrames et son navigateur, environ 500 Mo, dans le dossier de "
    "Hermes) ? » If Oui, call the tool `uqac_setup` with {\"action\": \"install\", \"items\": [\"video\"]} (if it is not in your "
    "tool list, call it through `tool_call`) and show its answer as it is. If Non, install nothing. Answer in French."
)


def init_video(answer: str, session_key: str = "", ctx=None) -> str:
    """``/uqac init video``: the optional renderer of the phase videos, never part of the plain /uqac init."""
    from . import phase_video
    if answer.lower() in ("oui", "o", "yes", "y"):
        return phase_video.install_renderer()
    if answer.lower() in ("non", "n", "no"):
        return "Rien n'est installé."
    if phase_video.renderer_ready() or phase_video.missing_programs():
        return phase_video.install_renderer()  # says so, and installs nothing
    if ctx is not None and _agent_may_start_replies(_current_home()) and _start_agent_setup(ctx, session_key, _VIDEO_PROMPT):
        return "Vidéos des phases : l'agent vous demande maintenant votre accord, puis installe le moteur vidéo."
    return ("Vidéos des phases : HyperFrames et son navigateur (environ 500 Mo) seront installés dans le dossier de Hermes.\n"
            "Pour approuver, tapez /uqac init video oui (de une à cinq minutes).")


@reports_errors
def setup_tool(args: dict | None = None, **_: Any) -> str:
    """The ``uqac_setup`` tool. ``list``: the missing items and how to ask about them. ``install``: install
    the items the user answered Yes to. Only items missing right now can be installed."""
    args = args or {}
    action = str(args.get("action") or "list").lower()
    if action == "install" and args.get("items") == ["video"]:  # /uqac init video: not one of the items below
        from . import phase_video
        return phase_video.install_renderer()
    items = _menu_items()
    pending = [(k, n, t) for k, n, t in items if t]
    if action == "list":
        done = _ensure_uqac_plugin()
        if done:
            items = _menu_items()
            pending = [(k, n, t) for k, n, t in items if t]
        head = (f"Done without asking (the UQAC plugin is on by default in every agent):\n{done}\n\n"
                if done else "")
        if not pending:
            if _folder_step():
                return head + "Everything is installed and on." + _folder_step()
            if _panes_off():
                return head + "Everything is installed and on." + _restart_step()
            return head + "Everything is installed and on. Tell the user; there is nothing to ask."
        batches = [pending[i:i + CLARIFY_MAX] for i in range(0, len(pending), CLARIFY_MAX)]
        forms = []
        for number, batch in enumerate(batches, 1):
            rows = "\n".join(f"- item « {n} »: « {_KIND[k].capitalize()} « {n} » — {t}. Approuver ? »" for k, n, t in batch)
            forms.append((f"Form {number} of {len(batches)}:\n" if len(batches) > 1 else "") + rows)
        how = ("ONE `clarify` call" if len(batches) == 1 else
               f"{len(batches)} `clarify` calls, one per form below (clarify takes at most {CLARIFY_MAX} questions)")
        return (head + "Missing UQAC items:\n" + "\n\n".join(forms) + "\n\nInstructions: ask the user with " + how +
                ": one question per item, with the question text as given and exactly the choices "
                "[\"Oui\", \"Non\"]. Then call `uqac_setup` with {\"action\": \"install\", \"items\": [the item "
                "names answered Oui]}. Never include an item the user did not answer Oui to. If every answer is "
                "Non, or the user cancels, install nothing. Speak French to the user. Finally show the user the install results as they are"
                + (", after the lines done without asking." if done else "."))
    if action == "restart":
        return _restart_desktop()
    if action == "backup_folder":
        result = set_backup_folder(str(args.get("name") or ""))
        if result.startswith("✗"):
            return result + _folder_step()
        return result + (_restart_step() if _desktop_app() and not [n for _k, n, t in _menu_items() if t] else "")
    if action == "update":
        result = update_plugin()
        if result.endswith(_UPDATE_RESTART_LINE) and _desktop_app():
            # In a chat: the agent asks with Yes / No buttons, as /uqac init does.
            result = result[: -len(_UPDATE_RESTART_LINE)].rstrip() + "\n\nUpdate finished." + _restart_step()
        return result
    if action != "install":
        return "Unknown action. Use « list », « install », « backup_folder », « restart » or « update »."
    wanted = [str(n) for n in (args.get("items") or [])]
    names = {n for _k, n, _t in pending}
    refused = [n for n in wanted if n not in names]
    if refused:
        return (f"Refused: {', '.join(refused)} — not a missing UQAC item. Missing items: "
                f"{', '.join(sorted(names)) or 'none'}. Nothing was installed.")
    if not wanted:
        return "Nothing to install: no item was approved."
    results = []
    for phase in ("agent", "plugin", "toolset", "setting", "reminder", "backup"):  # agents first, so their plugins and toolsets go into them too
        for kind, name, _t in _menu_items():
            if kind == phase and name in wanted:
                current = next((t for k, n, t in _menu_items() if n == name), None)
                results.append(_approve(kind, name) if current else f"✓ {_KIND[kind]} {name} — déjà fait")
    left = [n for _k, n, t in _menu_items() if t]
    if not left and _folder_step():  # the folder question first; its answer brings the restart question
        return "\n".join(results) + "\n\nEverything is installed and on." + _folder_step()
    tail = ("Everything is installed and on." + (_restart_step() if _desktop_app() else
            " Tell the user to restart Hermes Desktop so the agents load their plugins.")
            if not left else f"Still missing: {', '.join(left)}.")
    return "\n".join(results) + "\n\n" + tail


_RESTART_STEP_TEXT = (
    " Next, after showing the results, ask the user with ONE `clarify` call, one question: « {question} » "
    "with exactly the choices [\"Oui\", \"Non\"]. If Oui, call `uqac_setup` with {{\"action\": \"restart\"}} "
    "and show its answer; if Non, tell the user to type /uqac init restart later."
)


def _restart_step() -> str:
    return _RESTART_STEP_TEXT.format(question=_restart_question())


SETUP_TOOL_SCHEMA = {
    "name": SETUP_TOOL,
    "description": ("UQAC setup, started by /uqac init. action « list »: the missing UQAC agents and plugins, "
                    "with how to ask the user about them. action « install »: install the items the user "
                    "answered Yes to (only missing UQAC items are accepted). action « backup_folder »: save the name the "
                    "user gave for their folder in the skills repository. action « restart »: only after the user "
                    "answered Yes to restarting Hermes Desktop. action « update »: started by /uqac update, updates the "
                    "UQAC plugin from its GitHub repository."),
    "parameters": {
        "type": "object",
        "properties": {
            "action": {"type": "string", "enum": ["list", "install", "backup_folder", "restart", "update"]},
            "items": {"type": "array", "items": {"type": "string"},
                      "description": "For install: the item names the user answered Yes to; « video » alone, only for /uqac init video."},
            "name": {"type": "string",
                     "description": "For backup_folder: the name the user chose for their folder in the skills repository."},
        },
        "required": ["action"],
    },
}


def init(args: str = "", session_key: str = "", ctx=None) -> str:
    """``/uqac init``: the status list and the first question; installs nothing.
    ``/uqac init yes`` / ``/uqac init no``: the answer to the question just asked in this chat.
    ``/uqac init <number or name> ...`` or ``/uqac init all``: approve those items directly."""
    words = [w.strip(",") for w in args.split() if w.strip(",")]
    if words and words[0].lower() == "confirm":  # the older form, /uqac init confirm <name>
        words = words[1:]
    if words and words[0].lower() in ("video", "vidéo"):
        return init_video(" ".join(words[1:2]), session_key, ctx)
    items = _menu_items()
    if words and words[0].lower() == "allow":  # the older form: the permission is now given by /uqac init
        words = []
    if [w.lower() for w in words] in (["restart"], ["redemarrer"], ["redémarrer"]):
        return _restart_desktop()
    if words and words[0].lower() in ("folder", "dossier"):
        return set_backup_folder(" ".join(words[1:]))
    if words and words[0].lower() in ("text", "texte"):
        words = []
        ctx = None  # typed questions instead of the agent's buttons
    if not words:
        _SKIPPED[session_key] = set()  # a new round: ask about everything again
        if ctx is not None and (any(todo for _k, _n, todo in items) or _uqac_plugin_gaps() or _panes_off()):
            if not _agent_may_start_replies(_current_home()):
                # Typing /uqac init is the user's request for this reply: record the permission Hermes needs
                # for it (plugins.entries.<plugin>.allow_gateway_injection) in this agent's config.
                name = _current_agent_name()
                path = f"plugins.entries.{PLUGIN_NAME}.allow_gateway_injection"
                code, out = _run_hermes(["-p", name, "config", "set", path, "true"], CONFIG_TIMEOUT_S)
                if code != 0:
                    log.warning("uqac init: could not allow agent replies: %s", _tail(out, 4))
            reply = _start_agent_setup(ctx, session_key)
            if reply is not None:
                return reply
        done = _ensure_uqac_plugin()
        return ((f"{done}\n\n" if done else "") + "Installation UQAC — rien d'autre n'est installé sans votre « oui ».\n"
                + "\n".join(_status_lines(_menu_items())) + "\n\n" + _next_question(session_key))
    answer = words[0].lower()
    if len(words) == 1 and answer in ("yes", "y", "oui", "o", "no", "n", "non"):
        current = _current_item(session_key)
        if current is None:
            return _next_question(session_key)
        kind, name, _todo = current
        if answer.startswith(("y", "o")):
            return _finish([_approve(kind, name)], session_key)
        _SKIPPED.setdefault(session_key, set()).add(name)
        return _finish([f"– {_KIND[kind]} « {name} » : non installé."], session_key)
    if [w.lower() for w in words] in (["all"], ["tout"]):
        done = _ensure_uqac_plugin()
        return _finish(([done] if done else []) + _approve_all(), session_key)
    chosen: list[int] = []
    for word in words:
        if word.isdigit() and 1 <= int(word) <= len(items):
            index = int(word) - 1
        else:
            index = next((i for i, (_k, name, _t) in enumerate(items) if name == word), -1)
        if index < 0:
            return (f"« {word} » n'est pas un choix de /uqac init. Tapez /uqac init pour commencer, puis répondez "
                    "/uqac init oui ou /uqac init non.")
        if index not in chosen:
            chosen.append(index)
    done = []
    for index in sorted(chosen):  # numbers are in a safe order: agents before plugins
        kind, name, _todo = items[index]
        # Re-read by name: an earlier approval may have changed it (an agent sets up its reminder too).
        current = next((todo for _k, n, todo in _menu_items() if n == name), None)
        done.append(_approve(kind, name) if current else f"✓ {_KIND[kind]} {name} — rien à faire")
    return _finish(done, session_key)


def _interactive_init() -> None:
    """``hermes uqac init`` in a terminal: ask yes/no for each item."""
    done = _ensure_uqac_plugin()
    if done:
        print(done + "\n")
    print(_menu_text(_menu_items()))
    for phase in ("agent", "plugin", "toolset", "setting", "reminder", "backup"):  # agents first: the rest needs them
        for number, (kind, name, todo) in enumerate(_menu_items(), 1):
            if kind != phase or not todo:
                continue
            try:
                answer = input(f"\n{number}. {_KIND[kind]} {name} — {todo}\nApprouver ? [o/N] ").strip().lower()
            except EOFError:
                answer = ""
            print(_approve(kind, name) if answer in ("y", "yes", "o", "oui") else "Ignoré.")
    if not any(t for _k, _n, t in _menu_items()) and _panes_off():
        try:
            answer = input("\n" + _restart_question() + " [o/N] ").strip().lower()
        except EOFError:
            answer = ""
        if answer in ("y", "yes", "o", "oui"):
            print(_restart_desktop())
            return
    print("\n" + _next_question("terminal"))


def status() -> str:
    """Every agent of this Hermes: version for bundled ones, and the state of each UQAC plugin."""
    bundled = {a.name: a for a in bundled_agents()}
    plugins = all_required_plugins()
    blocks = []
    for name in bundled:
        if not bundled[name].installed:
            blocks.append(f"« {name} » : non installé. Tapez /uqac init.")
    for agent in existing_agents():
        head = (f"{agent.label}, version {bundled[agent.name].version}" if agent.name in bundled
                else agent.label)
        rows = [f"  {n:<24} {_STATE.get(state, state):<10} {ver}" for n, ver, state in _plugin_states(agent.home, plugins)]
        blocks.append("\n".join([head, *rows]))
    return "\n\n".join(blocks)


# --- /uqac update: the UQAC plugin, from its GitHub repository ------------------------------------

_UPDATE_RESTART_LINE = ("Redémarrez Hermes Desktop et son service d'arrière-plan pour charger la nouvelle version "
                        "(/uqac init restart ; dans un terminal : hermes gateway restart).")

_UPDATE_PROMPT = (
    "/uqac update — UQAC plugin update. Call the tool `uqac_setup` with {\"action\": \"update\"} (if it is not in "
    "your tool list, call it through `tool_call`), show its results and follow its instructions exactly."
)


def _update_check(agent: HermesAgent) -> dict[str, Any] | None:
    """This plugin's entry in `hermes plugins check-updates --json` for *agent*; None when it could not tell."""
    code, out = _run_hermes(["-p", agent.name, "plugins", "check-updates", "--json"], CONFIG_TIMEOUT_S)
    start = out.find("[")
    if code != 0 or start < 0:
        log.warning("uqac update: check failed for %s: %s", agent.name, _tail(out, 4))
        return None
    try:
        entries = json.JSONDecoder().raw_decode(out[start:])[0]
    except ValueError:
        return None
    return next((e for e in entries if isinstance(e, dict) and e.get("name") == PLUGIN_NAME), None)


def update_plugin() -> str:
    """Update this plugin from its repository in every agent that has it. Runs when the user types
    /uqac update. Agents, their chats and settings are not touched: /uqac init updates the uqac agent."""
    agents = [a for a in existing_agents() if _plugin_states(a.home, [PLUGIN_NAME])[0][2] != "missing"]
    if not agents:
        return f"✗ Aucun agent n'a le plugin {PLUGIN_NAME}. Installez-le d'abord, puis tapez /uqac init."
    lines, updated = [], False
    for agent in agents:
        _step(f"Recherche d'une nouvelle version du plugin UQAC sur GitHub pour {agent.label}…")
        entry = _update_check(agent)
        if entry is None:
            lines.append(f"✗ {agent.label} : impossible de vérifier les mises à jour. Vérifiez la connexion Internet, "
                         "puis réessayez /uqac update.")
            continue
        current, latest = str(entry.get("current") or "")[:7], str(entry.get("latest") or "")[:7]
        if not entry.get("update_available"):
            lines.append(f"✓ {agent.label} : déjà à jour ({current or 'version actuelle'}).")
            continue
        _step(f"Mise à jour du plugin UQAC dans {agent.label} ({current} → {latest})…")
        code, out = _run_hermes(["-p", agent.name, "plugins", "update", PLUGIN_NAME], INSTALL_TIMEOUT_S)  # --yes is refused with a name
        if code != 0:
            lines.append(f"✗ {agent.label} : échec de la mise à jour (code {code}) :\n{_tail(out, 6)}\n"
                         f"  Si l'analyse de sécurité demande une confirmation, lancez dans un terminal : "
                         f"hermes -p {agent.name} plugins update {PLUGIN_NAME}")
            continue
        (_n, version, _s), = _plugin_states(agent.home, [PLUGIN_NAME])
        lines.append(f"✓ {agent.label} : mis à jour {current} → {latest} (version {version or '?'}).")
        updated = True
        _report(lines[-1])
    # The agents ship inside the plugin: bring them up to the version just downloaded. A new process runs
    # it, so the new plugin code and files are the ones used.
    _step("Mise à jour des agents UQAC à la version fournie avec le plugin…")
    code, out = _run_hermes(["-p", agents[0].name, "uqac", "update-agents"], INSTALL_TIMEOUT_S)
    kept = [ln for ln in out.splitlines() if ln[:1] in ("✓", "✗", "–", "⚠") or ln.startswith(("Tous les agents", "Every"))]
    lines.extend(kept if code == 0 and kept else
                 [f"✗ Impossible de mettre à jour les agents UQAC (code {code}) :\n{_tail(out, 6)}\n   Tapez /uqac init."] if code != 0 else [])
    if updated:
        lines.append("\n" + _UPDATE_RESTART_LINE)
    return "\n".join(lines)


# --- Automatic agent update -------------------------------------------------------------------------

AGENT_UPDATE_TASK = "agent-update"  # idle task: the gateway runs it at most once an hour
_UPDATE_LOCK = "uqac-agent-update.lock"
_UPDATE_LOCK_STALE_S = 30 * 60


def _version_key(version: str) -> tuple[int, ...]:
    return tuple(int(n) for n in re.findall(r"\d+", str(version or "")))


def _agent_behind(agent: Agent) -> bool:
    """Installed, and older than the version shipped in this copy of the plugin. Never true for a newer
    agent: an older copy of the plugin (in another agent) must not take it back."""
    bundled = str(_read_yaml(agent.source / "distribution.yaml").get("version") or "")
    return agent.installed and bool(bundled) and _version_key(agent.version) < _version_key(bundled)


@contextmanager
def _update_lock() -> Iterator[bool]:
    """One agent update at a time on this computer: every agent's copy of the plugin runs the task."""
    path = _root_home() / _UPDATE_LOCK
    try:
        if path.exists() and time.time() - path.stat().st_mtime > _UPDATE_LOCK_STALE_S:
            path.unlink()
        fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except OSError:
        yield False
        return
    try:
        os.close(fd)
        yield True
    finally:
        try:
            path.unlink()
        except OSError:
            pass


def update_agents() -> str:
    """Bring every installed bundled agent up to the version shipped in this plugin, keeping its model,
    chats and settings. Never installs an agent that is not there, never goes back to an older version."""
    behind = [a for a in bundled_agents() if _agent_behind(a)]
    if not behind:
        return "Tous les agents UQAC sont à jour."
    with _update_lock() as locked:
        if not locked:
            return "– Une autre mise à jour des agents UQAC est en cours."
        return "\n".join(_install_agent(a) for a in bundled_agents() if _agent_behind(a))


def agent_update_task(_run: Any = None) -> str:
    """The idle task: after Hermes updated this plugin (plugin auto-update), update the agents too."""
    return update_agents()


def update(ctx=None, session_key: str = "") -> str:
    """``/uqac update``: in a chat, an agent reply runs the update (it can take longer than a command may);
    in a terminal, it runs here."""
    if ctx is not None and getattr(ctx, "inject_message", None) is not None:
        if not _agent_may_start_replies(_current_home()):
            # Typing /uqac update is the user's request for this reply (the same permission as /uqac init).
            path = f"plugins.entries.{PLUGIN_NAME}.allow_gateway_injection"
            code, out = _run_hermes(["-p", _current_agent_name(), "config", "set", path, "true"], CONFIG_TIMEOUT_S)
            if code != 0:
                log.warning("uqac update: could not allow agent replies: %s", _tail(out, 4))
        try:
            if ctx.inject_message(_UPDATE_PROMPT, role="user", session_key=session_key or None):
                return "Mise à jour UQAC : l'agent vérifie GitHub et met à jour le plugin UQAC dans chaque agent qui l'a."
        except Exception as exc:
            warn("L'agent n'a pas pu lancer la mise à jour : elle s'est faite directement", exc)
    return update_plugin()


# --- /uqac newProject: a UQAC project folder, registered in Hermes projects -----------------------------

PROJECT_TOOL = "uqac_project"
USER_REF = "userreference"  # in each phase folder: the questions asked to the user and their answers
USER_FILES = "userfileinput"  # in each phase folder: the files the user selected or attached for that phase
PHASE_FOLDERS = ("1-fiche-initiative", "2-dossier-opportunite", "3-dossier-affaires",
                 "4-planification", "5-realisation", "6-cloture")
_BAD_NAME_CHARS = '<>:"/\\|?*'
# The two questions /uqac newProject asks before the project exists; uqac_project records them in the log.
ASK_NAME = "Quel est le nom du projet ?"
ASK_PARENT = "Dans quel dossier faut-il créer le projet (chemin complet) ?"

_RESUME_PROMPT = (
    "/uqac resume — Reprendre un projet UQAC là où je l'ai laissé. Appelle `uqac_project` avec "
    "{\"action\": \"list_projects\"} (s'il n'est pas dans ta liste d'outils, appelle-le par `tool_call`). Demande-moi "
    "avec `clarify` lequel reprendre : un choix par projet, les plus récents d'abord (au plus 3), puis « Parcourir… "
    "(un dossier) » ; sur « Parcourir… », ouvre la boîte de dialogue avec {\"action\": \"pick_folder\"}. Un seul "
    "projet : reprends-le sans demander. Puis appelle {\"action\": \"resume\", \"project\": <dossier du projet>} et "
    "suis la section « Reprendre un projet » de tes instructions : le tableau kanban de la phase dit à quelle étape "
    "reprendre ; demande-moi si on reprend à l'étape courante ou à une étape précédente."
)

_NEW_PROJECT_PROMPT = (
    f"/uqac newProject — Nouveau projet UQAC. Demande-moi d'abord « {ASK_NAME} ». Pose ensuite « {ASK_PARENT} » "
    "avec `clarify`, choix exactement [« Parcourir… », « Taper le chemin »] : sur « Parcourir… », ouvre la boîte "
    "de dialogue de choix de dossier, outil `uqac_project` avec {\"action\": \"pick_folder\"} ; sur « Taper le "
    "chemin », demande-moi le chemin complet ; si l'outil répond par ✗, repose la question avec ses deux boutons. "
    "Appelle ensuite l'outil "
    "`uqac_project` avec {\"action\": \"create\", \"name\": …, \"parent\": …} (s'il n'est pas dans ta liste "
    "d'outils, appelle-le par `tool_call`) : il enregistre ces deux questions dans le thème 1-Projet des questions "
    "et réponses. Puis suis le skill `fiche-initiative` : sa première question me demande mes documents de "
    "référence (fichiers ou dossiers, copiés dans le projet), avant toute autre question ; enregistre chaque question suivante et ma réponse dans "
    "le fichier de son thème, et la fiche dans le dossier 1-fiche-initiative du projet."
)


PICK_PATH_SCRIPT = Path(__file__).resolve().parent / "scripts" / "pick-path.ps1"
PICK_PATH_TIMEOUT_S = 300  # under Hermes's 420 s tool limit; the dialog closes after this
_PICK_WORDS = ("folder", "file")


def pick_path(kind: str = "folder", title: str = "", start: str = "") -> str:
    """Open the system dialog on this computer to choose a folder (*kind* « folder ») or a file (« file ») and
    return its full path. Returns a line starting with ✗ when the user cancels or no dialog can be shown."""
    word = kind = kind if kind in _PICK_WORDS else "folder"
    title = title.strip() or ("Dans quel dossier faut-il créer le projet ?" if kind == "folder" else "Choisir un fichier")
    start = os.path.expandvars(start.strip().strip('"'))
    typed = f"ask the user to type the {word}'s full path"
    if sys.platform == "win32":
        cmd = ["powershell.exe", "-NoProfile", "-NonInteractive", "-STA", "-ExecutionPolicy", "Bypass",
               "-File", str(PICK_PATH_SCRIPT), "-Mode", kind, "-Title", title] + (["-Start", start] if start else [])
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    elif sys.platform == "darwin":
        where = f" default location (POSIX file {json.dumps(start)})" if start and Path(start).is_dir() else ""
        script = f"POSIX path of (choose {word} with prompt {json.dumps(title)}{where})"
        cmd, flags = ["osascript", "-e", script], 0
    else:
        return f"✗ No {word} dialog on this computer: {typed}."
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                              timeout=PICK_PATH_TIMEOUT_S, stdin=subprocess.DEVNULL, creationflags=flags)
    except subprocess.TimeoutExpired:
        return f"✗ No {word} chosen: the dialog closed after 5 minutes. Ask the user again."
    except OSError as exc:
        return f"✗ Could not open the {word} dialog ({exc}): {typed}."
    path = proc.stdout.strip()
    cancelled = not path and (proc.returncode == 0 or "-128" in proc.stderr)  # -128: macOS « User canceled »
    if cancelled:
        return (f"✗ The user closed the {word} dialog without choosing a {word}. "
                f"Ask whether to open it again or to type the path.")
    if proc.returncode != 0 or not path:
        log.warning("uqac: %s dialog failed: %s", word, _tail(proc.stderr, 6))
        return f"✗ Could not open the {word} dialog: {typed}."
    if kind == "folder" and len(path) > 3:
        path = path.rstrip("\\/")
    return f"✓ {word.capitalize()} chosen: {path}"


FOLDER_COPY_MAX_FILES = 2000
FOLDER_COPY_MAX_BYTES = 1024 ** 3  # 1 GB: a folder of documents, not a disk


def _given_path(text: Any) -> Path:
    """A path the user or the agent gave: quotes removed, « ~ » and %VARIABLES% read, unless that very name exists
    (a folder can be called « Budget %TEMP% »)."""
    raw = str(text or "").strip().strip('"')
    path = Path(raw).expanduser()
    return path if os.path.lexists(path) else Path(os.path.expandvars(raw)).expanduser()


def _free_target(folder: Path, name: str, is_dir: bool) -> Path:
    """folder/name, or « name (2) », « name (3) »… when taken: nothing is ever overwritten."""
    target, stem, suffix = folder / name, (name if is_dir else Path(name).stem), ("" if is_dir else Path(name).suffix)
    n = 2
    while target.exists():
        target = folder / f"{stem} ({n}){suffix}"
        n += 1
    return target


def save_file(root: Path, phase: int, source: str) -> str:
    """Copy a file or a folder the user gave (chosen in the dialog or attached in the chat) into the phase's
    ``userfileinput/`` folder of the project at *root*. Never overwrites: a taken name gets « (2) », « (3) »…"""
    if not str(source or "").strip().strip('"').strip():  # an empty path would be the current folder
        return "✗ No file or folder given: « path » is empty. Give the full path of what the user chose or attached."
    src = _given_path(source)
    if not src.is_absolute():
        src = Path.cwd() / src
    folder = root / PHASE_FOLDERS[phase - 1] / USER_FILES
    if src.is_dir():
        return _save_folder(root, folder, src)
    if not src.is_file():
        return f"✗ No file or folder « {src} ». Give the full path of what the user chose or attached."
    same = folder / src.name
    if same.is_file() and same.read_bytes() == src.read_bytes():
        return f"✓ Already in the project: {same}"
    target = _free_target(folder, src.name, is_dir=False)
    try:
        folder.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, target)
    except OSError as exc:
        return f"✗ Could not copy « {src} » into the project: {exc}"
    return f"✓ Saved in the project: {target} (copy of {src}). Read this copy."


def _save_folder(root: Path, folder: Path, src: Path) -> str:
    """Copy the folder *src* with everything in it into *folder* (the phase's userfileinput/)."""
    src_r, root_r = src.resolve(), root.resolve()
    if src_r == root_r or src_r in root_r.parents or root_r in src_r.parents:
        return (f"✗ « {src} » contains the project, or is inside it: choose the folder of the documents "
                "themselves.")
    count = size = 0
    for p in src_r.rglob("*"):
        if p.is_file():
            count += 1
            size += p.stat().st_size
            if count > FOLDER_COPY_MAX_FILES or size > FOLDER_COPY_MAX_BYTES:
                return (f"✗ « {src} » is too big to copy (over {FOLDER_COPY_MAX_FILES} files or 1 GB). "
                        "Choose a smaller folder, or the files themselves.")
    target = _free_target(folder, src_r.name or "dossier", is_dir=True)
    try:
        folder.mkdir(parents=True, exist_ok=True)
        shutil.copytree(src_r, target)
    except (OSError, shutil.Error) as exc:
        return f"✗ Could not copy the folder « {src} » into the project: {exc}"
    return (f"✓ Folder saved in the project: {target} ({count} file{'s' if count != 1 else ''}, copy of {src}). "
            "Read the documents in this copy.")


def _folder_name(name: str) -> str:
    """The project's folder name: its name without characters Windows refuses, and without end dots or spaces."""
    cleaned = "".join("-" if c in _BAD_NAME_CHARS or ord(c) < 32 else c for c in name)
    return " ".join(cleaned.split()).strip(" .")


def _agents_md(name: str) -> str:
    today = datetime.now().strftime("%Y-%m-%d")
    phases = "\n".join(f"- `{f}/` (questions et réponses : `{f}/{USER_REF}/` ; fichiers fournis par l'usager : "
                       f"`{f}/{USER_FILES}/`)" for f in PHASE_FOLDERS)
    return (f"# {name}\n\nType : UQAC\nPhase courante : 1 · {_phase_name(1)}\nTableau kanban : {_board_slug_for(name, 1)}\n"
            f"Créé le : {today}\n\n"
            "## Dossiers\n\n- `0Commun/correspondance/` : correspondance du projet\n"
            f"{phases}\n\nChaque livrable est enregistré dans le dossier de sa phase, en nouvelle version (V1, V2…), "
            f"et les questions posées à l'usager avec ses réponses dans `{USER_REF}/`, un fichier par thème "
            "(`<AAAAMMJJ>_<Phase>_Questions-Reponses_<Thème>.md`).\n")


def _qa_log_name(phase_code: str = "FI", theme: str = "1-Projet") -> str:
    """One questions-and-answers file per phase and theme: <yyyymmdd>_<phase>_Questions-Reponses_<theme>.md."""
    return f"{datetime.now():%Y%m%d}_{phase_code}_Questions-Reponses_{theme}.md"


def _first_qa_log(name: str, parent: str) -> str:
    """The start of the fiche d'initiative's « 1-Projet » questions-and-answers file: the questions asked
    before the project existed, with the user's answers. The agent adds the next one (idea or existing
    fiche) to it, and the other themes to their own files."""
    def entry(num: int, question: str, answer: str) -> str:
        return f"### Q{num} — {question}\n- Recommandation : aucune\n- Réponse : {answer}\n"
    return (f"# Fiche d'initiative : questions et réponses — 1-Projet\n\nProjet : {name}\n\n"
            f"## Démarrage ({datetime.now():%d/%m/%Y})\n\n"
            + entry(1, ASK_NAME, name) + "\n" + entry(2, ASK_PARENT, parent))


def _board_name_taken(name: str, root: Path) -> str:
    """What already uses the kanban boards that a project called *name* would get, or "". Two projects on the same
    boards would share their steps, and deleting one would delete the other's boards."""
    slug = _slug(name)
    for other in _other_uqac_roots(root):
        if Path(other).is_dir() and _slug(_project_name(Path(other))) == slug:
            return f"the project « {_project_name(Path(other))} » ({other})"
    boards = _root_home() / "kanban" / "boards"
    left = next((b for b in (f"{slug}-{phase}" for phase in PHASE_FOLDERS) if (boards / b).is_dir()), "")
    return f"the existing board « {left} »" if left else ""


def create_project(name: str, parent: str) -> str:
    """Create <parent>/<name>/ with AGENTS.md (« Type : UQAC »), 0Commun/correspondance and one folder per
    phase, then register it in this agent's Hermes projects. Returns what was done, or why nothing was."""
    name = " ".join(str(name or "").split())
    folder = _folder_name(name)
    if not folder:
        return "Nothing created: give the project a name."
    raw = str(parent or "").strip().strip('"')
    if not raw:
        return "Nothing created: give the full path of the folder in which to create the project."
    base = _given_path(raw)
    if not base.is_absolute():
        return f"Nothing created: « {raw} » is not a full path (for example C:\\Users\\me\\Documents\\UQAC-Projets)."
    if not base.is_dir():
        return f"Nothing created: the folder « {base} » does not exist. Give an existing folder."
    root = base / folder
    if root.exists():
        return f"Nothing created: « {root} » already exists. Choose another name or folder."
    taken = _board_name_taken(name, root)
    if taken:
        return (f"Nothing created: « {name} » would share its kanban boards with {taken}. Choose a name that differs "
                f"in its first {SLUG_MAX} characters (accents and capitals do not count).")
    try:
        (root / "0Commun" / "correspondance").mkdir(parents=True)
        for phase in PHASE_FOLDERS:
            (root / phase / USER_REF).mkdir(parents=True)
            (root / phase / USER_FILES).mkdir(parents=True)
        (root / "AGENTS.md").write_text(_agents_md(name), encoding="utf-8")
        qa_log = root / PHASE_FOLDERS[0] / USER_REF / _qa_log_name()
        qa_log.write_text(_first_qa_log(name, raw), encoding="utf-8")
    except OSError as exc:
        return f"✗ Could not create « {root} »: {exc}"
    lines = [f"✓ Project folder created: {root}",
             f"  AGENTS.md (Type : UQAC), 0Commun/correspondance/, {', '.join(PHASE_FOLDERS)} (each with {USER_REF}/ and {USER_FILES}/)",
             f"✓ Questions and answers started, theme 1-Projet (project name and folder): {qa_log}. "
             "Save every later question and the user's answer in the file of its theme, in that folder."]
    try:
        from hermes_cli import projects_db as pdb
        with pdb.connect_closing() as conn:
            pid = pdb.create_project(conn, name=name, primary_path=str(root),
                                     description="Projet UQAC (processus LGGRI)")
        lines.append(f"✓ Registered in Hermes projects as « {name} » ({pid}).")
    except Exception as exc:  # the folder is usable without it: report, never undo the folder
        lines.append(f"✗ Not registered in Hermes projects ({exc}); add the folder there by hand.")
    # Its first card, « initialisation », stays the current step: the agent closes it, with its spoken summary,
    # once the reference documents are in (fiche-initiative skill, 1a).
    lines.append(create_phase_board(root, 1))
    lines.append(f"Save the fiche d'initiative in {root / PHASE_FOLDERS[0]}.")
    return "\n".join(lines)


# --- Delete a project: everything Hermes keeps about it -------------------------------------------
# Used by the UQAC Projets page (« Supprimer »), never by the agent. A project lives in four places: its
# kanban boards (shared by every agent), its entry in the projects of each agent that registered it, the
# chats about it in each agent, and its folder.

def _norm(path: str | Path) -> str:
    return os.path.normcase(os.path.normpath(str(path)))


def _read_db(db: Path, sql: str, params: tuple = ()) -> list[tuple]:
    """Rows of a read-only query on a Hermes SQLite file; [] when it is missing or unreadable."""
    if not db.is_file():
        return []
    import sqlite3
    try:
        conn = sqlite3.connect(f"{db.resolve().as_uri()}?mode=ro", uri=True, timeout=5)
        try:
            return conn.execute(sql, params).fetchall()
        finally:
            conn.close()
    except sqlite3.Error as exc:
        if "no such table" not in str(exc):  # an older Hermes: it has no such data
            warn(f"Base de données de Hermes illisible : {db}", exc)
        return []


def _project_paths(db: Path) -> list[tuple[str, str, set[str]]]:
    """(id, name, normalized folders) of every project in one agent's projects.db."""
    folders: dict[str, set[str]] = {}
    for pid, path in _read_db(db, "SELECT project_id, path FROM project_folders"):
        folders.setdefault(pid, set()).add(_norm(path))
    out = []
    for pid, name, primary in _read_db(db, "SELECT id, name, primary_path FROM projects"):
        paths = folders.get(pid, set()) | ({_norm(primary)} if primary else set())
        out.append((pid, name, paths))
    return out


def _project_entries(root: Path) -> list[tuple[HermesAgent, str]]:
    """(agent, project id) of each Hermes project entry that points at *root*, in every agent."""
    key = _norm(root)
    return [(agent, pid) for agent in existing_agents()
            for pid, _name, paths in _project_paths(agent.home / "projects.db") if key in paths]


def _entry_agents(agent: HermesAgent, pid: str) -> list[str]:
    """The agents that have the project entry *pid* of *agent*'s projects.db, when Hermes keeps one list for all of
    them (1.1: only an agent that has the project can read or delete it); [] before, one list per agent."""
    from hermes_cli import projects_db as pdb
    if not hasattr(pdb, "shared_projects_root"):
        return []
    return [name for (name,) in _read_db(agent.home / "projects.db",
                                         "SELECT profile FROM project_agents WHERE project_id = ?", (pid,))]


def _other_uqac_roots(root: Path) -> list[str]:
    """The folders of every other UQAC project known to any agent (to keep the chats they share)."""
    key, roots = _norm(root), set()
    for agent in existing_agents():
        for _pid, _name, paths in _project_paths(agent.home / "projects.db"):
            roots |= {p for p in paths if p != key and _uqac_root(p) is not None}
    return sorted(roots)


def _plain_path(text: str) -> str:
    """*text* in lower case with one « / » for each run of slashes: a path reads the same as written by the user,
    with forward slashes, or escaped once or more in the JSON of a tool call."""
    return re.sub(r"[\\/]+", "/", text.lower())


def _message_forms(text: str) -> list[str]:
    """*text* as is and with its JSON escapes read (« \\u00c9 » is « É »), both ready for ``_mentions``."""
    # three backslashes or more: a folder separator stands before the escaped letter
    decoded = re.sub(r"(\\+)u([0-9a-fA-F]{4})",
                     lambda m: ("/" if len(m.group(1)) > 2 else "") + chr(int(m.group(2), 16)), text)
    return [_plain_path(t) for t in dict.fromkeys((text, decoded))]


def _mentions(text: str, needle: str, loose: bool = False) -> bool:
    """True when *text* names this folder path itself, not a longer one (« Alpha » is not « Alpha 2 »). « Alpha et »
    could be either; it counts only when *loose*."""
    for match in re.finditer(re.escape(needle), text):
        rest = text[match.end():match.end() + 2]
        if not rest or not (rest[0].isalnum() or rest[0] in "-_"
                            or (not loose and rest[0] == " " and rest[1:2].isalnum())):
            return True
    return False


def _names_other(text: str, mine: str, others: list[str]) -> bool:
    """True when *text* may name another project: in doubt the chat is kept. This project's own path does not
    count (« Alpha 2 » is not a chat about « Alpha »)."""
    own = [o for o in others if mine.startswith(o + " ")]
    return any(_mentions(text.replace(mine, "") if o in own else text, o, loose=True) for o in others)


def _project_chats(root: Path) -> list[tuple[HermesAgent, str, str, int]]:
    """(agent, session id, title, messages) of each chat that mentions *root* and no other UQAC project."""
    mine, others = _plain_path(str(root)), [_plain_path(r) for r in _other_uqac_roots(root)]
    # SQLite knows the capitals of ASCII letters only: it narrows the search, the comparison is made here.
    like = "%" + re.sub(r"[^a-z0-9 .-]+", "%", mine) + "%"
    found = []
    for agent in existing_agents():
        db = agent.home / "state.db"
        texts: dict[str, list[str]] = {}
        for sid, text in _read_db(db, "SELECT session_id, coalesce(content, '') || ' ' || coalesce(tool_calls, '') "
                                      "FROM messages WHERE session_id IN (SELECT session_id FROM messages WHERE "
                                      "coalesce(content, '') || ' ' || coalesce(tool_calls, '') LIKE ?)", (like,)):
            texts.setdefault(sid, []).extend(_message_forms(text))
        for sid, msgs in texts.items():
            if not any(_mentions(t, mine) for t in msgs) or any(_names_other(t, mine, others) for t in msgs):
                continue
            row = _read_db(db, "SELECT coalesce(display_name, ''), message_count FROM sessions WHERE id = ?", (sid,))
            title, count = row[0] if row else ("", 0)
            found.append((agent, sid, title or "", int(count or 0)))
    return found


def _project_boards(root: Path) -> list[str]:
    """The kanban boards of the project that exist: its phases' and its execution tasks'."""
    name = _project_name(root)
    boards = _root_home() / "kanban" / "boards"
    return [s for s in (*(_board_slug_for(name, n) for n in range(1, len(PHASE_FOLDERS) + 1)), _tasks_slug(root))
            if (boards / s).is_dir()]


def _safe_to_remove(root: Path) -> bool:
    """A UQAC project folder that is not a drive, a home folder or the Hermes folder."""
    try:
        resolved = root.resolve()
    except OSError:
        return False
    protected = {_norm(Path.home()), _norm(_root_home()), _norm(resolved.anchor)}
    return (_uqac_root(str(resolved)) is not None and len(resolved.parts) >= 3
            and _norm(resolved) not in protected)


def delete_plan(root: Path) -> dict[str, Any]:
    """What deleting the project at *root* removes, for the page's confirmation."""
    files = sum(1 for p in root.rglob("*") if p.is_file()) if root.is_dir() else 0
    return {
        "name": _project_name(root),
        "folder": str(root),
        "files": files,
        "folder_deletable": _safe_to_remove(root),
        "boards": _project_boards(root),
        "entries": [{"agent": ", ".join(_entry_agents(a, pid)) or a.name, "id": pid} for a, pid in _project_entries(root)],
        "chats": [{"agent": a.name, "id": sid, "title": title, "messages": n}
                  for a, sid, title, n in _project_chats(root)],
    }


def delete_project(root: Path) -> list[str]:
    """Remove everything Hermes keeps about the UQAC project at *root*: its kanban boards, its entry in each
    agent's projects, the chats about it only, then its folder. Returns one line per thing removed or not."""
    if _uqac_root(str(root)) is None:
        return [f"✗ « {root} » n'est pas un dossier de projet UQAC (son AGENTS.md n'a pas « Type : UQAC »)."]
    lines: list[str] = []
    for slug in _project_boards(root):
        code, out = _run_hermes(["kanban", "boards", "rm", "--delete", slug], CONFIG_TIMEOUT_S)
        lines.append(f"✓ Tableau kanban « {slug} » supprimé." if code == 0
                     else f"✗ Tableau kanban « {slug} » non supprimé (code {code}) : {_tail(out, 2)}")
    for agent, sid, title, _n in _project_chats(root):
        code, out = _run_hermes(["-p", agent.name, "sessions", "delete", "--yes", sid], CONFIG_TIMEOUT_S)
        label = f"« {title} »" if title else sid[:24]
        lines.append(f"✓ Conversation {label} supprimée ({agent.name})." if code == 0
                     else f"✗ Conversation {label} non supprimée ({agent.name}, code {code}) : {_tail(out, 2)}")
    for agent, pid in _project_entries(root):  # after the chats: deleting a chat can rewrite the projects
        try:
            from hermes_cli import projects_db as pdb
            with pdb.connect_closing(db_path=agent.home / "projects.db") as conn:
                views = [{"profile": name} for name in _entry_agents(agent, pid)] or [{}]
                for view in views:
                    if pdb.get_active_id(conn, **view) == pid:
                        pdb.set_active(conn, None, **view)
                removed = any(pdb.delete_project(conn, pid, **view) for view in views)
            names = ", ".join(f"« {view['profile']} »" for view in views if view) or agent.label
            lines.append(f"✓ Retiré des projets de {names}." if removed
                         else f"✗ Non retiré des projets de {names} : Hermes n'a pas supprimé l'entrée {pid}.")
        except Exception as exc:
            lines.append(f"✗ Non retiré des projets de {agent.label} : {exc}")
    if not _safe_to_remove(root):
        lines.append(f"✗ Dossier « {root} » gardé : cette page ne peut pas supprimer ce dossier.")
    else:
        def unlock(func, path, _exc):  # read-only files (Office, git) would stop rmtree on Windows
            os.chmod(path, 0o700)
            func(path)
        try:
            if sys.version_info >= (3, 12):
                shutil.rmtree(root, onexc=unlock)
            else:
                shutil.rmtree(root, onerror=unlock)
            lines.append(f"✓ Dossier « {root} » supprimé.")
        except OSError as exc:
            lines.append(f"✗ Dossier « {root} » pas entièrement supprimé ({exc}). Un fichier est peut-être ouvert "
                         "dans un autre programme : fermez-le, puis supprimez de nouveau.")
    return lines


# --- Kanban: one board per phase ------------------------------------------------------------------

def _phase_spec(phase: int) -> dict[str, Any]:
    entry = _read_yaml(PHASES_FILE).get(PHASE_FOLDERS[phase - 1]) if 1 <= phase <= len(PHASE_FOLDERS) else None
    return entry if isinstance(entry, dict) else {}


def _phase_name(phase: int) -> str:
    return str(_phase_spec(phase).get("name") or PHASE_FOLDERS[phase - 1].split("-", 1)[1].replace("-", " ").capitalize())


def _phase_goal(phase: int) -> str:
    return str(_phase_spec(phase).get("goal") or "").strip()


# --- The project's goal: one line of its AGENTS.md, at the top of the UQAC page and told aloud there --------------
GOAL_LINE = "But du projet"
GOAL_MAX = 320
GOAL_RULE = ("Project goal: call project_goal with « summary »: in French, one or two short sentences (at most "
             f"{GOAL_MAX} characters) saying what the project must change and for whom, from the fiche and the approved "
             "documents, without inventing anything and without asking the user. No file name, acronym left unexplained "
             "or markdown: it is read aloud.")


def project_goal(root: Path) -> str:
    """The project's goal, as the agent wrote it in AGENTS.md; "" when not written yet."""
    m = re.search(rf"(?m)^{GOAL_LINE}[ \t]*:[ \t]*(\S.*)$", _read_text(root / "AGENTS.md"))
    return m.group(1).strip() if m else ""


def _set_agents_line(root: Path, name: str, text: str) -> None:
    """Write or replace « <name> : <text> » before the sections of the project's AGENTS.md; an empty text removes it."""
    path = root / "AGENTS.md"
    head, mark, rest = path.read_text(encoding="utf-8").partition("\n## ")
    line = f"{name} : {text}\n" if text else ""
    head, count = re.subn(rf"(?m)^{name}[ \t]*:.*(?:\n|\Z)", lambda _m: line, head, count=1)
    if not count and line:
        head = head.rstrip("\n") + "\n" + line
    path.write_text(head + mark + rest, encoding="utf-8")


def set_project_goal(root: Path, text: str) -> str:
    """``project_goal``: write or replace the project's goal, before the sections of AGENTS.md."""
    text = " ".join((text or "").split())
    if not text:
        return "✗ project_goal needs « summary ». " + GOAL_RULE
    if len(text) > GOAL_MAX:
        return f"✗ Goal too long ({len(text)} characters). " + GOAL_RULE
    try:
        _set_agents_line(root, GOAL_LINE, text)
    except (OSError, UnicodeDecodeError) as exc:
        return f"✗ But du projet non enregistré ({exc})."
    return f"✓ But du projet : {text}"


def _latest_goal_source(root: Path) -> bool:
    """A fiche d'initiative exists: the goal can be written from it."""
    return any((root / PHASE_FOLDERS[0]).glob("FI_*_V*.docx"))


def _goal_reminder(root: Path) -> str:
    return "" if project_goal(root) else "\nThe project has no goal written yet. " + GOAL_RULE


def _phase_cards(phase: int) -> list[dict[str, Any]]:
    cards = []
    for card in _phase_spec(phase).get("cards") or []:
        if isinstance(card, dict) and str(card.get("key") or "").strip() and str(card.get("title") or "").strip():
            listed = lambda field: [str(g).strip() for g in card.get(field) or [] if str(g).strip()] \
                if isinstance(card.get(field), list) else []
            cards.append({"key": str(card["key"]).strip(), "title": str(card["title"]).strip(),
                          "goal": str(card.get("goal") or "").strip(),
                          "who": str(card.get("who") or "").strip(), "step": str(card.get("step") or "").strip(),
                          "inputs": listed("inputs"), "questions": listed("questions")})
    return cards


# --- The Word deliverables of the phases, in the order they are written; a phase's main one comes last -------------
class Deliverable(NamedTuple):
    phase: int
    code: str  # <code>_<date>_<titre>_V<n>.docx in the phase folder
    kind: str  # its name in the tools and in the page
    label: str
    step: str  # the step in which the user approves it; "" when it is not approved by itself


DELIVERABLES = (
    Deliverable(1, "FI", "fiche", "Fiche d'initiative", "approbation"),
    Deliverable(2, "DO", "dossier", "Dossier d'opportunité", "approbation"),
    Deliverable(3, "DA", "affaires", "Dossier d'affaires", "approbation"),
    Deliverable(4, "CHARTE", "charte", "Charte de projet", "valider-charte"),
    Deliverable(4, "ARCHITECTURE", "architecture", "Analyse et architecture", "valider-architecture"),
    Deliverable(4, "BACKLOG", "backlog", "Backlog initial", "approbation"),
    Deliverable(5, "REGISTRE-DECISIONS", "registre", "Registre des décisions", ""),
    Deliverable(5, "RAPPORT", "rapport", "Rapport d'avancement", "valider-rapport"),
    Deliverable(6, "FERMETURE", "fermeture", "Rapport de fermeture et bilan", "approbation"))
SAVED_KINDS = tuple(d.kind for d in DELIVERABLES if d.phase >= 4)  # those without a write_* action: save_document


def deliverable(kind: str = "", phase: int = 0) -> Deliverable | None:
    """The deliverable called *kind*, else the main one of *phase*."""
    found = [d for d in DELIVERABLES if (d.kind == kind if kind else d.phase == phase)]
    return found[-1] if found else None


def latest_deliverable(root: Path, item: Deliverable) -> Path | None:
    from . import docx_compare
    found = docx_compare.versions(root / PHASE_FOLDERS[item.phase - 1], item.code)
    return found[max(found)] if found else None


def step_key(key: str) -> str:
    """The step of agents/phases.yaml a card repeats: « rapport-2 » (milestone 2) is « rapport »."""
    base = re.sub(r"-\d+$", "", key or "")
    return base if base in {c["key"] for c in _phase_cards(EXECUTION)} else key


# --- Phase 5 goes milestone by milestone: its steps are repeated for each one -----------------------------------------
EXECUTION = 5
MILESTONES_LINE = "Jalons de l'exécution"
MILESTONES_MAX = 20
MILESTONES_RULE = ("Milestones: phase 5 repeats its steps for each milestone. At its first step, call « milestones » with "
                   "« milestones » = the execution's milestones in order, as the approved backlog names them (without the "
                   "project's closing, which is phase 6). When a milestone is approved, the tool puts the next one's steps on the "
                   "board (« travaux-2 », « rapport-2 »…); the phase ends with the last one.")


def milestones(root: Path) -> list[str]:
    """The milestones of the execution, from the project's AGENTS.md; [] when not recorded yet."""
    m = re.search(rf"(?m)^{MILESTONES_LINE}[ \t]*:[ \t]*(\S.*)$", _read_text(root / "AGENTS.md"))
    return [n for part in (m.group(1).split("|") if m else []) if (n := re.sub(r"^\s*\d+\.\s*", "", part).strip())]


def _milestone_cards(number: int) -> list[dict[str, Any]]:
    """The steps of phase 5 for the milestone *number*: the first keeps the keys of agents/phases.yaml."""
    cards = _phase_cards(EXECUTION)
    return cards if number == 1 else [{**c, "key": f"{c['key']}-{number}", "title": f"Jalon {number} · {c['title']}"}
                                      for c in cards]


def _add_milestone_steps(root: Path, slug: str) -> int:
    """Put on the board the steps of each milestone whose previous one is approved. Returns the last milestone there."""
    from . import uqac_kanban
    wanted, last = list(_milestone_cards(1)), 1
    seen = {c["key"]: c["status"] for c in uqac_kanban.board(slug)}
    for number in range(2, len(milestones(root)) + 1):
        steps = _milestone_cards(number)
        if steps[0]["key"] not in seen and seen.get(_milestone_cards(number - 1)[-1]["key"]) != "done":
            break
        wanted, last = wanted + steps, number
    if last > 1:
        uqac_kanban.ensure_board(slug, wanted, lambda c: _card_body(root, EXECUTION, c))
    return last


def set_milestones(root: Path, names: Any) -> str:
    """``milestones``: record the execution's milestones, or change those not begun yet."""
    if isinstance(names, str):
        names = [n for n in re.split(r"[|\n]", names) if n.strip()]
    names = [re.sub(r"^\s*\d+\.\s*", "", " ".join(str(n).replace("|", "/").split())) for n in names] \
        if isinstance(names, list) else []
    known = milestones(root)
    if not names:
        return ("✓ Jalons : " + " ; ".join(f"{n}. {name}" for n, name in enumerate(known, 1)) if known
                else "✗ No milestone recorded yet. " + MILESTONES_RULE)
    if not all(names) or len(names) > MILESTONES_MAX:
        return f"✗ « milestones » must list 1 to {MILESTONES_MAX} names, none empty."
    slug = _board_slug_for(_project_name(root), EXECUTION)
    begun = 0
    if slug in _boards():
        cards = _board_cards(root, EXECUTION)
        if cards is None:
            return f"✗ Tableau « {slug} » illisible : jalons non enregistrés."
        begun = max([1, *(int(m.group(1)) for c in cards if (m := re.fullmatch(r"travaux-(\d+)", c.get("key") or "")))])
    if known and len(names) < begun:
        return f"✗ Le jalon {begun} est déjà commencé : la liste doit garder au moins {begun} jalon(s). Rien n'est changé."
    try:
        _set_agents_line(root, MILESTONES_LINE, " | ".join(f"{n}. {name}" for n, name in enumerate(names, 1)))
    except (OSError, UnicodeDecodeError) as exc:
        return f"✗ Jalons non enregistrés ({exc})."
    if begun:
        _board_cards(root, EXECUTION)
    return f"✓ {len(names)} jalon(s) : " + " ; ".join(f"{n}. {name}" for n, name in enumerate(names, 1))


# --- The execution's tasks: the backlog on a board of its own, beside the steps of phase 5 --------------------------
TASKS_BOARD = "5-taches"
TASK_STATES = {"done": "terminée", "blocked": "bloquée", "ready": "prête", "todo": "à venir", "running": "en cours",
               "review": "en revue"}


def _tasks_slug(root: Path) -> str:
    return f"{_slug(_project_name(root))}-{TASKS_BOARD}"


def task_board(root: Path, tasks: Any) -> str:
    """``task_board``: the backlog's tasks as cards (created, or brought up to date); without « tasks », where they
    stand. Everything is checked before anything is written."""
    from . import uqac_kanban
    slug = _tasks_slug(root)
    if isinstance(tasks, str):
        try:
            tasks = json.loads(tasks)
        except ValueError:
            return "✗ « tasks » is not valid JSON. Nothing changed."
    exists = slug in _boards()
    try:
        known = {c["key"]: c for c in uqac_kanban.tasks(slug)} if exists else {}
    except Exception as exc:  # noqa: BLE001 — a board Hermes cannot read
        return f"✗ Kanban « {slug} »: {exc}"
    if not tasks:
        return _tasks_report(root, slug, list(known.values())) if known else (
            "✗ No task board yet: « tasks » must list the backlog's tasks, each {id, title, milestone, body}.")
    if not isinstance(tasks, list) or not all(isinstance(t, dict) for t in tasks):
        return "✗ « tasks » must be a list of objects. Nothing changed."
    wrong, ready, seen = [], [], set(known)
    names = milestones(root)
    for index, given in enumerate(tasks, 1):
        key = " ".join(str(given.get("id") or "").split())
        title = " ".join(str(given.get("title") or "").split())
        after = given.get("after")
        try:
            milestone = int(given["milestone"]) if given.get("milestone") is not None else known.get(key, {}).get("milestone")
        except (TypeError, ValueError):
            milestone = -1
        if not key:
            wrong.append(f"n° {index} : « id » manque")
        elif key in {t["id"] for t in ready}:
            wrong.append(f"{key} : deux fois dans la liste")
        elif key not in known and (not title or milestone is None):
            wrong.append(f"{key} : nouvelle tâche, il lui faut « title » et « milestone » (0 : travaux transversaux)")
        elif milestone < 0 or (names and milestone > len(names)):
            wrong.append(f"{key} : jalon inconnu ({given.get('milestone')})")
        elif after is not None and (not isinstance(after, list) or any(a not in seen for a in after)):
            wrong.append(f"{key} : « after » doit nommer des tâches déjà au tableau ou plus haut dans la liste")
        elif given.get("done") not in (None, True, False):
            wrong.append(f"{key} : « done » est true ou false")
        seen.add(key)
        body = str(given.get("body") or "").strip()
        ready.append({"id": key, "title": f"{key} — {title}" if title else "", "milestone": milestone or 0, "after": after,
                      "body": f"Carte : {key}\nJalon : {milestone}\n\n{body}" if body or key not in known else "",
                      "done": given.get("done"), "result": str(given.get("result") or "").strip(),
                      "note": str(given.get("note") or "").strip()})
    if wrong:
        return "✗ Nothing changed:\n" + "\n".join(f"- {w}" for w in wrong)
    if not exists:
        failed = _make_board(slug, f"{_project_name(root)} · 5 · Tâches de l'exécution",
                             f"Projet UQAC {_project_name(root)} : les tâches du backlog", root / PHASE_FOLDERS[EXECUTION - 1])
        if failed:
            return failed
    try:
        count = uqac_kanban.put_tasks(slug, ready)
        cards = uqac_kanban.tasks(slug)
    except Exception as exc:  # noqa: BLE001
        return f"✗ Kanban « {slug} »: {exc}. Call task_board again with the same list: nothing is created twice."
    return f"✓ {count['created']} task(s) created, {count['changed']} updated.\n" + _tasks_report(root, slug, cards)


def _tasks_report(root: Path, slug: str, cards: list[dict[str, Any]]) -> str:
    names = milestones(root)
    lines = [f"✓ Tableau « {slug} » : {sum(c['status'] == 'done' for c in cards)} / {len(cards)} tâches terminées"]
    for number in sorted({c["milestone"] for c in cards}, key=lambda n: (n == 0, n)):
        mine = [c for c in cards if c["milestone"] == number]
        name = "Travaux transversaux" if not number else f"Jalon {number}" + (f" · {names[number - 1]}" if number <= len(names) else "")
        lines += ["", f"{name} : {sum(c['status'] == 'done' for c in mine)} / {len(mine)}"]
        for c in mine:
            detail = c["result"] or next(iter(c["comments"]), "")
            lines.append(f"- [{c['key']}] {c['title'].removeprefix(c['key'] + ' — ')} : "
                         f"{TASK_STATES.get(c['status'], c['status'])}" + (f" — {detail[:200]}" if detail else ""))
    return "\n".join(lines)


SLUG_MAX = 40  # characters of the project name kept in a board name


def _slug(text: str) -> str:
    ascii_text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", ascii_text.lower()).strip("-")[:SLUG_MAX].strip("-") or "projet"


def _board_slug_for(project_name: str, phase: int) -> str:
    return f"{_slug(project_name)}-{PHASE_FOLDERS[phase - 1]}"


def _boards() -> set[str]:
    code, out = _run_hermes(["kanban", "boards", "list", "--json"], CONFIG_TIMEOUT_S)
    return {str(b.get("slug")) for b in _json_list(code, out, "Liste des tableaux kanban")}


def _card_body(root: Path, phase: int, card: dict[str, str]) -> str:
    return (f"Responsable : {card.get('who') or 'à préciser'}\nPhase {phase} · {_phase_name(phase)}\nProjet : {root}\n"
            f"Carte : {card['key']}" + (f"\nÉtape du skill : {card['step']}" if card.get("step") else ""))


def _make_board(slug: str, name: str, description: str, folder: Path) -> str:
    """Create a kanban board; the ✗ line when Hermes refuses, else ""."""
    code, out = _run_hermes(["kanban", "boards", "create", slug, "--name", name, "--description", description,
                             "--default-workdir", str(folder)], CONFIG_TIMEOUT_S)
    return "" if code == 0 else f"✗ Kanban board « {slug} » not created (exit {code}):\n{_tail(out, 4)}"


def create_phase_board(root: Path, phase: int) -> str:
    """The kanban board of *phase* for the project at *root*: one card per task of agents/phases.yaml, no
    assignee (so no agent runs a card on its own), the phase folder as workspace. Safe to repeat."""
    slug, name = _board_slug_for(_project_name(root), phase), _phase_name(phase)
    if slug not in _boards():
        failed = _make_board(slug, f"{_project_name(root)} · {phase} · {name}",
                             f"Projet UQAC {_project_name(root)} : phase {phase} · {name} (LGGRI)", root / PHASE_FOLDERS[phase - 1])
        if failed:
            return failed
    try:
        from . import uqac_kanban
        done = uqac_kanban.ensure_board(slug, _phase_cards(phase), lambda c: _card_body(root, phase, c))
        return (f"✓ Kanban board « {slug} » for phase {phase} · {name}: {len(_phase_cards(phase))} step(s), "
                f"chained in process order ({done}).")
    except Exception as exc:  # outside Hermes: plain cards through the CLI
        warn("Bibliothèque kanban de Hermes indisponible : les cartes sont créées sans leur enchaînement", exc)
    failed = []
    for card in _phase_cards(phase):
        body = _card_body(root, phase, card)
        code, out = _run_hermes(["kanban", "--board", slug, "create", card["title"], "--body", body,
                                 "--idempotency-key", f"{slug}:{card['key']}", "--created-by", "uqac"], CONFIG_TIMEOUT_S)
        if code != 0:
            failed.append(card["key"])
    cards = len(_phase_cards(phase))
    return (f"✓ Kanban board « {slug} » for phase {phase} · {name}: {cards - len(failed)} card(s)"
            + "." + (f"\n✗ Cards not created: {', '.join(failed)}. Tell the user." if failed else ""))


def complete_card(root: Path, phase: int, key: str, summary: str = "", audio: str | None = None) -> str:
    """Move the card *key* of the phase's board to Done; the next step becomes the current one. Then the step's
    spoken summary (*audio*, else *summary*) is recorded in <phase folder>/audio/ (step_audio)."""
    result = _complete_card(root, phase, key, summary)
    if result.startswith("✓") and audio is not None:
        result += "\n" + record_step_audio(root, phase, key, audio or summary)
    return result


# --- Step gate: the user accepts every move from one step to the next ----------------------------------
GATE_ACCEPT = "Accepter et continuer"
REVIEW_FIX = "Corriger le résumé"
GATE_BACK = "Revenir sur cette étape"
GATE_PAUSE = "Pause : on continue plus tard"
GATE_CHOICES = (GATE_ACCEPT, REVIEW_FIX, GATE_BACK, GATE_PAUSE)
GATE_QUESTION = "Les résumés écrit et audio sont-ils justes, et passe-t-on à l'étape suivante ?"
PHASE_CODES = ("FI", "DO", "DA", "PLAN", "REAL", "CLOT")
GATE_THEME = "Passages-etapes"
SUMMARY_SUFFIX = "-resume.md"  # <phase folder>/audio/<NN>-<key>-resume.md, the step's written summary
_GATE_LIST = "[" + ", ".join(f"« {c} »" for c in GATE_CHOICES) + "]"
GATE_RULE = (f"Step gate: the user approves every move to the next step, in one question. (1) When the step's work is "
             f"done: uqac_project step_summary with « card », « summary » (the written summary: what was examined, "
             f"decided and why, the files written, what comes next; a few short paragraphs or bullets) and « audio » (the "
             f"same told aloud in 4 to 8 plain sentences). (2) Ask with clarify, in ONE question whose text is, word for word, "
             f"the one step_summary returns: it holds the written summary, which the user would not see otherwise, and ends "
             f"with « Étape <n> : {GATE_QUESTION} »; choices exactly {_GATE_LIST}. « {GATE_ACCEPT} » : card_done with « gate » = the answer; "
             f"ask nothing more and start the next step. « {REVIEW_FIX} » : ask what to change if unclear, step_summary "
             f"again, ask (2) again. « {GATE_BACK} » or « Pause » : card_gate with « gate » = the answer and « summary » = "
             f"what the user wants changed (empty for a pause); redo the step and start again at (1), or pause. card_done "
             f"refuses a step without its summaries and this answer. An approval step, whose last question already is the "
             f"user's decision (« Approuver » or « Modifier »), asks nothing more: its card_done passes that decision as "
             f"« gate », with « audio ».")


def _gate_log(root: Path, phase: int, key: str, summary: str, answer: str, note: str = "") -> str:
    """Append one step gate (question, choices, answer) to the phase's questions-and-answers file of step gates,
    <phase>/userreference/<yyyymmdd>_<code>_Questions-Reponses_Passages-etapes.md (created the first time)."""
    folder = root / PHASE_FOLDERS[phase - 1] / USER_REF
    code = PHASE_CODES[phase - 1]
    try:
        folder.mkdir(parents=True, exist_ok=True)
        existing = sorted(folder.glob(f"*_{code}_Questions-Reponses_{GATE_THEME}.md"))
        path = existing[-1] if existing else folder / _qa_log_name(code, GATE_THEME)
        step = _step_number(root, phase, key)
        head = f"Étape {step[0]} · {step[1]}" if step else key
        text = "" if path.is_file() else (f"# {_phase_name(phase)} : passages d'une étape à la suivante\n\n"
                                          f"Projet : {_project_name(root)}\n")
        text += (f"\n### {head} — {datetime.now():%d/%m/%Y %H:%M}\n"
                 f"- Question : {head.split(' · ')[0]} terminée : {summary or '(sans résumé)'}. {GATE_QUESTION}\n"
                 f"- Choix : {' · '.join(GATE_CHOICES)}\n- Réponse : {answer}\n"
                 + (f"- Précision : {note}\n" if note else ""))
        with path.open("a", encoding="utf-8") as f:
            f.write(text)
        return f"✓ Passage d'étape enregistré dans {path.name}."
    except OSError as exc:
        return f"⚠ Passage d'étape non enregistré ({exc})."


def _gate_answer(gate: str) -> str | None:
    """Which gate choice the user's answer is: GATE_ACCEPT, GATE_BACK, GATE_PAUSE, or None."""
    g = (gate or "").strip().lower()
    for choice, word in ((GATE_ACCEPT, "accepter"), (GATE_BACK, "revenir"), (GATE_PAUSE, "pause")):
        if g.startswith(word):
            return choice
    return None


# --- The facts a phase needs: asked once, at its start ---------------------------------------------------
FACT_STATES = {"known": "Connu", "unknown": "Je ne sais pas", "ask": "À demander"}
FACT_HEAD = ("Fait", "État", "Valeur", "À qui demander", "Mis à jour")
FACT_RULE = ("Facts of the phase, asked once at its start: first give « known » to each fact the project's files already "
             "establish; ask the others with clarify, one question per fact (at most 5 a form), choices exactly [« Je ne sais "
             "pas », « Demander à quelqu'un », « Je l'ai : à donner dans les questions »] (the user can type the value). Save "
             "the answers with action « facts » (« facts »: [{fact, state, value, who}]). Then never ask again about a fact "
             "« Je ne sais pas » or « À demander »: write « À préciser » in the document.")


def _facts_file(root: Path, phase: int) -> Path:
    """<phase>/userreference/<yyyymmdd>_<code>_Faits.md: the existing one, else its name today."""
    folder, code = root / PHASE_FOLDERS[phase - 1] / USER_REF, PHASE_CODES[phase - 1]
    existing = sorted(folder.glob(f"*_{code}_Faits.md"))
    return existing[-1] if existing else folder / f"{datetime.now():%Y%m%d}_{code}_Faits.md"


def _table_cells(line: str) -> list[str]:
    return [c.strip().replace("\\|", "|") for c in re.split(r"(?<!\\)\|", line.strip())[1:-1]]


def _first_table(lines: list[str]) -> tuple[int, int]:
    """Where the first Markdown table of *lines* starts and ends (its end twice when there is none)."""
    start = next((i for i, line in enumerate(lines) if line.lstrip().startswith("|")), len(lines))
    end = next((i for i in range(start, len(lines)) if not lines[i].lstrip().startswith("|")), len(lines))
    return start, end


def phase_facts(root: Path, phase: int) -> list[dict[str, str]]:
    """The facts the phase needs (« facts » of agents/phases.yaml), then those added, each with what the user said of it:
    state « known », « unknown », « ask », or empty when it was not asked yet. Raises OSError on an unreadable file."""
    rows = {name.casefold(): {"fact": name, "state": "", "value": "", "who": "", "updated": ""}
            for name in (str(f).strip() for f in _phase_spec(phase).get("facts") or []) if name}
    path = _facts_file(root, phase)
    if path.is_file():
        states = {label.casefold(): key for key, label in FACT_STATES.items()}
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
        for line in lines[slice(*_first_table(lines))]:
            cells = _table_cells(line)
            if len(cells) < 2 or cells[0] == FACT_HEAD[0] or not cells[0].strip("-: "):
                continue
            cells += [""] * (5 - len(cells))
            rows[cells[0].casefold()] = {"fact": cells[0], "state": states.get(cells[1].casefold(), ""), "value": cells[2],
                                         "who": cells[3], "updated": cells[4]}
    return list(rows.values())


def _fact_line(row: dict[str, str]) -> str:
    said = {"known": f"connu : {row['value'] or 'à donner dans les questions'}", "unknown": "l'usager ne sait pas",
            "ask": f"à demander{' à ' + row['who'] if row['who'] else ''}"}.get(row["state"], "pas encore demandé")
    return f"- {row['fact']} — {said}"


def save_facts(root: Path, phase: int, given: Any) -> str:
    """``facts``: list the facts the phase needs, or write what the user said of them."""
    try:
        rows = phase_facts(root, phase)
    except OSError as exc:
        return f"✗ Faits de la phase illisibles ({exc})."
    if not given:
        if not rows:
            return f"✓ La phase {phase} n'a pas de liste de faits à demander."
        lines = [f"✓ Faits nécessaires à la phase {phase} :"] + [_fact_line(r) for r in rows]
        for before in range(1, phase):
            try:
                said = [_fact_line(r) for r in phase_facts(root, before) if r["state"]]
            except OSError as exc:
                said = [f"⚠ illisibles ({exc})"]
            if said:
                lines += [f"Déjà dits à la phase {before} (ne les redemande pas) :"] + said
        return "\n".join(lines) + "\n" + FACT_RULE
    if not isinstance(given, list):
        return "✗ « facts » must be a list of {fact, state, value, who}. Nothing saved."
    by_name = {r["fact"].casefold(): r for r in rows}
    clean = lambda v: " ".join(str(v or "").split())
    for item in given:
        name, state = (clean(item.get("fact")), clean(item.get("state")).casefold()) if isinstance(item, dict) else ("", "")
        state = next((k for k, label in FACT_STATES.items() if state in (k, label.casefold())), "")
        if not name or not state:
            return f"✗ Each fact needs « fact » and « state » ({', '.join(FACT_STATES)}): {item!r}. Nothing saved."
        old = by_name.get(name.casefold())
        value = clean(item.get("value")) or (old["value"] if old and old["state"] == state == "known" else "")
        row = {"fact": old["fact"] if old else name, "state": state, "value": value if state == "known" else "",
               "who": (clean(item.get("who")) or (old["who"] if old else "")) if state == "ask" else "",
               "updated": f"{datetime.now():%d/%m/%Y}"}
        by_name[name.casefold()] = row
    cell = lambda v: v.replace("|", "\\|")
    table = ["| " + " | ".join(FACT_HEAD) + " |", "|" + "---|" * len(FACT_HEAD)]
    table += ["| " + " | ".join(cell(v) for v in (r["fact"], FACT_STATES.get(r["state"], "Pas encore demandé"), r["value"],
                                                  r["who"], r["updated"])) + " |" for r in by_name.values()]
    path = _facts_file(root, phase)
    try:
        if path.is_file():  # what the user wrote around the table stays
            lines = path.read_text(encoding="utf-8").splitlines()
            start, end = _first_table(lines)
            lines[start:end] = table
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            lines = [f"# {_phase_name(phase)} : faits nécessaires", "", f"Projet : {_project_name(root)}", "",
                     "Demandés une seule fois, au début de la phase. « Je ne sais pas » et « À demander » restent "
                     "« À préciser » dans le document.", "", *table]
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        return f"✗ Faits non enregistrés ({exc})."
    left = [r["fact"] for r in by_name.values() if not r["state"]]
    return (f"✓ Faits enregistrés : {path.relative_to(root).as_posix()}"
            + (f"\nPas encore demandés : {' ; '.join(left)}" if left else "") + "\n" + FACT_RULE)


def _facts_state(root: Path, phase: int) -> list[str]:
    """The section of « resume » on the phase's facts."""
    try:
        rows = phase_facts(root, phase)
    except OSError as exc:
        warn("Faits de la phase illisibles", exc)
        return []
    if not rows:
        return []
    lines = ["", "## Faits nécessaires à la phase"]
    if not any(r["state"] for r in rows):
        return lines + ["Pas encore demandés (action « facts ») : fais-le seulement si les questions de la phase ne sont pas "
                        "déjà faites."]
    return lines + [_fact_line(r) for r in rows] + [
        "« l'usager ne sait pas » : ne le redemande pas, c'est « À préciser ». « à demander » : demande une seule fois, à "
        "cette reprise, si la réponse est arrivée."]


def step_summary_file(root: Path, phase: int, key: str) -> Path | None:
    """<phase folder>/audio/<NN>-<key>-resume.md, the step's written summary; None when the step is unknown."""
    step = _step_number(root, phase, key)
    if step is None:
        return None
    return root / PHASE_FOLDERS[phase - 1] / "audio" / f"{step[0]:02d}-{key}{SUMMARY_SUFFIX}"


def _write_step_summary(root: Path, phase: int, key: str, summary: str) -> None:
    path, (number, title) = step_summary_file(root, phase, key), _step_number(root, phase, key)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"# Étape {number} · {title.rstrip('.')} : résumé\n\nProjet {_project_name(root)} · phase {phase} · "
                    f"{_phase_name(phase)} · {datetime.now():%d/%m/%Y %H:%M}\n\n{summary}\n", encoding="utf-8")


def step_summary(root: Path, phase: int, key: str, summary: str, audio: str) -> str:
    """``step_summary``: before the step gate, the step's written summary (<NN>-<key>-resume.md) and its spoken
    summary (<NN>-<key>.mp3 and .txt), both in <phase folder>/audio/, for the user to check."""
    summary, audio = (summary or "").strip(), (audio or "").strip()
    if not summary or not audio:
        return "✗ step_summary needs « summary » (the written summary) and « audio » (the same told aloud)."
    path = step_summary_file(root, phase, key)
    if path is None:
        return f"✗ La phase {phase} n'a pas d'étape « {key} »."
    number, title = _step_number(root, phase, key)
    try:
        _write_step_summary(root, phase, key, summary)
    except OSError as exc:
        return f"✗ Résumé écrit non enregistré ({exc})."
    spoken = record_step_audio(root, phase, key, audio)
    rel = path.relative_to(root).as_posix()
    if any(c.get("key") == key and c.get("status") == "done" for c in _board_cards(root, phase) or []):
        return (f"✓ Résumé écrit : {rel}\n{spoken}\nThis step was already done: ask nothing about it. Tell the user its "
                "summaries are in the UQAC Projets page.")
    return (f"✓ Résumé écrit : {rel}\n{spoken}\nThe user has not seen this summary yet. Now call clarify with ONE question, "
            f"choices {_GATE_LIST}. Its « question » is the whole text between the two lines, copied word for word "
            f"with its line breaks (a question shows no markdown):\n-----\nÉtape {number} · {title.rstrip('.')}\n\n"
            f"{_plain(summary)}\n\nRésumé audio : page UQAC Projets, sous l'étape.\n\nÉtape {number} : {GATE_QUESTION}\n-----")


def _plain(text: str) -> str:
    """Markdown as plain text, for a question: Hermes shows it as it is, line breaks included."""
    text = re.sub(r"(?m)^\s*#+\s*", "", text.replace("**", "").replace("`", ""))
    text = re.sub(r"(?m)^[ \t]*\|[ \t:|-]+\|[ \t]*\r?\n?", "", text)  # a table: one line per row
    text = re.sub(r"(?m)^\s*\|(.+)\|\s*$", lambda m: "• " + " — ".join(c.strip() for c in m.group(1).split("|") if c.strip()), text)
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    return re.sub(r"(?m)^(\s*)[-*] ", r"\1• ", text).strip()


# --- The summary of a whole phase, written and told aloud, once its last step is done ---------------------
PHASE_SUMMARY = "phase"  # <phase folder>/audio/00-phase-resume.md, .mp3 and .txt: number 0, before the steps
PHASE_SUMMARY_RULE = ("Phase summary: once the last step of a phase is done and before start_phase, call phase_summary with "
                      "« phase », « summary » (written, in French: what the phase was for, the main decisions and why, the "
                      "deliverable and its version, what is still « À préciser », what comes next) and « audio » (the same "
                      "told aloud in French, 10 to 16 plain sentences, about two minutes). Ask no question about it: tell the "
                      "user it plays at the top of the phase in the UQAC Projets page.")


VIDEO_RULE = ("Phase video (« phase »): a presentation video of 2 to 3 minutes of a finished phase, for the client and UQAC management, "
              "only when the user said yes to it or asks for it, and only from the documents of that phase. « video_brief »: what to "
              "write and from which files; « video_scenario » (« scenes »): checks and keeps it, and gives the question to ask; "
              "« video_render » (« gate »: the user's answer) makes it in the background; « video_status »: where it stands, or keeps "
              "« Plus tard » / « Pas pour cette phase » (« gate »).")


def phase_finished(root: Path, phase: int) -> bool:
    """Every step of the phase is done on its board (a phase without a board is not started)."""
    if _board_slug_for(_project_name(root), phase) not in _boards():
        return False
    cards = _board_cards(root, phase)
    return bool(cards) and all(c.get("status") == "done" for c in cards)


def has_phase_summary(root: Path, phase: int) -> bool:
    """Its transcript is there: it is written even when no voice could be made."""
    return (root / PHASE_FOLDERS[phase - 1] / "audio" / f"00-{PHASE_SUMMARY}.txt").is_file()


def phase_summary(root: Path, phase: int, summary: str, audio: str) -> str:
    """``phase_summary``: the written and spoken summaries of a finished phase, in <phase folder>/audio/."""
    summary, audio = (summary or "").strip(), (audio or "").strip()
    if not summary or not audio:
        return "✗ phase_summary needs « summary » (the written summary) and « audio » (the same told aloud)."
    if not phase_finished(root, phase):
        return f"✗ La phase {phase} · {_phase_name(phase)} n'est pas terminée : son résumé se fait après sa dernière étape."
    try:
        from . import step_audio
    except ImportError:
        import step_audio  # type: ignore[no-redef]
    folder = root / PHASE_FOLDERS[phase - 1]
    path = folder / "audio" / f"00-{PHASE_SUMMARY}{SUMMARY_SUFFIX}"
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"# Phase {phase} · {_phase_name(phase)} : résumé\n\nProjet {_project_name(root)} · "
                        f"{datetime.now():%d/%m/%Y %H:%M}\n\n{summary}\n", encoding="utf-8")
    except OSError as exc:
        return f"✗ Résumé de la phase non enregistré ({exc})."
    spoken = step_audio.record(folder, 0, PHASE_SUMMARY, f"Projet {_project_name(root)}. Résumé de la phase {phase}, "
                                                         f"{_phase_name(phase)}.\n\n{audio}")
    from . import phase_video
    return f"✓ Résumé écrit de la phase : {path.relative_to(root).as_posix()}\n{spoken}" + phase_video.offer(root, phase)


def gated_card_done(root: Path, phase: int, key: str, summary: str, audio: str | None, gate: str) -> str:
    """``card_done`` from the agent: only once the step has its written and spoken summaries and the user, who saw
    them, accepted to go on (step gate). An approval step's own decision is its gate."""
    if phase == EXECUTION and not milestones(root):
        return "✗ Étape non terminée : les jalons de l'exécution ne sont pas encore enregistrés. " + MILESTONES_RULE
    decision = (gate or "").strip().lower().startswith(("approuver", "modifier"))  # an approval step's own decision
    if not decision:
        path = step_summary_file(root, phase, key)
        if path is None or not path.is_file():
            return ("✗ Étape non terminée : pas encore de résumé écrit et audio de l'étape (step_summary). " + GATE_RULE)
        if _gate_answer(gate) != GATE_ACCEPT:
            return "✗ Étape non terminée : l'usager n'a pas donné son accord pour passer à l'étape suivante. " + GATE_RULE
        audio = None  # recorded by step_summary, already checked by the user
    result = complete_card(root, phase, key, summary, audio)
    if result.startswith("✓"):
        result += "\n" + _gate_log(root, phase, key, summary, gate.strip())
        if decision:  # an approval step has no step_summary: its decision is its written summary
            parts = [f"**Décision** : {gate.strip()}", (summary or "").strip(), (audio or "").strip()]
            try:
                _write_step_summary(root, phase, key, "\n\n".join(p for p in parts if p))
            except OSError as exc:
                result += f"\n⚠ Résumé écrit de l'étape non enregistré ({exc})."
        result += "\n" + _quiet_sync(root, phase)  # the step's documents and web references go in the phase's notebook
        if phase_finished(root, phase):
            result += f"\nNow the summary of the whole phase {phase}, before anything else. " + PHASE_SUMMARY_RULE
        elif phase == EXECUTION and step_key(key) == _phase_cards(EXECUTION)[-1]["key"]:
            number = int(m.group(1)) + 1 if (m := re.search(r"-(\d+)$", key)) else 2
            names = milestones(root)
            if number <= len(names):
                result = result.replace(" Every step of the phase is done.", "")
                result += (f"\nMilestone {number - 1} is approved. Its steps are on the board for the next one: milestone {number} "
                           f"« {names[number - 1]} », first step « travaux-{number} ».")
    return result


def _quiet_sync(root: Path, phase: int) -> str:
    try:
        return sync_phase_sourcebook(root, phase)
    except Exception as exc:  # never in the way of the step
        return f"⚠ SourceBook of phase {phase} not updated: {exc}"


def gate_not_accepted(root: Path, phase: int, key: str, gate: str, note: str = "") -> str:
    """``card_gate``: the user chose « Revenir sur cette étape » or « Pause » at a step gate: recorded, and noted
    on the step's card; the step stays current."""
    answer = _gate_answer(gate)
    if (gate or "").strip().lower().startswith("corriger"):
        return (f"✗ « {REVIEW_FIX} » : rien à enregistrer. Call step_summary again with the corrected « summary » and "
                "« audio », then ask the step gate again.")
    if answer is None or answer == GATE_ACCEPT:
        return (f"✗ « gate » must be « {GATE_BACK} » or « {GATE_PAUSE} » ; for « {GATE_ACCEPT} », call card_done "
                "with « gate ».")
    logged = _gate_log(root, phase, key, "", gate.strip(), note)
    noted = card_action(root, phase, "card_note", key,
                        f"Passage refusé : {gate.strip()}" + (f" — {note}" if note else ""))
    nxt = ("Redo what the user asked in this step, then ask the step gate again." if answer == GATE_BACK
           else "Pause: save_state with « pause »: true, then follow « Pause et reprise ».")
    return f"✓ {answer}. {logged} {noted}\n{nxt}"


def _step_number(root: Path, phase: int, key: str) -> tuple[int, str] | None:
    """(number on the board, title) of a step of the phase, counted from 1; None when it is not there."""
    cards = _board_cards(root, phase)
    if cards is None:
        cards = _phase_cards(phase)
    for number, card in enumerate(cards, 1):
        if card.get("key") == key:
            return number, str(card.get("title") or key)
    return None


def record_step_audio(root: Path, phase: int, key: str, text: str) -> str:
    """Record what was done in a step as speech: <phase folder>/audio/<NN>-<key>.mp3 and its .txt."""
    text = (text or "").strip()
    if not text:
        return "⚠ Pas de résumé audio : « audio » est vide."
    step = _step_number(root, phase, key)
    if step is None:
        return f"✗ La phase {phase} n'a pas d'étape « {key} »."
    number, title = step
    spoken = (f"Projet {_project_name(root)}. Phase {phase}, {_phase_name(phase)}. "
              f"Étape {number}, {title.rstrip('.')}.\n\n{text}")
    try:
        from . import step_audio
    except ImportError:
        import step_audio  # type: ignore[no-redef]
    return step_audio.record(root / PHASE_FOLDERS[phase - 1], number, key, spoken)


def steps_without_summary(root: Path, phase: int) -> list[dict[str, Any]]:
    """The finished steps of the phase that lack their written or their spoken summary."""
    try:
        from . import step_audio
    except ImportError:
        import step_audio  # type: ignore[no-redef]
    cards = _board_cards(root, phase) or []
    folder = root / PHASE_FOLDERS[phase - 1]
    return [c for n, c in enumerate(cards, 1)
            if c.get("status") == "done" and c.get("key") and (
                step_audio.existing(folder, n, c["key"]) is None  # a renumbered step keeps its files: its key is unique
                or not any((folder / "audio").glob(f"[0-9][0-9]-{c['key']}{SUMMARY_SUFFIX}")))]


def _complete_card(root: Path, phase: int, key: str, summary: str = "") -> str:
    slug = _board_slug_for(_project_name(root), phase)
    try:
        from . import uqac_kanban
        return uqac_kanban.done(slug, key, summary)
    except ImportError:
        pass
    except Exception as exc:
        if type(exc).__name__ != "KanbanUnavailable":
            return f"✗ Could not complete « {key} »: {exc}"
    title = next((c["title"] for c in _phase_cards(phase) if c["key"] == key), None)
    if title is None:
        return f"✗ Phase {phase} has no card « {key} ». Its cards: {', '.join(c['key'] for c in _phase_cards(phase))}."
    code, out = _run_hermes(["kanban", "--board", slug, "list", "--json"], CONFIG_TIMEOUT_S)
    tasks = _json_list(code, out, f"Cartes du tableau « {slug} »")
    task = next((t for t in tasks if t.get("title") == title and t.get("status") != "archived"), None)
    if task is None:
        return f"✗ No card « {title} » on the board « {slug} »."
    if task.get("status") == "done":
        return f"✓ « {title} » was already done."
    code, out = _run_hermes(["kanban", "--board", slug, "complete", str(task["id"]),
                             "--result", summary or "Terminé"], CONFIG_TIMEOUT_S)
    return f"✓ « {title} » is done." if code == 0 else f"✗ Could not complete « {title} » (exit {code}):\n{_tail(out, 4)}"


def _title_slug(title: str) -> str:
    """« Évaluation de VMware » → « Evaluation-VMware »: ASCII words joined by « - », short words dropped."""
    plain = unicodedata.normalize("NFKD", title).encode("ascii", "ignore").decode()
    words = [w for w in re.split(r"[^A-Za-z0-9]+", plain) if w]
    kept = [w for w in words if len(w) > 3 or w.isupper() or w.isdigit()] or words
    return "-".join(kept[:5]) or "Fiche"


def _is_agent_row(row: Any, actor: str = "acteur") -> bool:
    return isinstance(row, dict) and "agent" in str(row.get(actor) or "").lower()


def _number_version(fiche: dict, last_file: int, actor: str = "acteur", text: str = "action") -> tuple[int, dict]:
    """The version this write produces, and the fiche with its history numbered to match.

    The version follows the last one written to the project (a file) and the last one in the history. A fiche
    taken from the STI system has rows without a version: that fiche is V1, so its rows get « V1 » and the
    first version written by the agent is V2. The agent's row for this write (the last row, whose actor is
    the agent) gets this version, in its version column and in its text; it is added when missing."""
    given = fiche.get("historique") or []
    rows = [dict(r) for r in given if isinstance(r, dict)] if isinstance(given, (list, tuple)) else []
    if not isinstance(given, (list, tuple)) or len(rows) < len(given):
        warn("historique : des lignes mal formées sont absentes du document")
    own = rows.pop() if rows and _is_agent_row(rows[-1], actor) else None
    previous = [int(m.group(1)) for r in rows if (m := re.fullmatch(r"\s*V(\d+)\s*", str(r.get("version") or ""), re.I))]
    unnumbered = [r for r in rows if not str(r.get("version") or "").strip() or str(r.get("version")).strip() in ("—", "-")]
    if unnumbered and not previous and not last_file:
        for r in unnumbered:  # the rows of the original STI fiche
            r["version"] = "V1"
        previous = [1]
    version = max([last_file, *previous]) + 1
    tag = f"V{version}"
    today = f"{datetime.now():%d/%m/%Y}"
    if own is None:
        own = {actor: "agent uqac", text: f"Rédaction de la version {tag} par l'agent uqac", "date": today}
    own["version"] = tag
    own[text] = re.sub(r"\bV\d+\b", tag, str(own.get(text) or "")) or f"Rédaction de la version {tag}"
    own["date"] = own.get("date") or today
    return version, {**fiche, "historique": [*rows, own]}


def write_fiche(root: Path, fiche: Any, short_title: str = "") -> str:
    """Fill the Word template of the fiche d'initiative and save it as the next version in 1-fiche-initiative/."""
    from . import fiche_docx
    if isinstance(fiche, str):
        try:
            fiche = json.loads(fiche)
        except ValueError as exc:
            warn("« fiche » n'est pas du JSON valide", exc)
            fiche = None
    if not isinstance(fiche, dict) or not fiche:
        return ("✗ « fiche » must be an object with the fields of the fiche: "
                + ", ".join(fiche_docx.FIELDS) + ", historique.")
    unknown = sorted(set(fiche) - set(fiche_docx.FIELDS) - {"historique"})
    folder = root / PHASE_FOLDERS[0]
    versions = [int(m.group(1)) for f in folder.glob("FI_*_V*.*")
                if (m := re.search(r"_V(\d+)\.(?:docx|md)$", f.name, re.I))]
    version, fiche = _number_version(fiche, max(versions, default=0))
    name = f"FI_{datetime.now():%Y%m%d}_{_title_slug(short_title or str(fiche.get('titre') or ''))}_V{version}.docx"
    try:
        out = fiche_docx.fill(fiche, folder / name)
    except (OSError, KeyError, ValueError) as exc:
        return f"✗ Could not write the Word fiche: {exc}"
    return (f"✓ Fiche d'initiative V{version} saved (Word): {out}\nLink: [{out.name}]({out.as_uri()})"
            + (f"\n⚠ Ignored fields (not in the template): {', '.join(unknown)}." if unknown else "")
            + compare_with_previous(out) + _review_reminder(deliverable("fiche")))


# --- What changed since the previous version --------------------------------------------------------------------
def compare_with_previous(new: Path) -> str:
    """After a new version: its comparison copy with the version before, and the lines that tell the agent. The new
    version is saved already: a comparison that fails is told, and stops nothing."""
    from . import docx_compare
    try:
        old = docx_compare.previous(new)
        if old is None:
            return ""
        out = docx_compare.copy_path(old, new)
        found = docx_compare.compare(old, new, out)
    except Exception as exc:  # noqa: BLE001 — see above
        warn(f"La copie de comparaison de {new.name} n'a pas pu être faite", exc)
        return ""
    if not any(found.values()):
        return f"\nThe text is the same as in {old.name}: no comparison copy. Tell the user nothing changed."
    return (f"\n✓ Comparison copy (Word, tracked changes since {old.name}): {docx_compare.summary(found)}."
            f"\nComparison link: [{out.name}]({out.as_uri()}) — give it to the user beside the document's link: they read "
            "only what changed, and may comment in either file.")


def compare_versions(root: Path, phase: int, wanted: str = "", kind: str = "") -> str:
    """Two versions of a phase's deliverable compared on demand: « 1-3 », default the latest with the one before."""
    from . import docx_compare
    item = deliverable(kind, phase)
    if item is None:
        return "✗ « document » must be one of: " + ", ".join(d.kind for d in DELIVERABLES) + "."
    found = docx_compare.versions(root / PHASE_FOLDERS[item.phase - 1], item.code)
    if len(found) < 2:
        return f"✗ « {item.label} » has no two versions to compare."
    numbers = [int(n) for n in re.findall(r"\d+", wanted)]
    if not numbers:
        numbers = sorted(found)[-2:]
    if len(numbers) != 2 or numbers[0] == numbers[1] or any(n not in found for n in numbers):
        return f"✗ « versions » must be two of the versions there: {', '.join(f'V{n}' for n in sorted(found))} (e.g. « 1-2 »)."
    old, new = found[min(numbers)], found[max(numbers)]
    try:
        out = docx_compare.ensure(new, old)
    except PermissionError:
        return "✗ Word holds one of the versions: ask the user to save and close it, then compare again."
    except Exception as exc:  # noqa: BLE001 — a file that is not a readable Word document
        return f"✗ Could not compare {old.name} and {new.name}: {exc}"
    if out is None:
        return f"✓ {old.name} and {new.name} have the same text: no comparison copy."
    return f"✓ Comparison copy (Word, tracked changes since {old.name}): {out}\nLink: [{out.name}]({out.as_uri()})"


# --- The documents of phases 4 to 6: made by the agent (python-docx), numbered and kept by the plugin ---------------
def save_document(root: Path, kind: str, path: str, short_title: str = "") -> str:
    """``save_document``: keep a Word file the agent made as the next version of a deliverable of phases 4 to 6. Without
    « path »: the version to write in it."""
    from . import docx_compare, fiche_docx
    item = deliverable(kind)
    if item is None or kind not in SAVED_KINDS:
        return "✗ « document » must be one of: " + ", ".join(SAVED_KINDS) + "."
    folder = root / PHASE_FOLDERS[item.phase - 1]
    found = docx_compare.versions(folder, item.code)
    number = max(found, default=0) + 1
    title = _title_slug(short_title) if short_title.strip() else ""
    if not title and found:  # the same title as the version before
        title = re.sub(rf"^{re.escape(item.code)}_\d+_|_V\d+\.docx$", "", found[max(found)].name)
    if not path.strip():
        return (f"✓ Next version of « {item.label} »: V{number}. Write « V{number} » in its « Version » row and its history, save it "
                "outside the project, then call save_document again with « path »"
                + ("" if title else " and « short_title » (2 to 4 words)") + ".")
    source = _given_path(path)
    if not source.is_file() or source.suffix.lower() != ".docx":
        return f"✗ No Word file (.docx) at {source}."
    if source.resolve().is_relative_to(root.resolve()):
        return "✗ Make the file outside the project folder (your scratch folder): save_document names it and copies it in."
    if not title:
        return "✗ « short_title » is required for the first version: 2 to 4 words."
    try:
        text = fiche_docx.read(source)
    except Exception as exc:  # noqa: BLE001 — not a readable Word document
        return f"✗ {source.name} is not a readable Word document: {exc}"
    if not re.search(rf"\bV{number}\b", text):
        return f"✗ The document does not say « V{number} », the version it will have: correct it, then save it again. Nothing saved."
    out = folder / f"{item.code}_{datetime.now():%Y%m%d}_{title}_V{number}.docx"
    try:
        folder.mkdir(parents=True, exist_ok=True)
        with source.open("rb") as src, out.open("xb") as dst:  # never over another file
            shutil.copyfileobj(src, dst)
    except OSError as exc:
        return f"✗ {out.name} not saved: {exc}"
    return (f"✓ {item.label} V{number} saved (Word): {out}\nLink: [{out.name}]({out.as_uri()})" + compare_with_previous(out)
            + _review_reminder(item))


# --- A second pair of eyes: a sub-agent reads each deliverable before the user does -------------------------------------
REVIEW_THEME = "Relecture-independante"
REVIEW_LEVELS = ("bloquant", "à corriger", "mineur")
REVIEW_RULE = ("Independent review: before you ask the user to approve a deliverable, call independent_review with « document »: "
               "it returns a brief. Pass it word for word as « context » to delegate_task (one task, goal « Relire ce livrable "
               "sans le modifier »), and end your turn until its answer comes back. Check each finding in the files yourself, "
               "then record them all with independent_review and « findings » (an empty list when there is none), each with your "
               "« decision ». Correct what is certain in one new version, and tell the user in the approval question what is left "
               "for them to decide. One review per deliverable and round of work: a version that only corrects its findings is "
               "not reviewed again. If delegate_task is not available, say so to the user and go on without the review.")


def _review_reminder(item: Deliverable) -> str:
    return (f"\nBefore the user is asked to approve it: independent_review with « document » = « {item.kind} » "
            "(unless this version only corrects the findings of a review).") if item.step else ""


def independent_review(root: Path, kind: str, phase: int, findings: Any = None) -> str:
    """``independent_review``: the brief of the sub-agent that reads the latest version of a deliverable; with
    « findings », what it found and what was decided, kept in the phase's userreference/."""
    item = deliverable(kind, phase)
    if item is None:
        return "✗ « document » must be one of: " + ", ".join(d.kind for d in DELIVERABLES) + "."
    path = latest_deliverable(root, item)
    if path is None:
        return f"✗ « {item.label} » is not written yet."
    ref = root / PHASE_FOLDERS[item.phase - 1] / USER_REF
    if findings is None:
        earlier = [f for d in DELIVERABLES if d is not item and d.phase <= item.phase and (f := latest_deliverable(root, d))]
        lines = [f"Tu relis « {item.label} » du projet UQAC « {_project_name(root)} » avant que l'usager l'approuve. Tu ne l'as "
                 "pas écrit : cherche ce qui est faux, pas ce qui est bien. Réponds en français.",
                 "", "LECTURE SEULE : ne modifie, ne crée et ne supprime aucun fichier ; n'appelle aucune action qui écrit "
                 "(write_*, save_*, card_*, step_summary, start_phase…).",
                 "", "Document à relire :", f"- {path}", "", "Ce qui fait foi (lis-le en entier) :",
                 *(f"- {f}" for f in earlier), f"- les questions et réponses et les notes : {ref}",
                 f"- les documents donnés par l'usager : {root / PHASE_FOLDERS[item.phase - 1] / USER_FILES}",
                 "", "Lis un .docx avec `uqac_project` {\"action\": \"read_document\", \"project\": "
                 f"{json.dumps(str(root), ensure_ascii=False)}, \"path\": <chemin>}}.",
                 "", "Cherche :",
                 "1. Un fait, un nom, une date ou un chiffre qu'aucune source ne donne, écrit comme s'il était établi (« À "
                 "préciser », « déduit » ou « hypothèse » : correct).",
                 "2. Une contradiction avec les documents qui font foi, ou entre deux endroits du document.",
                 "3. Un total, un écart ou un pourcentage faux : refais les calculs avec un outil.",
                 "4. Une décision ou une réponse de l'usager oubliée ou déformée.",
                 "5. Une section vide, un critère qu'on ne peut pas vérifier, une phrase incompréhensible.",
                 "", "Rends seulement une liste, le plus grave d'abord : niveau (" + ", ".join(REVIEW_LEVELS) + "), endroit "
                 "(section), problème, preuve (fichier et passage). Ne signale ni le style ni ce dont tu n'as pas la preuve. "
                 "Rien trouvé : dis-le."]
        return "Brief for delegate_task, to pass word for word as « context »:\n-----\n" + "\n".join(lines) + "\n-----\n" + REVIEW_RULE
    if isinstance(findings, str):
        try:
            findings = json.loads(findings)
        except ValueError:
            findings = None
    if not isinstance(findings, list) or not all(isinstance(f, dict) for f in findings):
        return "✗ « findings » must be a list of {level, where, problem, decision}; [] when nothing was found."
    line = lambda f, name: " ".join(str(f.get(name) or "").split())
    if any(line(f, "level") not in REVIEW_LEVELS or not line(f, "problem") or not line(f, "decision") for f in findings):
        return ("✗ Each finding needs « level » (" + ", ".join(REVIEW_LEVELS) + "), « problem » and « decision » (what you "
                "corrected, what the user must decide, or why it is not a problem). Nothing saved.")
    out = ref / f"{datetime.now():%Y%m%d}_{item.code}_{REVIEW_THEME}.md"
    text = [f"## {path.name} — {datetime.now():%d/%m/%Y %H:%M}", ""]
    text += [f"- **{line(f, 'level')}** · {line(f, 'where') or 'document'} : {line(f, 'problem')}\n  - Décision : {line(f, 'decision')}"
             for f in findings] or ["Aucun problème trouvé."]
    try:
        ref.mkdir(parents=True, exist_ok=True)
        head = "" if out.is_file() else f"# {item.label} : relecture indépendante\n\nProjet : {_project_name(root)}\n\n"
        with out.open("a", encoding="utf-8") as fh:
            fh.write(head + "\n".join(text) + "\n\n")
    except OSError as exc:
        return f"✗ Relecture non enregistrée ({exc})."
    return f"✓ Independent review recorded, {len(findings)} finding(s): {out.relative_to(root).as_posix()}"


def _comparison_notes(new: Path) -> list[tuple[Path, dict[str, Any]]]:
    from . import docx_compare
    return docx_compare.notes(new, lambda copy, exc: warn(docx_compare.UNREADABLE.format(copy.name), exc))


def _comparison_report(new: Path) -> str:
    """The user's comments and edits in the comparison copies of this version, for read_fiche."""
    lines = []
    for copy, found in _comparison_notes(new):
        lines += ["", "", f"# Copie de comparaison : {copy.name}",
                  "The user wrote in this copy: treat it like the document's own comments, and tell them you read it there."]
        if found["comments"]:
            lines += ["", found["report"]]
        if found["edits"]:
            lines += ["", f"## Texte changé ou changement refusé dans la copie ({len(found['edits'])})",
                      "(official text → text of the copy; confirm each with the user before applying it)",
                      *(f"- {e}" for e in found["edits"][:40])]
            if len(found["edits"]) > 40:
                lines.append(f"- … et {len(found['edits']) - 40} autre(s)")
    return "\n".join(lines)


SOURCEBOOK_LINE = "Notebook SourceBook"


def _sourcebook_modules() -> tuple[Any, Any] | None:
    """SourceBook's store and ingest modules, as Hermes loaded the plugin in this process
    (hermes_plugins.sourcebook, or hermes_plugins.sourcebook__home_<digest> for another Hermes home); None when the
    plugin is not loaded (missing or off)."""
    for name, module in list(sys.modules.items()):
        m = re.fullmatch(r"(hermes_plugins\.sourcebook(?:__home_\w+)?)\.core\.store", name)
        if m and module is not None and f"{m.group(1)}.core.ingest" in sys.modules:
            return module, sys.modules[f"{m.group(1)}.core.ingest"]
    return None


def project_notebook(root: Path) -> str:
    """The id of the project's SourceBook notebook (« Notebook SourceBook : nb_… » in AGENTS.md), or ""."""
    text = _read_text(root / "AGENTS.md")
    m = re.search(rf"(?m)^{SOURCEBOOK_LINE}\s*:\s*(nb_[\w-]+)", text)
    return m.group(1) if m else ""


def create_sourcebook(root: Path) -> str:
    """Phase 2, first step: the project's SourceBook notebook, the reference of the whole project. Creates it once
    (« UQAC · <projet> »), writes its id in AGENTS.md, and adds the project's documents to its sources: the latest
    fiche d'initiative, the questions and answers and notes of every phase, and every document the user gave.
    Run again, it keeps the notebook and adds only what is new or changed. The web research is the agent's next
    call: sourcebook_deep_research on this notebook."""
    modules = _sourcebook_modules()
    if modules is None:
        return ("✗ The SourceBook plugin is not loaded for this agent: tell the user to type /uqac init (it turns "
                "sourcebook on), then to restart Hermes, and continue without it meanwhile.")
    store, ingest = modules
    name = _project_name(root)
    nb_id, created = project_notebook(root), False
    if nb_id:
        try:
            store.get_notebook(nb_id)
        except Exception as exc:  # deleted in SourceBook: make a new one
            warn(f"Le notebook SourceBook {nb_id} est introuvable : un nouveau est créé", exc)
            nb_id = ""
    if not nb_id:
        try:
            nb_id = store.create_notebook(f"UQAC · {name}", icon="book-open")["id"]
        except Exception as exc:
            return f"✗ SourceBook could not create the notebook: {exc}"
        created = True
        path = root / "AGENTS.md"
        text = path.read_text(encoding="utf-8")
        line = f"{SOURCEBOOK_LINE} : {nb_id} (« UQAC · {name} »)"
        if re.search(rf"(?m)^{SOURCEBOOK_LINE}\s*:", text):
            text = re.sub(rf"(?m)^{SOURCEBOOK_LINE}\s*:.*$", lambda _m: line, text, count=1)
        else:
            text = re.sub(r"(?m)^(Tableau kanban : .*)$", lambda m: f"{m.group(1)}\n{line}", text, count=1)
            if line not in text:
                text = text.replace("\n\n", f"\n{line}\n\n", 1)
        path.write_text(text, encoding="utf-8")
    try:
        before = len(store.list_sources(nb_id))
    except Exception as exc:
        warn(f"Sources du notebook SourceBook {nb_id} illisibles", exc)
        before = 0
    paths: list[Path] = []
    fiche = _latest_fiche(root)
    if fiche:
        paths.append(fiche)
    for folder in PHASE_FOLDERS:
        for sub in ("userreference", "userfileinput"):
            if (root / folder / sub).is_dir() and any((root / folder / sub).iterdir()):
                paths.append(root / folder / sub)
    read: list[str] = []
    skipped: list[str] = []
    errors: list[str] = []
    for target in paths:
        try:
            res = ingest.ingest_local_path(nb_id, str(target), max_files=300)
        except Exception as exc:
            errors.append(f"{target.name}: {exc}")
            continue
        read += [str(s.get("title") or "") for s in res.get("added", [])]
        skipped += [str(x) for x in res.get("skipped", [])]
        errors += [str(x) for x in res.get("errors", [])]
    try:
        count = len(store.list_sources(nb_id))
    except Exception as exc:
        warn(f"Sources du notebook SourceBook {nb_id} illisibles", exc)
        count = before + len(read)
    lines = [f"✓ SourceBook notebook {'created' if created else 'kept'}: {nb_id} (« UQAC · {name} »), "
             f"{count} source(s). Its id is in AGENTS.md (« {SOURCEBOOK_LINE} »): use it for the rest of the project.",
             f"- Project documents read: {len(read)} ; new sources in the notebook: {max(0, count - before)}"
             + (f" ({', '.join(read[:12])}{'…' if len(read) > 12 else ''})" if read else "")]
    if skipped:
        lines.append(f"⚠ Skipped, type SourceBook does not read (tell the user): {len(skipped)} — " + "; ".join(skipped))
    if errors:
        lines.append(f"⚠ Not read (tell the user): {len(errors)} — " + "; ".join(errors))
    objective = _project_objective(fiche)
    if objective:
        lines += ["", "## The project's objective (from the fiche) — derive the research subjects from it", objective]
    lines.append(f"Next: one sourcebook_deep_research (depth « deep ») with notebook « {nb_id} » for EACH subject "
                 "related to the project's objective (see the skill dossier-opportunite, step 1).")
    return "\n".join(lines)


def solution_notebooks(root: Path) -> list[tuple[str, str]]:
    """(solution, nb_…) of each solution's SourceBook notebook, from the lines « Notebook SourceBook solution
    « <solution> » : nb_… » of AGENTS.md, in their order."""
    text = _read_text(root / "AGENTS.md")
    return re.findall(rf"(?m)^{SOURCEBOOK_LINE} solution « (.+?) » : (nb_[\w-]+)", text)


def create_solution_sourcebook(root: Path, solution: str) -> str:
    """Phase 2, options: one SourceBook notebook per proposed solution (« UQAC · <projet> · <solution> »), its
    reference and documentation. Created once per solution (the line « Notebook SourceBook solution « <solution> » :
    nb_… » in AGENTS.md), with the project's état de l'art and options as context; the web research is the agent's
    next call: sourcebook_deep_research on this notebook."""
    solution = " ".join(str(solution or "").split()).strip(" «»\"'")
    if not solution:
        return "✗ « solution » is required: the name of the solution, as in the options (e.g. « LIMS infonuagique du marché »)."
    modules = _sourcebook_modules()
    if modules is None:
        return ("✗ The SourceBook plugin is not loaded for this agent: tell the user to type /uqac init (it turns "
                "sourcebook on), then to restart Hermes, and continue without it meanwhile.")
    store, ingest = modules
    name = _project_name(root)
    known = next(((sol, nb) for sol, nb in solution_notebooks(root) if sol.casefold() == solution.casefold()), None)
    solution, nb_id = known if known else (solution, "")
    created = False
    if nb_id:
        try:
            store.get_notebook(nb_id)
        except Exception as exc:  # deleted in SourceBook: make a new one
            warn(f"Le notebook SourceBook {nb_id} est introuvable : un nouveau est créé", exc)
            nb_id = ""
    if not nb_id:
        title = f"UQAC · {name} · {solution}"
        try:
            nb_id = store.create_notebook(title[:160], icon="book-open")["id"]
        except Exception as exc:
            return f"✗ SourceBook could not create the notebook: {exc}"
        created = True
        path = root / "AGENTS.md"
        text = path.read_text(encoding="utf-8")
        pattern = rf"(?m)^{SOURCEBOOK_LINE} solution « {re.escape(solution)} » : .*$"
        line = f"{SOURCEBOOK_LINE} solution « {solution} » : {nb_id}"
        if re.search(pattern, text, re.I):
            text = re.sub(pattern, lambda _m: line, text, count=1, flags=re.I)
        else:
            last = list(re.finditer(rf"(?m)^{SOURCEBOOK_LINE}.*$", text)) or list(re.finditer(r"(?m)^Tableau kanban : .*$", text))
            if last:
                end = last[-1].end()
                text = text[:end] + "\n" + line + text[end:]
            else:
                text = text.replace("\n\n", f"\n{line}\n\n", 1)
        path.write_text(text, encoding="utf-8")
    context = []
    ref = root / PHASE_FOLDERS[1] / "userreference"
    for pattern in ("*_DO_Etat-de-l-art.md", "*_DO_Options.md"):
        found = sorted(ref.glob(pattern)) if ref.is_dir() else []
        if found:
            context.append(found[-1])
    errors = []
    for target in context:
        try:
            ingest.ingest_local_path(nb_id, str(target))
        except Exception as exc:
            errors.append(f"{target.name}: {exc}")
    try:
        count = len(store.list_sources(nb_id))
    except Exception as exc:
        warn(f"Sources du notebook SourceBook {nb_id} illisibles", exc)
        count = len(context)
    lines = [f"✓ SourceBook notebook of the solution « {solution} » {'created' if created else 'kept'}: {nb_id} "
             f"(« UQAC · {name} · {solution} »), {count} source(s); its line is in AGENTS.md.",
             f"- Context added: {', '.join(t.name for t in context) or 'none yet (état de l’art and options files)'}"]
    if errors:
        lines.append("⚠ Not read (tell the user): " + "; ".join(errors))
    lines.append(f"Next: sourcebook_deep_research (depth « deep ») with notebook « {nb_id} » on this solution "
                 "(see the skill dossier-opportunite, step 4), then cite this notebook in the options.")
    others = [f"« {sol} » ({nb})" for sol, nb in solution_notebooks(root) if nb != nb_id]
    if others:
        lines.append("Other solutions' notebooks: " + ", ".join(others))
    return "\n".join(lines)


# --- SourceBook: one notebook per phase ------------------------------------------------------------------------
# Each phase has its own SourceBook notebook, « UQAC · <projet> · <N> · <phase> » (line « Notebook SourceBook phase
# N : nb_… » in AGENTS.md): the phase's reference documents (userfileinput/), its questions and answers and notes
# (userreference/), its deliverable, and every web reference found during the phase. The web references are listed
# in <phase>/userreference/<AAAAMMJJ>_<code>_References-web.md (one line per page: « - [titre](url) — note »); the
# agent records them with « web_refs ». The notebook is made and kept in step by « phase_sourcebook », at the start
# of a phase and after each finished step. The project's notebook (« Notebook SourceBook : … », phase 2) and the
# solutions' notebooks stay as they are.
WEB_REFS_THEME = "References-web"
WEB_REFS_RULE = ("Each phase has its own SourceBook notebook (« Notebook SourceBook phase N » in AGENTS.md): its "
                 "reference documents, questions and answers and deliverable go in it by themselves (at the start of "
                 "the phase and after each card_done; « phase_sourcebook » does it on demand). EVERY web page you find "
                 "during a phase (web search, page read, sourcebook_deep_research results) is recorded at once with "
                 "« web_refs » (« refs »: [{url, title, note}]): it goes in the phase's References-web file and in its "
                 "notebook. Never leave a web reference you used unrecorded.")


def _phase_nb_line(phase: int) -> str:
    return f"{SOURCEBOOK_LINE} phase {phase}"


def phase_notebook(root: Path, phase: int) -> str:
    """The id of the phase's SourceBook notebook (« Notebook SourceBook phase N : nb_… » in AGENTS.md), or ""."""
    text = _read_text(root / "AGENTS.md")
    m = re.search(rf"(?m)^{re.escape(_phase_nb_line(phase))}\s*:\s*(nb_[\w-]+)", text)
    return m.group(1) if m else ""


def _web_refs_file(root: Path, phase: int, create: bool = False) -> Path | None:
    """<phase>/userreference/<AAAAMMJJ>_<code>_References-web.md: the existing one, else (create) today's."""
    folder = root / PHASE_FOLDERS[phase - 1] / USER_REF
    code = PHASE_CODES[phase - 1]
    existing = sorted(folder.glob(f"*_{code}_{WEB_REFS_THEME}.md")) if folder.is_dir() else []
    if existing:
        return existing[0]
    if not create:
        return None
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{datetime.now():%Y%m%d}_{code}_{WEB_REFS_THEME}.md"
    path.write_text(f"# Références web — Phase {phase} · {_phase_name(phase)}\n\nProjet : {_project_name(root)}\n\n"
                    "Chaque page web trouvée pendant la phase ; toutes sont dans le notebook SourceBook de la phase.\n\n",
                    encoding="utf-8")
    return path


def web_refs(root: Path, phase: int) -> list[tuple[str, str, str]]:
    """(title, url, note) of each web reference recorded for the phase, in order."""
    path = _web_refs_file(root, phase)
    if path is None:
        return []
    text = _read_text(path)
    return [(t.strip(), u.strip(), (n or "").strip())
            for t, u, n in re.findall(r"(?m)^- \[(.+?)\]\((https?://\S+)\)(?:\s*—\s*(.*))?$", text)]


def add_web_refs(root: Path, phase: int, refs: Any) -> str:
    """``web_refs``: record the web pages found during the phase (« refs »: [{url, title, note}] or URLs) in its
    References-web file, then add them to the phase's SourceBook notebook. A URL already recorded is skipped."""
    if isinstance(refs, str):
        try:
            refs = json.loads(refs)
        except ValueError:
            refs = [u for u in re.split(r"[\s,]+", refs) if u]
    items = []
    refs = refs if isinstance(refs, list) else [refs]
    for ref in refs:
        ref = {"url": ref} if isinstance(ref, str) else ref if isinstance(ref, dict) else {}
        url = str(ref.get("url") or "").strip()
        if re.match(r"^https?://\S+$", url):
            items.append((" ".join(str(ref.get("title") or "").split()) or url, url, " ".join(str(ref.get("note") or "").split())))
    if not items:
        return "✗ « refs » must list the web pages found: [{\"url\": \"https://…\", \"title\": \"…\", \"note\": \"…\"}]."
    if len(items) < len(refs):
        warn(f"{len(refs) - len(items)} référence(s) web sans adresse valide (http ou https), non enregistrée(s)")
    known = {u.rstrip("/") for _t, u, _n in web_refs(root, phase)}
    new = []
    for title, url, note in items:
        if url.rstrip("/") not in known:
            known.add(url.rstrip("/"))
            new.append((title.replace("]", ")").replace("[", "("), url, note))
    path = _web_refs_file(root, phase, create=True)
    if new:
        with path.open("a", encoding="utf-8") as fh:
            for title, url, note in new:
                fh.write(f"- [{title}]({url})" + (f" — {note}" if note else "") + "\n")
    lines = [f"✓ {len(new)} web reference(s) recorded in {path.relative_to(root).as_posix()}"
             + (f" ({len(items) - len(new)} already there)" if len(items) > len(new) else "") + "."]
    lines.append(sync_phase_sourcebook(root, phase))
    return "\n".join(lines)


def _phase_documents(root: Path, phase: int) -> list[Path]:
    """The files of the phase that go in its notebook: the user's documents, the questions and answers and notes,
    the latest version of each of the phase's deliverables. Word lock files, audio and archives are left out."""
    folder = root / PHASE_FOLDERS[phase - 1]
    files = []
    for sub in (USER_FILES, USER_REF):
        if (folder / sub).is_dir():
            files += sorted(p for p in (folder / sub).rglob("*") if p.is_file() and not p.name.startswith(("~$", ".")))
    return files + [f for d in DELIVERABLES if d.phase == phase and (f := latest_deliverable(root, d))]


def _known_web_source(store: Any, url: str, skip: str) -> tuple[str, str] | None:
    """(title, text) of a URL already read into another UQAC notebook (project, solution or phase): copied, not
    fetched again."""
    try:
        notebooks = store.list_notebooks()
    except Exception as exc:
        warn("Liste des notebooks SourceBook illisible", exc)
        return None
    for nb in notebooks:
        nb_id = str(nb.get("id") or "")
        if nb_id == skip or not str(nb.get("title") or "").startswith("UQAC · "):
            continue
        try:
            for src in store.list_sources(nb_id):
                if str(src.get("origin") or "").rstrip("/") == url.rstrip("/"):
                    text = store.get_source_text(nb_id, src["id"]).get("text") or ""
                    if text.strip():
                        return str(src.get("title") or url), text
        except Exception as exc:
            warn(f"Notebook SourceBook {nb_id} illisible", exc)
    return None


def sync_phase_sourcebook(root: Path, phase: int) -> str:
    """``phase_sourcebook``: the phase's own SourceBook notebook, « UQAC · <projet> · <N> · <phase> », made once (its
    id in AGENTS.md) and brought up to date: every document of the phase (_phase_documents) that is new or changed
    since it was read, and every web reference of its References-web file not yet in it."""
    modules = _sourcebook_modules()
    if modules is None:
        return ("⚠ SourceBook is not loaded for this agent: the phase's notebook is not made (the user types /uqac init, "
                "then restarts Hermes). Continue without it.")
    store, ingest = modules
    name = _project_name(root)
    title = f"UQAC · {name} · {phase} · {_phase_name(phase)}"
    nb_id, created = phase_notebook(root, phase), False
    if nb_id:
        try:
            store.get_notebook(nb_id)
        except Exception as exc:  # deleted in SourceBook: make a new one
            warn(f"Le notebook SourceBook {nb_id} est introuvable : un nouveau est créé", exc)
            nb_id = ""
    if not nb_id:
        try:
            nb_id = store.create_notebook(title[:160], icon="book-open")["id"]
        except Exception as exc:
            return f"⚠ SourceBook could not create the phase's notebook: {exc}"
        created = True
        path = root / "AGENTS.md"
        text = path.read_text(encoding="utf-8")
        line = f"{_phase_nb_line(phase)} : {nb_id} (« {title} »)"
        pattern = rf"(?m)^{re.escape(_phase_nb_line(phase))}\s*:.*$"
        if re.search(pattern, text):
            text = re.sub(pattern, lambda _m: line, text, count=1)
        else:
            last = (list(re.finditer(rf"(?m)^{SOURCEBOOK_LINE}.*$", text))
                    or list(re.finditer(r"(?m)^Tableau kanban : .*$", text)))
            text = (text[:last[-1].end()] + "\n" + line + text[last[-1].end():]) if last else text.replace("\n\n", f"\n{line}\n\n", 1)
        path.write_text(text, encoding="utf-8")
    try:
        sources = store.list_sources(nb_id)
    except Exception as exc:
        warn(f"Sources du notebook SourceBook {nb_id} illisibles", exc)
        sources = []
    read_at = {str(s.get("origin_path") or s.get("origin") or ""): s.get("mtime") for s in sources}
    origins = {str(s.get("origin") or "").rstrip("/") for s in sources}
    added, errors = [], []
    for file in _phase_documents(root, phase):
        resolved = str(file.resolve())
        try:
            if resolved in read_at and read_at[resolved] == file.stat().st_mtime:
                continue  # read, and not changed since
            res = ingest.ingest_local_path(nb_id, resolved)
            added += [file.name for _s in res.get("added", [])]
            errors += [str(x) for x in res.get("errors", [])]
        except Exception as exc:  # a type SourceBook does not read, an empty file…
            errors.append(f"{file.name}: {exc}")
    web_added = []
    for ref_title, url, _note in web_refs(root, phase):
        if url.rstrip("/") in origins:
            continue
        try:
            copy = _known_web_source(store, url, nb_id)
            if copy:
                store.add_source(nb_id, title=ref_title or copy[0], text=copy[1], kind="url", origin=url)
            else:
                ingest.ingest_url(nb_id, url, title=ref_title or None)
            origins.add(url.rstrip("/"))
            web_added.append(ref_title or url)
        except Exception as exc:
            errors.append(f"{url}: {exc}")
    try:
        count = len(store.list_sources(nb_id))
    except Exception as exc:
        warn(f"Sources du notebook SourceBook {nb_id} illisibles", exc)
        count = len(sources) + len(added) + len(web_added)
    out = (f"✓ SourceBook of phase {phase} {'created' if created else 'up to date'}: {nb_id} (« {title} »), "
           f"{count} source(s); added now: {len(added)} document(s), {len(web_added)} web page(s).")
    if errors:
        out += f"\n⚠ Not read (tell the user): {len(errors)} — " + "; ".join(errors)
    return out


def _project_objective(fiche: Path | None, limit: int = 1500) -> str:
    """The fiche's title, desired situation, difficulties and benefits: what the SourceBook research is about."""
    if fiche is None:
        return ""
    from . import fiche_docx
    try:
        text = fiche_docx.read(fiche)
    except Exception as exc:
        warn(f"Fiche d'initiative illisible : {fiche.name}", exc)
        return ""
    body = text.split("## Commentaires (")[0]
    out = []
    m = re.search(r"(?m)^\| Titre \| (.+?) \|$", body)
    if m:
        out.append(f"Titre : {m.group(1)}")
    for heading, label in (("Situation souhaitée", "Situation souhaitée"), ("Difficultés rencontrées", "Difficultés"),
                           ("Êtes-vous en mesure d'identifier des bénéfices", "Bénéfices")):
        m = re.search(rf"(?ms)^### {re.escape(heading)}[^\n]*\n(.*?)(?=^#)", body)
        if m and m.group(1).strip() and m.group(1).strip() != fiche_docx.UNKNOWN:
            part = m.group(1).strip()
            out.append(f"{label} : {part[:limit]}{'…' if len(part) > limit else ''}")
    return "\n".join(out)


def write_dossier(root: Path, dossier: Any, short_title: str = "") -> str:
    """Fill the Word template of the dossier d'opportunité and save it as the next version in
    2-dossier-opportunite/, with the totals of its tables computed here."""
    from . import dossier_docx
    if isinstance(dossier, str):
        try:
            dossier = json.loads(dossier)
        except ValueError as exc:
            warn("« dossier » n'est pas du JSON valide", exc)
            dossier = None
    if not isinstance(dossier, dict) or not dossier:
        return "✗ « dossier » must be an object with the fields of the dossier: " + ", ".join(dossier_docx.FIELDS) + "."
    unknown = sorted(set(dossier) - set(dossier_docx.FIELDS))
    folder = root / PHASE_FOLDERS[1]
    versions = [int(m.group(1)) for f in folder.glob("DO_*_V*.docx") if (m := re.search(r"_V(\d+)\.docx$", f.name, re.I))]
    version, dossier = _number_version(dossier, max(versions, default=0), actor="contributeur", text="description")
    dossier = {**dossier, "version": f"V{version}", "statut": dossier.get("statut") or "Brouillon",
               "date": dossier.get("date") or f"{datetime.now():%d/%m/%Y}"}
    name = f"DO_{datetime.now():%Y%m%d}_{_title_slug(short_title or str(dossier.get('titre') or ''))}_V{version}.docx"
    try:
        out = dossier_docx.fill(dossier, folder / name)
    except (OSError, KeyError, ValueError) as exc:
        return f"✗ Could not write the Word dossier: {exc}"
    notes = dossier_docx.check(dossier)
    return (f"✓ Dossier d'opportunité V{version} saved (Word): {out}\nLink: [{out.name}]({out.as_uri()})"
            + (f"\n⚠ Ignored fields (not in the template): {', '.join(unknown)}." if unknown else "")
            + ("\n⚠ À revoir selon le guide du SCT (tell the user, or fix and write again):\n"
               + "\n".join(f"- {n}" for n in notes) if notes else "")
            + compare_with_previous(out) + _review_reminder(deliverable("dossier")))


def write_affaires(root: Path, affaires: Any, short_title: str = "") -> str:
    """Fill the Word template of the dossier d'affaires and save it as the next version in 3-dossier-affaires/,
    with the totals of its tables computed here."""
    from . import affaires_docx
    if isinstance(affaires, str):
        try:
            affaires = json.loads(affaires)
        except ValueError as exc:
            warn("« affaires » n'est pas du JSON valide", exc)
            affaires = None
    if not isinstance(affaires, dict) or not affaires:
        return "✗ « affaires » must be an object with the fields of the dossier: " + ", ".join(affaires_docx.FIELDS) + "."
    unknown = sorted(set(affaires) - set(affaires_docx.FIELDS))
    folder = root / PHASE_FOLDERS[2]
    versions = [int(m.group(1)) for f in folder.glob("DA_*_V*.docx") if (m := re.search(r"_V(\d+)\.docx$", f.name, re.I))]
    version, affaires = _number_version(affaires, max(versions, default=0), actor="contributeur", text="description")
    affaires = {**affaires, "version": f"V{version}", "statut": affaires.get("statut") or "Brouillon",
                "date": affaires.get("date") or f"{datetime.now():%d/%m/%Y}"}
    name = f"DA_{datetime.now():%Y%m%d}_{_title_slug(short_title or str(affaires.get('titre') or ''))}_V{version}.docx"
    try:
        out = affaires_docx.fill(affaires, folder / name)
    except (OSError, KeyError, ValueError) as exc:
        return f"✗ Could not write the Word dossier: {exc}"
    notes = affaires_docx.check(affaires)
    return (f"✓ Dossier d'affaires V{version} saved (Word): {out}\nLink: [{out.name}]({out.as_uri()})"
            + (f"\n⚠ Ignored fields (not in the template): {', '.join(unknown)}." if unknown else "")
            + ("\n⚠ À revoir selon le guide du SCT (tell the user, or fix and write again):\n"
               + "\n".join(f"- {n}" for n in notes) if notes else "")
            + compare_with_previous(out) + _review_reminder(deliverable("affaires")))


RESUME_HEADING = "## Reprise"
RESUME_FIELDS = (("step", "Étape"), ("summary", "Où on en est"), ("pending", "Questions en attente"),
                 ("next", "Prochaine action"))


def read_state(root: Path) -> dict[str, str]:
    """The « ## Reprise » section of the project's AGENTS.md: where the user stopped, as the agent wrote it."""
    text = _read_text(root / "AGENTS.md")
    found = re.search(rf"(?ms)^{re.escape(RESUME_HEADING)}\s*$(.*?)(?=^## |\Z)", text)
    if not found:
        return {}
    labels = {label: key for key, label in RESUME_FIELDS} | {"Mis à jour": "updated", "Phase": "phase"}
    state: dict[str, str] = {}
    key = ""
    for line in found.group(1).strip().splitlines():
        m = re.match(r"^([^:]{2,30}?)\s*:\s*(.*)$", line)
        if m and m.group(1).strip() in labels:
            key = labels[m.group(1).strip()]
            state[key] = m.group(2).strip()
        elif key and line.strip():
            state[key] = (state[key] + "\n" + line.rstrip()).strip()
    return state


def save_state(root: Path, phase: int, values: dict[str, Any]) -> str:
    """Write where the work stands in the « ## Reprise » section of AGENTS.md (replaced each time)."""
    labels = "|".join(re.escape(label) for label in (*(label for _key, label in RESUME_FIELDS), "Mis à jour", "Phase"))

    def text(value: Any) -> str:
        if isinstance(value, (list, tuple)):
            value = "\n".join(f"- {str(v).strip()}" for v in value if str(v or "").strip()) or "aucune"
        value = re.sub(r"(?m)^\s*#+\s*", "", str(value or "").strip())  # a heading would end the section
        return re.sub(rf"(?m)^(?=(?:{labels})\s*:)", "- ", value)  # one of the note's own labels would start a field
    if not text(values.get("step")) or not text(values.get("next")):
        return "✗ save_state needs at least « step » (where the work stands) and « next » (the next action)."
    lines = [RESUME_HEADING, "", f"Mis à jour : {datetime.now():%Y-%m-%d %H:%M}",
             f"Phase : {phase} · {_phase_name(phase)}"]
    for key, label in RESUME_FIELDS:
        value = text(values.get(key)) or ("aucune" if key == "pending" else "")
        if value:
            lines.append(f"{label} :" + ("\n" + value if "\n" in value or value.startswith("- ") else f" {value}"))
    section = "\n".join(lines) + "\n"
    path = root / "AGENTS.md"
    body = path.read_text(encoding="utf-8")
    pattern = re.compile(rf"(?ms)^{re.escape(RESUME_HEADING)}\s*$.*?(?=^## |\Z)")
    body = (pattern.sub(lambda _m: section + "\n", body, count=1) if pattern.search(body)
            else body.rstrip() + "\n\n" + section)
    path.write_text(body.rstrip() + "\n", encoding="utf-8")
    out = [f"✓ Resume note saved in {path} (« {RESUME_HEADING} »)."]
    cards = _board_cards(root, phase)
    current = next((c for c in cards or [] if c.get("current")), None)
    if current is not None:
        comment = "\n".join(line for line in section.splitlines()[2:] if line.strip())
        out.append(card_action(root, phase, "card_note", current["key"], comment))
        if values.get("pause"):
            out.append(card_action(root, phase, "card_wait", current["key"], f"Pause — {text(values.get('step'))}"))
    return "\n".join(out)


def _current_phase_of(root: Path) -> int:
    m = re.search(r"(?m)^Phase courante\s*:\s*(\d+)", _read_text(root / "AGENTS.md"))
    if m and 1 <= int(m.group(1)) <= len(PHASE_FOLDERS):
        return int(m.group(1))
    warn(f"« Phase courante » manque ou est invalide dans {root / 'AGENTS.md'} : la phase 1 est utilisée")
    return 1


def _board_cards(root: Path, phase: int) -> list[dict[str, Any]] | None:
    """The phase's cards in process order (made up to date first: missing steps added, chained), or None
    when the kanban library is not available."""
    try:
        from . import uqac_kanban
        slug = _board_slug_for(_project_name(root), phase)
        uqac_kanban.ensure_board(slug, _phase_cards(phase), lambda c: _card_body(root, phase, c))
        if phase == EXECUTION:
            _add_milestone_steps(root, slug)
        return uqac_kanban.board(slug)
    except Exception as exc:
        warn(f"Tableau kanban de la phase {phase} de « {root.name} » illisible", exc)
        return None


def _board_state(root: Path, phase: int) -> list[tuple[str, str]]:
    """(title, status) of each card of the phase's board, in the order of agents/phases.yaml."""
    slug = _board_slug_for(_project_name(root), phase)
    code, out = _run_hermes(["kanban", "--board", slug, "list", "--json"], CONFIG_TIMEOUT_S)
    tasks = _json_list(code, out, f"Cartes du tableau « {slug} »")
    status = {t.get("title"): t.get("status") for t in tasks if t.get("status") != "archived"}
    return [(c["title"], status.get(c["title"], "absente")) for c in _phase_cards(phase)]


def list_projects() -> str:
    """Every UQAC project known to the agents of this Hermes, most recently changed first."""
    seen: dict[str, tuple[float, str, Path]] = {}
    for agent in existing_agents():
        db = agent.home / "projects.db"
        names = {pid: name for pid, name, _primary in _read_db(db, "SELECT id, name, primary_path FROM projects")}
        rows = (_read_db(db, "SELECT id, primary_path FROM projects WHERE primary_path IS NOT NULL")
                + _read_db(db, "SELECT project_id, path FROM project_folders"))
        for pid, raw in rows:
            name = names.get(pid, "")
            root = _uqac_root(raw)
            if root is None or _norm(root) in seen:
                continue
            try:
                changed = max(f.stat().st_mtime for f in root.rglob("*") if f.is_file())
            except ValueError:
                changed = (root / "AGENTS.md").stat().st_mtime
            seen[_norm(root)] = (changed, name, root)
    if not seen:
        return "No UQAC project in this Hermes. Start one with /uqac newProject, or browse to its folder."
    lines = ["UQAC projects, most recent first:"]
    for i, (changed, name, root) in enumerate(sorted(seen.values(), key=lambda t: -t[0]), 1):
        state = read_state(root)
        phase = _current_phase_of(root)
        where = state.get("step") or "pas de note de reprise"
        lines.append(f"{i}. {name} — phase {phase} · {_phase_name(phase)} — {where} — modifié le "
                     f"{datetime.fromtimestamp(changed):%Y-%m-%d %H:%M}\n   {root}")
    return "\n".join(lines)


def _page_requests(root: Path) -> list[str]:
    """What the user asked for in the UQAC Projets page and is not done yet, for the « resume » report."""
    from . import doc_review
    try:
        waiting = [r for r in doc_review.requests(root, PHASE_FOLDERS) if r["open"]]
    except OSError as exc:
        warn("Les demandes faites dans la page UQAC Projets sont illisibles", exc)
        return []
    if not waiting:
        return []
    lines = ["", f"## Demandes de la page UQAC Projets à traiter ({len(waiting)})",
             "Traite-les d'abord, dans l'ordre, sans demander où reprendre : section « Demandes de la page » de tes "
             "instructions. Après chacune : `page_request_done` avec son « path »."]
    for r in waiting:
        lines += ["", f"### {r['label']} — {r['path']}"]
        item = next((d for d in DELIVERABLES if d.code == r["document"].split("_")[0]), None)
        latest = latest_deliverable(root, item) if item else None
        try:
            same = latest is not None and latest.name == r["document"] and doc_review.fingerprint(latest) == r["sha"]
        except OSError as exc:  # Word holds it
            warn(f"{latest.name} est illisible (ouvert dans Word ?)", exc)
            same = False
        if not same:
            lines.append(f"⚠ {r['document']} a changé depuis cette demande (dernière version : "
                         f"{latest.name if latest else 'aucune'}). " +
                         ("N'enregistre PAS cette approbation : montre le document à jour et redemande."
                          if r["kind"] == "approval" else "Vérifie que la demande s'applique encore."))
        lines.append(re.sub(r"(?m)^#+ ", "", r["text"].split("\n", 2)[-1]).strip())
    return lines


def page_request_done(root: Path, path: str, summary: str) -> str:
    """Close a request the user made in the UQAC Projets page, with what was done."""
    from . import doc_review
    wanted = str(path or "").strip().replace("\\", "/")
    found = next((r for r in doc_review.requests(root, PHASE_FOLDERS)
                  if wanted in (r["path"], r["name"]) or wanted.endswith("/" + r["path"])), None)
    if found is None:
        return "✗ « path » must be a request listed by « resume » (<phase>/userreference/…_Demande-page_<n>.md)."
    if not found["open"]:
        return f"✓ {found['name']} was already closed: {found['status']}."
    if not summary:
        return "✗ « summary »: say in one line, in French, what was done; the user reads it in the page."
    try:
        doc_review.close_request(root / found["path"], "traitée", summary)
    except OSError as exc:
        return f"✗ Could not close {found['name']}: {exc}"
    return f"✓ {found['name']} closed: {summary}"


def project_state(root: Path) -> str:
    """Everything the agent needs to continue a project where the user stopped."""
    phase = _current_phase_of(root)
    folder = root / PHASE_FOLDERS[phase - 1]
    state = read_state(root)
    lines = [f"# Reprise — {_project_name(root)}", f"Dossier : {root}", f"Phase courante : {phase} · {_phase_name(phase)}",
             "Langue : écris toujours à l'usager en français, dans cette conversation aussi."]
    notebook = project_notebook(root)
    lines += [f"Notebook SourceBook du projet : {notebook} (la référence du projet : sourcebook_search avec ce notebook)"
              if notebook else
              "Notebook SourceBook du projet : aucun encore (créé à la première étape de la phase 2, create_sourcebook)"]
    lines += [f"Notebook SourceBook de la solution « {sol} » : {nb}" for sol, nb in solution_notebooks(root)]
    nb_phase = phase_notebook(root, phase)
    lines.append(f"Notebook SourceBook de la phase {phase} : {nb_phase} (ses documents, ses questions et réponses et ses "
                 "références web : sourcebook_search avec ce notebook)" if nb_phase else
                 f"Notebook SourceBook de la phase {phase} : pas encore (« phase_sourcebook » le crée)")
    lines.append("")
    lines.append("## Note de reprise (AGENTS.md)")
    if state:
        lines += [f"- Mis à jour : {state.get('updated', '?')}"]
        lines += [f"- {label} : {state[key]}" for key, label in RESUME_FIELDS if state.get(key)]
    else:
        lines.append("Aucune : reconstruis où on en est à partir des fichiers ci-dessous.")
    lines += _page_requests(root)
    from . import phase_video
    lines += phase_video.resume_lines(root)
    lines += ["", "## Tableau kanban de la phase (les étapes, dans l'ordre du processus)"]
    cards = _board_cards(root, phase)
    if cards is None:
        lines += [f"- {'✓' if st == 'done' else '○'} {title} ({st})" for title, st in _board_state(root, phase)]
    else:
        steps = {c["key"]: c.get("step", "") for c in _phase_cards(phase)}
        marks = {"done": "✓", "blocked": "⏸", "ready": "▶", "todo": "○"}
        for c in cards:
            label = {"done": "terminée", "ready": "étape courante", "blocked": "en attente de l'usager",
                     "todo": "à venir"}.get(c["status"], c["status"])
            line = f"- {marks.get(c['status'], '○')} {c['title']} [{c['key']}] — {label}"
            if c["status"] == "done" and c.get("result"):
                line += f" — {c['result'][:120]}"
            if steps.get(c["key"]):
                line += f" (skill : {steps[c['key']]})"
            lines.append(line)
        current = next((c for c in cards if c.get("current")), None)
        if current is not None:
            lines += ["", f"Étape courante : {current['title']} [{current['key']}]"
                      + (" — en attente de l'usager (card_start pour la reprendre)" if current["status"] == "blocked" else "")]
            lines += [f"  Commentaire : {c}" for c in current.get("comments") or []]
        else:
            lines += ["", "Toutes les étapes de la phase sont terminées."]
    lacking = [f"phase {p} · {c['title']} [{c['key']}]" for p in range(1, phase + 1)
               if _board_slug_for(_project_name(root), p) in _boards() for c in steps_without_summary(root, p)]
    if lacking:
        lines += ["", "Étapes terminées sans résumé écrit ou audio (fais les deux avec step_summary et « phase », à partir de "
                  "leur résultat et des fichiers, sans rien inventer ni rien demander) : " + ", ".join(lacking)]
    untold = [p for p in range(1, phase + 1) if phase_finished(root, p) and not has_phase_summary(root, p)]
    if untold:
        lines += ["", "Phases terminées sans résumé de phase (fais-le avec phase_summary, à partir du livrable et des résumés "
                  "de leurs étapes) : " + ", ".join(f"{p} · {_phase_name(p)}" for p in untold)]
    if not project_goal(root) and _latest_goal_source(root):
        lines += ["", "But du projet : pas encore écrit (fais-le avec project_goal, à partir de la fiche et des documents "
                  "approuvés : une ou deux phrases, sans rien demander)."]
    lines += _facts_state(root, phase)
    lines += ["", f"## Questions et réponses ({folder.name}/{USER_REF}/)"]
    qa_files = sorted((folder / USER_REF).glob("*.md"))
    revue_time = 0.0
    for f in qa_files:
        text = f.read_text(encoding="utf-8", errors="replace")
        rounds = re.findall(r"(?m)^## Ronde (\d+)", text)
        open_count = len(re.findall(r"(?m)^- Réponse : À préciser", text))
        if "Revue-documents" in f.name or "_DO_Analyse" in f.name:
            revue_time = f.stat().st_mtime
            m = re.search(r"(?m)^Documents revus\s*:\s*(.+)$", text)
            lines.append(f"- {f.name} — revue des documents ({m.group(1).strip() if m else 'nombre inconnu'})")
        else:
            lines.append(f"- {f.name} — {len(re.findall(r'(?m)^### Q', text))} question(s)"
                         + (f", dernière ronde {rounds[-1]}" if rounds else "")
                         + (f", {open_count} « À préciser »" if open_count else ""))
    if not qa_files:
        lines.append("Aucun fichier.")
    refs = [f for f in (folder / USER_FILES).rglob("*") if f.is_file() and not f.name.startswith(("~$", "."))] \
        if (folder / USER_FILES).is_dir() else []
    newer = [f for f in refs if revue_time and f.stat().st_mtime > revue_time]
    lines += ["", f"## Documents de référence ({folder.name}/{USER_FILES}/)",
              f"- {len(refs)} document(s)" + (" ; pas encore de revue écrite" if refs and not revue_time else "")]
    lines += [f"- Ajouté après la revue, à revoir : {f.relative_to(folder / USER_FILES)}" for f in newer]
    if phase == EXECUTION:
        names = milestones(root)
        lines += ["", "## Jalons de l'exécution"]
        lines += [f"{n}. {name}" for n, name in enumerate(names, 1)] or ["Pas encore enregistrés (action « milestones »)."]
        if _tasks_slug(root) in _boards():
            lines += ["", "## Tâches de l'exécution", task_board(root, None).removeprefix("✓ ")]
    for item in (d for d in DELIVERABLES if d.phase == phase):
        fiche = latest_deliverable(root, item)
        lines += ["", f"## {item.label} (Word)"]
        if fiche is None:
            lines.append("Pas encore rédigée.")
        else:
            try:
                with zipfile.ZipFile(fiche) as z:
                    comments = len(re.findall(r"<w:comment\b", z.read("word/comments.xml").decode("utf-8", "replace"))) \
                        if "word/comments.xml" in z.namelist() else 0
            except (OSError, zipfile.BadZipFile) as exc:
                warn(f"Commentaires Word illisibles dans {fiche.name} (ouvert dans Word ?)", exc)
                comments = None
            lines.append(f"- Dernière version : {fiche.name}" + (
                " — commentaires Word non lus" if comments is None else
                f" — {comments} commentaire(s) Word à traiter" if comments else " — aucun commentaire Word"))
            lines += [f"- Copie de comparaison {copy.name} — {found['comments']} commentaire(s) Word et {len(found['edits'])} "
                      "texte(s) changé(s) à traiter" for copy, found in _comparison_notes(fiche)]
    return "\n".join(lines)


_UNREADABLE = {".exe", ".dll", ".zip", ".7z", ".rar", ".iso", ".msi", ".bin", ".dat", ".db", ".mp3", ".mp4",
               ".mov", ".avi", ".wav"}
_IMAGES = {".png", ".jpg", ".jpeg", ".gif", ".bmp", ".tif", ".tiff", ".webp", ".heic"}


def list_references(root: Path, phase: int) -> str:
    """Every document the user gave for the phase (its userfileinput/ folder, subfolders included): the list the
    agent must review in full before asking any question."""
    folder = root / PHASE_FOLDERS[phase - 1] / USER_FILES
    files = sorted(f for f in folder.rglob("*") if f.is_file()
                   and not f.name.startswith(("~$", ".")) and f.name.lower() != "thumbs.db") if folder.is_dir() else []
    if not files:
        return f"No reference document in {folder}."
    lines = [f"{len(files)} reference document(s) in {folder} — review every one before asking any question:"]
    for i, f in enumerate(files, 1):
        ext = f.suffix.lower()
        size = f.stat().st_size
        note = (" — not a document: note it, do not read it" if ext in _UNREADABLE
                else " — image: look at it (vision) if you can, else note it" if ext in _IMAGES else "")
        lines.append(f"{i}. {f.relative_to(folder)} ({ext[1:] or 'no extension'}, {max(1, size // 1024)} KB){note}")
    return "\n".join(lines)


def _latest_fiche(root: Path) -> Path | None:
    found = [(int(m.group(1)), f) for f in (root / PHASE_FOLDERS[0]).glob("FI_*_V*.docx")
             if (m := re.search(r"_V(\d+)\.docx$", f.name, re.I))]
    return max(found)[1] if found else None


def _project_path(root: Path, path: str) -> Path:
    """A document's path as given: full, or from the project's folder."""
    inside = root / str(path or "").strip().strip('"')
    return inside if os.path.lexists(inside) else root / _given_path(path)


def read_fiche(root: Path, path: str = "", phase: int = 1, kind: str = "") -> str:
    """A deliverable as the user left it in Word (the one named *kind*, else the phase's main one, or the file at
    *path*): its text, their comments and their tracked changes."""
    from . import fiche_docx
    item = deliverable(kind, phase)
    if item is None:
        return "✗ « document » must be one of: " + ", ".join(d.kind for d in DELIVERABLES) + "."
    target = _project_path(root, path) if path.strip() else latest_deliverable(root, item)
    if target is None or not target.is_file():
        where = f"{PHASE_FOLDERS[item.phase - 1]}/"
        return f"✗ No Word document found{f' at {target}' if target else ' in ' + where}."
    from . import docx_compare
    if target.parent.name == docx_compare.FOLDER:  # a comparison copy: its version, with what the user wrote in the copy
        official = next((f for f in docx_compare.versions(target.parent.parent, target.name.split("_")[0]).values()
                         if target in docx_compare.copies(f)), None)
        if official is None:
            return f"✗ The version {target.name} was made for is no longer in {target.parent.parent.name}/."
        target = official
    note = ""
    if any((f.parent / ("~$" + f.name[2:])).exists() for f in (target, *docx_compare.copies(target))):
        note = ("⚠ The document is open in Word: changes not saved yet are not in this report. Ask the user to "
                "save it (Ctrl+S) if they are not sure.\n\n")
    try:
        return note + fiche_docx.read(target) + _comparison_report(target)
    except PermissionError:
        return f"✗ Word holds {target.name}: ask the user to save and close it, then read it again."
    except (OSError, KeyError, ValueError) as exc:
        return f"✗ Could not read {target.name}: {exc}"


def open_file(root: Path, path: str) -> str:
    """Open a document of the project with its default app (Word for a .docx), on this computer."""
    target = _project_path(root, path)
    try:
        target = target.resolve(strict=True)
        target.relative_to(root.resolve())
    except (OSError, ValueError):
        return f"✗ « path » must be an existing file inside the project {root}."
    if not target.is_file():
        return f"✗ {target} is not a file."
    try:
        if sys.platform == "win32":
            os.startfile(str(target))  # noqa: S606 — the user's own document, with its default app
        else:
            subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", str(target)])
    except OSError as exc:
        return f"✗ Could not open {target}: {exc}"
    return f"✓ Opened on the user's screen: {target}"


def card_action(root: Path, phase: int, action: str, key: str, text: str = "", title: str = "") -> str:
    """card_wait, card_start, card_note, card_reopen, card_add on the phase's board."""
    from . import uqac_kanban
    slug = _board_slug_for(_project_name(root), phase)
    if not key:
        return "✗ « card » is required: the key of the step (see the board in « resume »)."
    try:
        if action == "card_wait":
            return uqac_kanban.wait(slug, key, text or "en attente de l'usager")
        if action == "card_start":
            return uqac_kanban.start(slug, key, text)
        if action == "card_note":
            return uqac_kanban.note(slug, key, text) if text else "✗ « summary » is required: the comment."
        if action == "card_reopen":
            return uqac_kanban.reopen(slug, key, text)
        if not title:
            return "✗ « title » is required to add a step."
        return uqac_kanban.add(slug, key, title, _card_body(root, phase, {"key": key, "who": "", "step": text}))
    except Exception as exc:
        return f"✗ Kanban « {slug} »: {exc}"


def _project_name(root: Path) -> str:
    """The project name: the « # » title of its AGENTS.md, else the folder name."""
    first = next(iter(_read_text(root / "AGENTS.md").lstrip("\ufeff").splitlines()), "")  # Notepad may add a BOM
    return first[2:].strip() if first.startswith("# ") else root.name


def _uqac_root(path: str) -> Path | None:
    root = _given_path(path)
    text = _read_text(root / "AGENTS.md")
    return root if root.is_absolute() and "Type : UQAC" in text else None


def start_phase(root: Path, phase: int) -> str:
    """Move the project to *phase*: « Phase courante » and « Tableau kanban » in AGENTS.md, and its board."""
    path = root / "AGENTS.md"
    text = path.read_text(encoding="utf-8")
    current = f"Phase courante : {phase} · {_phase_name(phase)}"
    board = f"Tableau kanban : {_board_slug_for(_project_name(root), phase)}"
    if re.search(r"(?m)^Phase courante : ", text):
        text = re.sub(r"(?m)^Phase courante : .*$", current, text, count=1)
    else:  # the line was removed by hand
        text = text.replace("Type : UQAC", f"Type : UQAC\n{current}", 1)
    text = (re.sub(r"(?m)^Tableau kanban : .*$", board, text, count=1) if re.search(r"(?m)^Tableau kanban : ", text)
            else text.replace(current, f"{current}\n{board}", 1))
    path.write_text(text, encoding="utf-8")
    return f"✓ AGENTS.md: {current}.\n" + create_phase_board(root, phase) + "\n" + _quiet_sync(root, phase) \
        + ("\nNext, before the phase's other work: action « facts », the facts this phase needs. " + FACT_RULE
           if _phase_spec(phase).get("facts") else "")


def restart_phase(root: Path, phase: int) -> str:
    """Restart *phase* from zero: for it and every later phase, what the agent produced (deliverables, questions and
    answers, analyses) moves to <phase folder>/_archive/<AAAAMMJJ-HHMM>/ — the user's documents (userfileinput/)
    stay — and the kanban board is emptied; then the project is back at *phase* (AGENTS.md) with a fresh board, and
    the resume note is cleared. The SourceBook notebooks are kept."""
    current = _current_phase_of(root)
    if not 1 <= phase <= len(PHASE_FOLDERS):
        return f"✗ La phase doit être un nombre de 1 à {len(PHASE_FOLDERS)}."
    if phase > current:
        return (f"✗ La phase {phase} · {_phase_name(phase)} n'a pas commencé (le projet est en phase {current}) : "
                "rien à recommencer.")
    first_stamp = stamp = datetime.now().strftime("%Y%m%d-%H%M")
    again = 2
    while any((root / f / "_archive" / stamp).exists() for f in PHASE_FOLDERS):  # restarted twice in one minute
        stamp, again = f"{first_stamp}-{again}", again + 1
    name = _project_name(root)
    lines = [f"✓ Phase {phase} · {_phase_name(phase)} de « {name} » recommencée à zéro."]
    for p in range(phase, len(PHASE_FOLDERS) + 1):
        folder = root / PHASE_FOLDERS[p - 1]
        items = [i for i in folder.iterdir() if i.name not in ("userfileinput", "_archive")] if folder.is_dir() else []
        items = [i for i in items if not (i.is_dir() and not any(i.rglob("*")))]  # leave empty folders
        if items:
            target = folder / "_archive" / stamp
            target.mkdir(parents=True, exist_ok=True)
            moved = 0
            for item in items:
                try:
                    shutil.move(str(item), str(target / item.name))
                    moved += sum(1 for f in (target / item.name).rglob("*") if f.is_file()) if (target / item.name).is_dir() else 1
                except OSError as exc:
                    lines.append(f"✗ {item.name} n'a pas pu être archivé (ouvert dans Word ?) : {exc}")
            lines.append(f"- {PHASE_FOLDERS[p - 1]}/ : {moved} fichier(s) archivé(s) dans "
                         f"{PHASE_FOLDERS[p - 1]}/_archive/{stamp}/")
        if folder.is_dir():
            (folder / "userreference").mkdir(exist_ok=True)
        slug = _board_slug_for(name, p)
        if slug in _boards():
            try:
                from . import uqac_kanban
                archived = uqac_kanban.reset(slug)
                if archived and p > phase:
                    lines.append(f"- Phase {p} · {_phase_name(p)} : tableau vidé, la phase redevient à venir")
            except Exception as exc:
                lines.append(f"✗ Tableau « {slug} » non vidé : {exc}")
    if phase <= EXECUTION:
        _set_agents_line(root, MILESTONES_LINE, "")  # planned again
        if _tasks_slug(root) in _boards():
            try:
                from . import uqac_kanban
                uqac_kanban.reset(_tasks_slug(root))
            except Exception as exc:
                lines.append(f"✗ Tableau « {_tasks_slug(root)} » non vidé : {exc}")
    started = start_phase(root, phase)  # Phase courante, Tableau kanban, fresh cards
    if started.startswith("✗") or "\n✗" in started:
        lines.append(started)
    if phase == 1:  # the project's name, folder and reference documents (userfileinput) are kept: that step stays done
        complete_card(root, 1, "initialisation", "Projet existant (phase recommencée à zéro).",
                      "La phase 1 est recommencée à zéro. Le nom et le dossier du projet restent les mêmes, ainsi que "
                      "les documents de référence déjà copiés ; ce qui avait été produit dans la phase est rangé dans "
                      "ses archives.")
    path = root / "AGENTS.md"
    text = path.read_text(encoding="utf-8")
    text = re.sub(r"(?ms)^## Reprise\n.*?(?=^## |\Z)", "", text).rstrip() + "\n"
    path.write_text(text, encoding="utf-8")
    try:
        from . import uqac_kanban
        first = _phase_cards(phase)[1 if phase == 1 else 0]["key"]
        uqac_kanban.note(_board_slug_for(name, phase), first,
                         f"Phase recommencée à zéro le {datetime.now():%d/%m/%Y %H:%M} ; les fichiers d'avant sont dans "
                         f"{PHASE_FOLDERS[phase - 1]}/_archive/{stamp}/.")
    except Exception as exc:
        warn("La note « phase recommencée » n'a pas été ajoutée au tableau", exc)
    lines.append(f"- Tableau « {_board_slug_for(name, phase)} » : de nouveau à la première étape ; note de reprise effacée.")
    lines.append("- Vos documents fournis (userfileinput/) et les notebooks SourceBook sont gardés.")
    return "\n".join(lines)


@reports_errors
def project_tool(args: dict | None = None, **_: Any) -> str:
    """The ``uqac_project`` tool. ``create``: the project folder the user named, in the folder they gave, and
    the board of phase 1. ``start_phase``: move a project to a phase and create its board. ``card_done``:
    move a card of a phase's board to Done."""
    args = args or {}
    action = str(args.get("action") or "create").lower()
    if action == "create":
        return create_project(str(args.get("name") or ""), str(args.get("parent") or ""))
    if action == "list_projects":
        return list_projects()
    if action in ("pick_folder", "pick_file") and not args.get("project"):
        return pick_path(action[5:], str(args.get("title") or ""), str(args.get("start") or ""))
    if action not in ("pick_folder", "pick_file", "save_file", "start_phase", "card_done", "write_fiche",
                      "write_dossier", "read_dossier", "write_affaires", "read_affaires", "open_file", "read_fiche",
                      "list_references", "save_state", "resume", "list_projects", "card_wait", "card_start", "card_note", "card_reopen",
                      "card_add", "create_sourcebook", "restart_phase", "card_audio", "card_gate", "step_summary", "phase_summary", "project_goal", "phase_sourcebook",
                      "facts", "web_refs", "page_request_done", "compare_versions", "milestones", "task_board",
                      "save_document", "read_document", "independent_review", "video_brief", "video_scenario", "video_render", "video_status"):
        return ("Unknown action. Use « create », « create_sourcebook », « pick_folder », « pick_file », « save_file », « start_phase », "
                "« card_done », « step_summary », « phase_summary », « project_goal », « write_fiche », « write_dossier », « write_affaires », « open_file », « read_fiche », "
                "« read_dossier », « read_affaires », "
                "« list_references », « save_state », "
                "« resume », « list_projects », « card_wait », « card_start », « card_note », « card_reopen », « card_add », "
                "« card_audio », « card_gate », « phase_sourcebook », « web_refs », « facts », « compare_versions », « milestones », « task_board », "
                "« save_document », « read_document », « independent_review », « video_brief », « video_scenario », "
                "« video_render », « video_status » or « page_request_done ».")
    root = _uqac_root(str(args.get("project") or ""))
    if root is None:
        return "✗ « project » must be the full path of a UQAC project folder (its AGENTS.md has « Type : UQAC »)."
    try:
        phase = int(args.get("phase") or (1 if action in ("pick_folder", "pick_file", "save_file", "write_fiche",
                                                          "open_file", "read_fiche", "list_references") else
                                2 if action in ("write_dossier", "read_dossier", "create_sourcebook") else
                                3 if action in ("write_affaires", "read_affaires") else 0))
        if action in ("save_state", "resume", "card_wait", "card_start", "card_note", "card_reopen", "card_add",
                      "card_done", "card_audio", "card_gate", "step_summary", "phase_summary", "project_goal", "phase_sourcebook", "web_refs", "facts",
                      "page_request_done", "compare_versions", "milestones", "task_board", "save_document", "read_document",
                      "independent_review", "video_brief", "video_scenario", "video_render", "video_status") and not args.get("phase"):
            phase = _current_phase_of(root)
    except (TypeError, ValueError):
        phase = 0
    if not 1 <= phase <= len(PHASE_FOLDERS):
        return f"✗ « phase » must be a number from 1 to {len(PHASE_FOLDERS)}."
    if action in ("pick_folder", "pick_file"):  # with a project: what the user chose is copied into it at once
        kind = action[5:]
        picked = pick_path(kind, str(args.get("title") or ""), str(args.get("start") or ""))
        prefix = f"✓ {kind.capitalize()} chosen: "
        return picked if not picked.startswith(prefix) else picked + "\n" + save_file(root, phase, picked[len(prefix):])
    if action == "save_file":
        return save_file(root, phase, str(args.get("path") or ""))
    if action == "resume":
        return project_state(root)
    if action == "page_request_done":
        return page_request_done(root, str(args.get("path") or ""), str(args.get("summary") or "").strip())
    if action in ("card_wait", "card_start", "card_note", "card_reopen", "card_add"):
        return card_action(root, phase, action, str(args.get("card") or "").strip(),
                           str(args.get("summary") or "").strip(), str(args.get("title") or "").strip())
    if action == "save_state":
        return save_state(root, phase, args)
    if action == "list_references":
        return list_references(root, phase)
    if action == "read_fiche":
        return read_fiche(root, str(args.get("path") or ""))
    document = str(args.get("document") or "").strip()
    if action == "compare_versions":
        return compare_versions(root, phase, str(args.get("versions") or ""), document)
    if action == "read_document":
        return read_fiche(root, str(args.get("path") or ""), phase, document)
    if action == "save_document":
        return save_document(root, document, str(args.get("path") or ""), str(args.get("short_title") or ""))
    if action == "independent_review":
        return independent_review(root, document, phase, args.get("findings"))
    if action == "milestones":
        return set_milestones(root, args.get("milestones"))
    if action == "task_board":
        return task_board(root, args.get("tasks"))
    if action == "read_dossier":
        return read_fiche(root, str(args.get("path") or ""), phase=2)
    if action == "read_affaires":
        return read_fiche(root, str(args.get("path") or ""), phase=3)
    if action == "write_affaires":
        return write_affaires(root, args.get("affaires"), str(args.get("short_title") or ""))
    if action == "create_sourcebook":
        if str(args.get("solution") or "").strip():
            return create_solution_sourcebook(root, str(args.get("solution")))
        return create_sourcebook(root)
    if action == "write_dossier":
        return write_dossier(root, args.get("dossier"), str(args.get("short_title") or ""))
    if action == "open_file":
        return open_file(root, str(args.get("path") or ""))
    if action == "write_fiche":
        written = write_fiche(root, args.get("fiche"), str(args.get("short_title") or ""))
        return written + _goal_reminder(root) if written.startswith("✓") else written
    if action == "start_phase":
        before = _current_phase_of(root)
        if phase == before + 1 and phase_finished(root, before) and not has_phase_summary(root, before):
            return f"✗ La phase {before} n'a pas encore son résumé. " + PHASE_SUMMARY_RULE + " Then call start_phase again."
        if before == EXECUTION and phase == before + 1 and not phase_finished(root, before):
            return ("✗ La phase 5 n'est pas terminée : ses étapes se font pour chaque jalon. " + MILESTONES_RULE + " If the user "
                    "decides to stop the execution earlier, call « milestones » with only the milestones done or begun, and finish "
                    "the steps left on the board.")
        return start_phase(root, phase)
    if action == "phase_summary":
        return phase_summary(root, phase, str(args.get("summary") or ""), str(args.get("audio") or ""))
    if action.startswith("video_"):
        from . import phase_video
        gate = str(args.get("gate") or "")
        return (phase_video.brief(root, phase) if action == "video_brief" else
                phase_video.save_scenario(root, phase, args.get("scenes")) if action == "video_scenario" else
                phase_video.start(root, phase, gate) if action == "video_render" else phase_video.status(root, phase, gate))
    if action == "project_goal":
        return set_project_goal(root, str(args.get("summary") or ""))
    if action == "restart_phase":
        return restart_phase(root, phase)
    if action == "card_audio":
        return record_step_audio(root, phase, str(args.get("card") or "").strip(), str(args.get("audio") or ""))
    if action == "phase_sourcebook":
        return sync_phase_sourcebook(root, phase)
    if action == "facts":
        return save_facts(root, phase, args.get("facts"))
    if action == "web_refs":
        return add_web_refs(root, phase, args.get("refs"))
    if action == "step_summary":
        return step_summary(root, phase, str(args.get("card") or "").strip(), str(args.get("summary") or ""),
                            str(args.get("audio") or ""))
    if action == "card_gate":
        return gate_not_accepted(root, phase, str(args.get("card") or "").strip(), str(args.get("gate") or ""),
                                 str(args.get("summary") or "").strip())
    return gated_card_done(root, phase, str(args.get("card") or "").strip(), str(args.get("summary") or "").strip(),
                           str(args.get("audio") or ""), str(args.get("gate") or ""))


PROJECT_TOOL_SCHEMA = {
    "name": PROJECT_TOOL,
    "description": ("UQAC project. action « create » (from /uqac newProject): create the project folder "
                    "<parent>/<name>/ with AGENTS.md (Type : UQAC), 0Commun/correspondance and one folder per LGGRI "
                    "phase, register it in Hermes projects and create the kanban board of phase 1; use only the name "
                    "and the folder the user gave. action « pick_folder » / « pick_file »: open the folder or file dialog "
                    "on the user's computer and return the path they chose. When you need a folder or a file from the "
                    "user, ask with clarify, choices [« Parcourir… », « Taper le chemin »], and call this only after "
                    "they choose « Parcourir… ». For documents, offer both « Parcourir… (un fichier) » and « Parcourir… "
                    "(un dossier) ». pick_file / pick_folder with « project » (and « phase », default 1) also copy "
                    "the chosen file, or the folder with everything in it, into <phase folder>/userfileinput/ of the "
                    "project. action « save_file »: copy a file or folder the user attached in the chat (« path ») "
                    "into the same folder; always do it for documents the user gives you. action « start_phase »: when a phase is approved, move the "
                    "project to the next phase (AGENTS.md) and create that phase's kanban board. action « card_done »: "
                    "move a card of a phase's board to Done when its task is finished. action « write_fiche »: write the "
                    "fiche d'initiative as a Microsoft Word document (.docx) from the UQAC Word template, saved as the "
                    "next version FI_<AAAAMMJJ>_<Titre-court>_V<n>.docx in 1-fiche-initiative/ (never overwrites). action "
                    "« write_dossier » (phase 2): write the dossier d'opportunité (SCT « DO allégé ») as a Word document, "
                    "next version DO_<AAAAMMJJ>_<Titre-court>_V<n>.docx in 2-dossier-opportunite/; the tool computes every "
                    "total and percentage of its tables and reports what does not follow the SCT guide. action "
                    "« read_dossier »: like read_fiche, for the dossier d'opportunité. action « write_affaires » (phase 3): write the "
                    "dossier d'affaires (SCT « DA allégé ») as a Word document, next version DA_<AAAAMMJJ>_<Titre-court>_V<n>.docx "
                    "in 3-dossier-affaires/; the tool computes the totals, sub-totals and percentages of its tables and "
                    "reports what does not follow the SCT guide. action « read_affaires »: like read_fiche, for the dossier "
                    "d'affaires. action « create_sourcebook » (phase 2, "
                    "first step): create the project's SourceBook notebook once (« UQAC · <projet> », its id written in "
                    "AGENTS.md as « Notebook SourceBook »), and add the project's documents to it (latest fiche, "
                    "questions and answers, documents the user gave); run again, it adds only what is new. Then research "
                    "the current best solutions with sourcebook_deep_research on that notebook, and use the notebook as "
                    "the project's reference in every later phase. With « solution »: one notebook per proposed solution "
                    "(« UQAC · <projet> · <solution> », its line in AGENTS.md), for its own deep research, reference and "
                    "documentation. action « restart_phase » (« phase »): only when the user asks to restart a phase from zero: "
                    "archives what was produced in it and in later phases (<phase>/_archive/<date>/), empties their boards, "
                    "and puts the project back at that phase with a fresh board; then start the phase from its first step. "
                    "action « open_file »: "
                    "open a document of the project (« path ») in its default app on the user's computer, e.g. the "
                    "fiche in Word, when the user asks to see it. action « read_fiche »: read the Word fiche the user "
                    "reviewed (« path », default: the latest version): its current text, the user's Word comments with "
                    "the text each points at, and tracked changes, also those left in its comparison copy; write the next version from it. "
                    "Phases 4 to 6 have no write_* action: make the Word file yourself with python-docx, outside the project; "
                    "action « save_document » (« document »: charte, architecture, backlog, registre, rapport or fermeture) first without "
                    "« path » gives the version to write in it, then with « path » (and « short_title ») keeps it as "
                    "<CODE>_<AAAAMMJJ>_<Titre-court>_V<n>.docx in its phase folder. action « read_document » (« document » or « path »): "
                    "like read_fiche, for any deliverable. action « task_board » (phase 5): the approved backlog as cards on the "
                    "board <projet>-5-taches, with « tasks »; the same action updates them (« done », « result », « note »), and without "
                    "« tasks » says where they stand. " + MILESTONES_RULE + " " + REVIEW_RULE + " "
                    "action « compare_versions » (« document » or « phase », « versions » like « 1-3 », default the last two): a copy of the newer "
                    "version with what changed as Word tracked changes, in <phase>/comparaisons/; each new version of a "
                    "deliverable gets its own by itself. action "
                    "« list_references »: list every document the user gave for a phase (userfileinput/, subfolders "
                    "included), to review them all before asking questions. action « save_state »: write where the work "
                    "stands (step, summary, pending, next) in the « ## Reprise » section of the project's AGENTS.md; "
                    "do it after every saved round and when the user pauses. action « resume »: everything needed to "
                    "continue a project where the user stopped (resume note, kanban cards, questions and answers, "
                    "documents, latest fiche). action « list_projects »: the UQAC projects of this Hermes, most recent first. "
                    "The phase's kanban board is the exact list of the process's steps, chained in order (one "
                    "current step): « card_done » finishes the current step (the next becomes current), « card_wait » "
                    "marks it waiting for the user (pause, Word review), « card_start » resumes it, « card_note » adds a "
                    "comment, « card_reopen » restarts at an earlier step (later steps go back to todo), « card_add » "
                    "adds a step at the end (« card », « title »), e.g. a revision. Before each step gate, « step_summary » writes "
                    "the step's summary (<phase>/audio/<NN>-<card>-resume.md) and records it told aloud in French (<NN>-<card>.mp3, with its .txt); "
                    "« card_audio » (« card », « audio ») records or redoes it for a step already done. action "
                    "« page_request_done » (« path », « summary »): close a request the user made in the UQAC Projets page, "
                    "listed by « resume », once it is done. action « facts »: the facts the phase's document needs. "
                    + FACT_RULE + " " + GATE_RULE + " " + PHASE_SUMMARY_RULE + " "
                    + GOAL_RULE + " " + WEB_REFS_RULE + " " + VIDEO_RULE),
    "parameters": {
        "type": "object",
        "properties": {
            "action": {"type": "string", "enum": ["create", "create_sourcebook", "restart_phase", "pick_folder", "pick_file", "save_file", "start_phase", "card_done", "card_audio", "step_summary", "phase_summary", "project_goal", "write_fiche", "write_dossier", "write_affaires", "open_file", "read_fiche", "read_dossier", "read_affaires", "list_references", "save_state", "resume", "list_projects",
                                                   "card_wait", "card_start", "card_note", "card_reopen", "card_add", "card_gate", "phase_sourcebook", "web_refs", "facts", "page_request_done", "compare_versions",
                                                   "milestones", "task_board", "save_document", "read_document", "independent_review",
                                                   "video_brief", "video_scenario", "video_render", "video_status"]},
            "scenes": {"type": "array", "items": {"type": "object"}, "description": "video_scenario: the scenes, with the fields video_brief gives."},
            "document": {"type": "string", "enum": [d.kind for d in DELIVERABLES], "description": "save_document, read_document, compare_versions, independent_review: which deliverable (default: the main one of the phase)."},
            "milestones": {"type": "array", "items": {"type": "string"}, "description": "milestones: the names of the execution's milestones, in order."},
            "tasks": {"type": "array", "items": {"type": "object", "properties": {
                "id": {"type": "string", "description": "as in the backlog, e.g. « T1.2 »"}, "title": {"type": "string"},
                "milestone": {"type": "integer", "description": "its milestone's number; 0: work across the milestones"},
                "body": {"type": "string", "description": "period, priority, acceptance criterion, effort, source, decisions"},
                "after": {"type": "array", "items": {"type": "string"}, "description": "ids it depends on; left out: the task before it in the list; []: none"},
                "done": {"type": "boolean"}, "result": {"type": "string", "description": "done: what was delivered, effort spent"},
                "note": {"type": "string", "description": "a comment on its progress"}}, "required": ["id"]},
                "description": "task_board: the tasks to create (title and milestone needed) or to update (id and what changes)."},
            "findings": {"type": "array", "items": {"type": "object", "properties": {
                "level": {"type": "string", "enum": list(REVIEW_LEVELS)}, "where": {"type": "string"},
                "problem": {"type": "string"}, "decision": {"type": "string", "description": "corrected in V<n>, left to the user, or not a problem and why"}},
                "required": ["level", "problem", "decision"]}, "description": "independent_review: what the review found, once you checked it; [] when nothing. Left out: get the brief."},
            "facts": {"type": "array", "items": {"type": "object", "properties": {"fact": {"type": "string", "description": "as listed by « facts »"}, "state": {"type": "string", "enum": ["known", "unknown", "ask"]}, "value": {"type": "string", "description": "known: the value, as the user or a file gives it; empty when the user will give it in the questions"}, "who": {"type": "string", "description": "ask: the person or service to ask"}}, "required": ["fact", "state"]},
                      "description": "facts: what the user said of each fact the phase needs; leave out to list the facts and where each stands."},
            "refs": {"type": "array", "items": {"type": "object", "properties": {"url": {"type": "string"}, "title": {"type": "string"}, "note": {"type": "string"}}, "required": ["url"]},
                     "description": "web_refs: every web page found during the phase (web search, page read, deep research), each with its URL, its title and what it brought."},
            "gate": {"type": "string", "description": f"card_done, card_gate: the user's answer to the step gate, as chosen: « {GATE_ACCEPT} » (card_done), « {GATE_BACK} » or « {GATE_PAUSE} » (card_gate); an approval step: its decision. video_render, video_status: the user's answer about the video."},
            "path": {"type": "string", "description": "save_file: full path of the file or folder the user attached. open_file: full path of the project's document to open. read_fiche: the .docx to read (default: the latest version). page_request_done: the request's path, as « resume » gives it. save_document: the Word file you made. read_document: the .docx to read."},
            "versions": {"type": "string", "description": "compare_versions: the two versions, e.g. « 1-3 » (default: the last two)."},
            "title": {"type": "string", "description": "pick_folder, pick_file: the question shown in the dialog's title bar. card_add: the new step's title."},
            "start": {"type": "string", "description": "pick_folder, pick_file: optional folder the dialog opens in."},
            "name": {"type": "string", "description": "create: the project name the user gave."},
            "parent": {"type": "string", "description": "create: full path of the existing folder the user chose."},
            "project": {"type": "string", "description": "pick_folder, pick_file (documents to copy), save_file, start_phase, card_done: full path of the project folder."},
            "phase": {"type": "integer", "description": "step_summary of a step done in an earlier phase, pick_folder, pick_file, save_file (default 1), start_phase, card_done: the phase number, 1 to 6."},
            "card": {"type": "string", "description": "card_done, card_wait, card_start, card_note, card_reopen, card_add: the step's key (agents/phases.yaml, or as listed by « resume »), e.g. « redaction »."},
            "audio": {"type": "string", "description": "phase_summary: the whole phase told aloud, 10 to 16 sentences. step_summary, card_audio, an approval step's card_done: what was done in the step, told to "
                      "the user in French, 4 to 8 spoken sentences (about one minute): what was looked at, what was "
                      "decided and why, the files written or changed, what comes next. Plain sentences: no lists, "
                      "markdown, file paths or abbreviations that read badly aloud. The project, phase and step are "
                      "announced before it."},
            "summary": {"type": "string", "description": "In French. project_goal: what the project must change and for whom, one or two sentences. phase_summary: the written summary of the whole phase. step_summary: the written summary of the step (what was examined, decided and why, the files written, what comes next). card_done: one line on what was done. card_gate: what the user wants changed in the step. card_wait: what the user is waiting on. card_note: the comment. card_reopen: why. save_state: a few lines on what is settled and what remains."},
            "step": {"type": "string", "description": "save_state: where the work stands, e.g. « 2 · Comprendre le besoin — ronde 3 »."},
            "pause": {"type": "boolean", "description": "save_state: true when the user pauses: the current step waits for the user."},
            "pending": {"type": "array", "items": {"type": "string"}, "description": "save_state: the questions asked but not answered yet, as asked."},
            "next": {"type": "string", "description": "save_state: the next action when the user comes back."},
            "solution": {"type": "string", "description": "create_sourcebook: the name of a proposed solution, to create (once) its own SourceBook notebook; leave out for the project's notebook."},
            "short_title": {"type": "string", "description": "write_fiche, write_dossier, write_affaires, save_document: 2 to 4 words for the file name, e.g. « Evaluation VMware » (default: from titre)."},
            "fiche": {
                "type": "object",
                "description": ("write_fiche: the fields of the fiche, in French. A text with line breaks gives one "
                                "paragraph per line; a list gives one bullet per item. A field left out is « À préciser »."),
                "properties": {
                    "date": {"type": "string", "description": "JJ/MM/AAAA, today."},
                    "numero": {"type": "string", "description": "FI-NNNNN of the existing fiche, else « À attribuer »."},
                    "titre": {"type": "string"},
                    "statut": {"type": "string", "description": "« Brouillon »."},
                    "promotrice_nom": {"type": "string"}, "promotrice_courriel": {"type": "string"},
                    "promotrice_service": {"type": "string"},
                    "mandataire_nom": {"type": "string"}, "mandataire_courriel": {"type": "string"},
                    "initiatrice_nom": {"type": "string"}, "initiatrice_courriel": {"type": "string"},
                    "situation_actuelle": {"type": "string"}, "difficultes": {"type": "string"},
                    "situation_souhaitee": {"type": "string"},
                    "benefices": {"type": "array", "items": {"type": "string"}},
                    "parties_prenantes": {"type": "array", "items": {"type": "string"},
                                          "description": "One per person, service or group: « <nom> — responsabilité : <ce qu'il fait dans le projet> »."},
                    "cartographie": {"type": "string", "description": "Oui · Non"},
                    "actif_informationnel": {"type": "string", "description": "Oui · Non · Partiellement"},
                    "obligation_legale": {"type": "string", "description": "Non, or « Oui — <loi ou règlement> »."},
                    "historique": {"type": "array", "items": {"type": "object", "properties": {
                        "version": {"type": "string", "description": "V1, V2… ; empty for rows of the STI system (write_fiche numbers them V1 and the agent's last row with the version it writes)"},
                        "acteur": {"type": "string"}, "action": {"type": "string"}, "date": {"type": "string"}}}},
                },
            },
            "dossier": {
                "type": "object",
                "description": ("write_dossier: the fields of the dossier d'opportunité, in French (see the skill "
                                "dossier-opportunite and templates/dossier-opportunite.md). Texts: line breaks give "
                                "paragraphs, lists give bullets; a field left out is « À préciser ». Amounts in k$, "
                                "efforts in jours-personnes: give the parts only, the tool computes the totals."),
                "properties": {
                    **{k: {"type": "string"} for k in ("titre", "code_projet", "date", "statut", "approuve_par",
                                                       "approuve_le", "contexte", "donnees", "criteres_note",
                                                       "problematique", "besoins", "approche", "situation_souhaitee",
                                                       "contexte_technologique", "dependances", "scenarios_note",
                                                       "debut_planification", "reserves_justification",
                                                       "capitalisation")},
                    **{k: {"type": "array", "items": {"type": "string"}} for k in ("portee_inclus", "portee_exclus",
                                                                                   "benefices")},
                    "historique": {"type": "array", "items": {"type": "object", "properties": {
                        "version": {"type": "string"}, "description": {"type": "string"}, "date": {"type": "string"},
                        "contributeur": {"type": "string", "description": "« agent uqac » for your row: the tool numbers it"}}}},
                    "criteres": {"type": "object", "description": "Each: « Oui — <justification> » or « Non ».",
                                 "properties": {"loi": {"type": "string"}, "benefices": {"type": "string"},
                                                "desuetude": {"type": "string"}}},
                    "clientele": {"type": "array", "items": {"type": "object", "properties": {
                        "categorie": {"type": "string"}, "precisions": {"type": "string"}}}},
                    "initiatives": {"type": "array", "items": {"type": "object", "properties": {
                        "nom": {"type": "string"}, "description": {"type": "string"}, "cout": {"type": "string"},
                        "duree": {"type": "string"}}}},
                    "scenarios": {"type": "array", "items": {"type": "object", "properties": {
                        "nom": {"type": "string"}, "description": {"type": "string"},
                        "retenu": {"type": "string", "description": "« Oui », « Oui (référence) » or « Non — <raison> »"}}}},
                    "duree_planification_mois": {"type": "number"},
                    "duree_execution_mois": {"type": "array", "items": {"type": "number"}, "description": "[min, max]"},
                    "budget_execution_k": {"type": "array", "items": {"type": "number"}, "description": "[min, max] in k$"},
                    "jalons": {"type": "array", "items": {"type": "object", "properties": {
                        "description": {"type": "string"}, "debut": {"type": "string"}, "fin": {"type": "string"}}},
                        "description": "2 to 4 strategic milestones of the planning phase"},
                    "efforts": {"type": "object", "description": ("Keys mise_en_oeuvre, gestion_projet, "
                                "gestion_risques; each {internes, externes} in jours-personnes.")},
                    "budget": {"type": "object", "description": ("Keys mise_en_oeuvre, gestion_projet, gestion_risques, "
                               "aleas, imprevus; each {remuneration, ressources_externes, impartition, acquisition} in k$.")},
                    "repartition": {"type": "object", "description": ("{annees: [up to 4 labels like « 2027-2028 »], "
                                    "contributeurs: [{nom, investissements: [k$ per year], depenses: [k$ per year]}]}; "
                                    "its total must equal the budget's grand total.")},
                },
            },
            "affaires": {
                "type": "object",
                "description": ("write_affaires: the fields of the dossier d'affaires, in French (see the skill "
                                "dossier-affaires and templates/dossier-affaires.md, which give the shape of every "
                                "table field). Texts: line breaks give paragraphs, lists give bullets; a field left "
                                "out is « À préciser ». Amounts in k$, efforts in jours-personnes, risks scored 1 to "
                                "4: give the parts only, the tool computes totals, percentages and gravity."),
                "properties": {
                    **{k: {"type": "string"} for k in (
                        "titre", "code_projet", "date", "statut", "approuve_par", "approuve_le", "contexte",
                        "criteres_note", "approche", "debut_execution", "echeancier_facteurs", "gestion_changement",
                        "solutions_note", "solution_recommandee", "sodng", "resultats", "materialisation",
                        "gouvernance", "risques_demarche", "efforts_note", "couts_hypotheses", "capitalisation",
                        "incidence_note", "montage_note")},
                    **{k: {"type": "array", "items": {"type": "string"}} for k in (
                        "problematique", "besoins", "portee_inclus", "evolutions", "benefices")},
                    "duree_planification_mois": {"type": "number"},
                    "duree_execution_mois": {"type": "number"},
                    "criteres": {"type": "object", "description": "{loi, benefices, desuetude}: « Oui — <justification> » or « Non »."},
                    **{k: {"type": "array", "items": {"type": "object"}, "description": d} for k, d in (
                        ("historique", "{version, description, date, contributeur}"),
                        ("acronymes", "{sigle, signification}"),
                        ("exclusions", "{element, projet, etat}"),
                        ("jalons", "4 to 8: {description, debut, fin} (AAAA-MM-JJ)"),
                        ("parties_prenantes", "{partie, roles}"),
                        ("beneficiaires", "{categorie, precisions}"),
                        ("initiatives", "{nom, description, mutualisation}"),
                        ("solutions", "{nom, adequation, cout_k, recurrence_k, duree_mois, externes_pct, avantages, "
                                      "inconvenients, recommandee (true for exactly one)}; include the statu quo"),
                        ("services_communs", "{service, utilise (bool), justification}"),
                        ("objectifs", "{objectif, resultats, moyens}"),
                        ("risques", "{titre, probabilite, impact, mesures, probabilite_residuelle, impact_residuel}"))},
                    **{k: {"type": "object", "description": d} for k, d in (
                        ("efforts", "{planification: {mise_en_oeuvre, gestion_projet, gestion_risques}, execution: "
                                    "{… + gestion_changement}, each {internes, externes}; personnes: {internes, externes}}"),
                        ("couts", "{planification: {mise_en_oeuvre, gestion_projet, gestion_risques}, execution: {… + "
                                  "gestion_changement, aleas, imprevus}, each {remuneration, ressources_externes, "
                                  "impartition, acquisition} in k$}"),
                        ("repartition", "{annees: [up to 5], planification: [{nom, investissements, depenses}], "
                                        "execution: [{nom, investissements, depenses}]}"),
                        ("incidence", "{annees: [up to 8], amortissement_actuelle, amortissement_nouvelle, "
                                      "recurrence_actuelle, recurrence_nouvelle: [k$ per year]}"),
                        ("montage", "{annees: [up to 4], sources: [{nom, groupe: gouvernement|autre, investissements, depenses}]}"))},
                },
            },
        },
        "required": ["action"],
    },
}


def _resume_prompt_for(root: Path) -> str:
    return (f"/uqac resume — Reprendre le projet UQAC « {_project_name(root)} », dossier {root}. Appelle "
            f"`uqac_project` avec {{\"action\": \"resume\", \"project\": {json.dumps(str(root))}}} (s'il n'est pas dans ta "
            "liste d'outils, appelle-le par `tool_call`) et suis la section « Reprendre un projet » de tes "
            "instructions : le tableau kanban de la phase dit à quelle étape reprendre ; demande-moi si on reprend à "
            "l'étape courante ou à une étape précédente.")


def restart_phase_command(ctx, session_key: str, rest: str) -> str:
    """/uqac recommencer <phase> <dossier>: restart that phase from zero (restart_phase), then the agent starts it in
    this chat. Without a folder, the agent asks which project."""
    here = _current_home().resolve()
    if not any(a.installed and a.home.resolve() == here for a in bundled_agents()):
        return "Tapez /uqac recommencer dans une conversation avec l'agent uqac (Agents → uqac)."
    inject = getattr(ctx, "inject_message", None)
    if inject is None:
        return "/uqac recommencer fonctionne dans une conversation avec l'agent uqac, pas dans un terminal."
    number, _, folder = rest.strip().partition(" ")
    if not number.isdigit():
        return "Tapez /uqac recommencer <phase> <dossier>, par exemple : /uqac recommencer 2 D:\\Projets\\lims"
    phase, folder = int(number), folder.strip().strip('"«» ')
    if not folder:
        prompt = (f"/uqac recommencer {phase} — Je veux recommencer la phase {phase} d'un projet UQAC à zéro. Appelle "
                  "`uqac_project` avec {\"action\": \"list_projects\"} et demande-moi avec `clarify` lequel (un choix par "
                  "projet, les plus récents d'abord). Puis appelle {\"action\": \"restart_phase\", \"project\": <dossier>, "
                  f"\"phase\": {phase}}}, montre-moi ce qui a été archivé, puis {{\"action\": \"resume\", \"project\": "
                  "<dossier>} et commence la phase à sa première étape.")
        try:
            accepted = inject(prompt, role="user", session_key=session_key or None)
        except Exception as exc:
            return f"Impossible de recommencer la phase : {exc}"
        return ("L'agent vous demande quel projet." if accepted else
                "Impossible dans cette conversation : tapez /uqac init, puis redémarrez Hermes Desktop.")
    root = _uqac_root(folder)
    if root is None:
        return f"« {folder} » n'est pas un dossier de projet UQAC. Tapez /uqac recommencer {phase} sans dossier pour choisir."
    report = restart_phase(root, phase)
    if report.startswith("✗"):
        return report
    prompt = (f"/uqac recommencer {phase} — La phase {phase} · {_phase_name(phase)} du projet « {_project_name(root)} » "
              f"(dossier {root}) vient d'être recommencée à zéro :\n{report}\n\nAppelle `uqac_project` avec "
              f"{{\"action\": \"resume\", \"project\": {json.dumps(str(root))}}} et commence la phase à sa première étape, "
              "comme une phase neuve, en suivant son skill.")
    try:
        if not inject(prompt, role="user", session_key=session_key or None):
            warn("L'agent n'a pas pu commencer la phase dans cette conversation : tapez /uqac resume")
    except Exception as exc:
        warn("L'agent n'a pas pu commencer la phase : tapez /uqac resume", exc)
    return report


def resume_project(ctx, session_key: str, folder: str = "") -> str:
    """Continue a project in the calling chat (a bundled agent's): the agent asks which, then reads its state.
    With a folder (the UQAC Projets page's « Reprendre »), that project directly."""
    here = _current_home().resolve()
    if not any(a.installed and a.home.resolve() == here for a in bundled_agents()):
        return "Tapez /uqac resume dans une conversation avec l'agent uqac (Agents → uqac)."
    inject = getattr(ctx, "inject_message", None)
    if inject is None:
        return "/uqac resume fonctionne dans une conversation avec l'agent uqac, pas dans un terminal."
    try:
        root = _uqac_root(folder.strip().strip('"«» ')) if folder.strip() else None
        if folder.strip() and root is None:
            return (f"« {folder.strip()} » n'est pas un dossier de projet UQAC. Tapez /uqac resume sans dossier pour "
                    "choisir dans la liste.")
        accepted = inject(_resume_prompt_for(root) if root else _RESUME_PROMPT, role="user",
                          session_key=session_key or None)
    except Exception as exc:
        return f"Impossible de reprendre un projet : {exc}"
    if not accepted:
        return ("Impossible de reprendre un projet dans cette conversation. Tapez /uqac init, approuvez ce qu'il "
                "propose, puis redémarrez Hermes Desktop.")
    if folder.strip():
        return f"Reprendre « {_project_name(_uqac_root(folder.strip().strip(chr(34) + '«» ')))} » : l'agent relit où vous en étiez et continue."
    return "Reprendre un projet UQAC : l'agent vous demande lequel, puis continue là où vous vous êtes arrêté."


def new_project(ctx, session_key: str) -> str:
    """Start a new project in the calling chat (a bundled agent's): the agent asks the name and the folder."""
    here = _current_home().resolve()
    if not any(a.installed and a.home.resolve() == here for a in bundled_agents()):
        return "Tapez /uqac newProject dans une conversation avec l'agent uqac (Agents → uqac)."
    inject = getattr(ctx, "inject_message", None)
    if inject is None:
        return "/uqac newProject fonctionne dans une conversation avec l'agent uqac, pas dans un terminal."
    try:
        accepted = inject(_NEW_PROJECT_PROMPT, role="user", session_key=session_key or None)
    except Exception as exc:
        return f"Impossible de démarrer le nouveau projet : {exc}"
    if not accepted:
        return ("Impossible de démarrer le nouveau projet dans cette conversation. Tapez /uqac init, approuvez ce "
                "qu'il propose, puis redémarrez Hermes Desktop.")
    return "Nouveau projet UQAC : l'agent vous demande son nom et son dossier."


@reports_errors
def run(raw_args: str, *, session_key: str = "", ctx=None) -> str:
    action, _, rest = (raw_args or "").strip().partition(" ")
    action, rest = action.lower(), rest.strip()
    if action == "init":
        return init(rest, session_key=session_key, ctx=ctx)
    if action in ("newproject", "nouveau", "nouveauprojet"):
        return new_project(ctx, session_key)
    if action in ("resume", "reprendre", "continue"):
        return resume_project(ctx, session_key, rest)
    if action in ("recommencer", "restartphase", "restart-phase"):
        return restart_phase_command(ctx, session_key, rest)
    if action in ("update", "maj"):
        return update(ctx, session_key)
    if action == "update-agents":
        return update_agents()
    if action in ("status", "etat", "état"):
        return status()
    return USAGE


# --- Entry points ---------------------------------------------------------------------------------

def make_chat_command(ctx):
    """Handler for ``/uqac``, bound to the plugin context: local chats only."""
    def chat_command(raw_args: str, *, platform: str = "", session_key: str = "", **_: Any) -> str:
        if (platform or "").lower() not in LOCAL_PLATFORMS:
            return "/uqac fonctionne seulement dans une conversation sur cet ordinateur (Hermes Desktop, CLI ou TUI)."
        # /uqac init asks with Yes / No buttons on a background thread, so this command returns at once:
        # Hermes Desktop closes its connection when a command blocks for more than 60 s.
        return run(raw_args, session_key=session_key, ctx=ctx)
    return chat_command


def setup_cli(subparser) -> None:
    subs = subparser.add_subparsers(dest="uqac_action")
    p = subs.add_parser("init", help="Installer l'agent et les plugins UQAC : demande avant chacun")
    p.add_argument("words", nargs="*", default=[], help="numéros ou noms à approuver, `all` (sans question), ou `video` (vidéos des phases)")
    subs.add_parser("update", help="Mettre le plugin UQAC à jour depuis GitHub, dans chaque agent")
    subs.add_parser("update-agents", help="Mettre les agents UQAC installés à la version fournie avec le plugin")
    subs.add_parser("status", help="L'état des plugins UQAC dans chaque agent")
    subparser.set_defaults(func=cli_command)


def cli_command(args) -> None:
    action = getattr(args, "uqac_action", "") or ""
    words = getattr(args, "words", None) or []
    with _progress_scope(_Progress(echo=True)):
        if action == "init" and not words and sys.stdin.isatty():
            _interactive_init()
            return
        print(run(f"{action} {' '.join(words)}".strip()))
