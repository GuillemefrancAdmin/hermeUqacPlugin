"""Install, update and set up the Hermes agents bundled in this plugin (``agents/<name>/``).

Used by the ``/uqac`` chat command and the ``hermes uqac`` terminal command. Nothing here runs on its
own: every action starts from a command the user typed.

Each agent is a Hermes agent distribution in ``agents/<folder>/`` (``distribution.yaml``, ``SOUL.md``,
``config.yaml``). Its name comes from ``distribution.yaml``; the plugins it needs come from its
``config.yaml`` (``plugins.enabled``); how to install each plugin comes from ``agents/plugins.yaml``.
"""

from __future__ import annotations

import os
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

PLUGIN_NAME = "uqac-project-management"
AGENTS_DIR = Path(__file__).resolve().parent / "agents"
PLUGIN_SOURCES_FILE = AGENTS_DIR / "plugins.yaml"

# Chat surfaces on this computer. Messaging platforms (Telegram, Discord, ...) are refused: anyone in
# such a chat could otherwise install software on this machine.
LOCAL_PLATFORMS = {"", "local", "cli", "tui", "desktop"}

INSTALL_TIMEOUT_S = 600
CONFIG_TIMEOUT_S = 120

SECTION_NAME = "uqac"
SECTION_ID = "sec-uqac"  # stable, so every run and every machine files the agents into the same section

USAGE = (
    "Usage: /uqac <init|setup|cadrage|status|help> [agent]\n"
    "  init [agent]       Install the bundled agents (or update them), then list the plugins to approve.\n"
    "                     A fresh install copies this agent's model and provider (with its key).\n"
    "  setup [agent]      List the UQAC plugins missing or off in every agent. Installs nothing.\n"
    "  setup confirm <plugin> [agent]\n"
    "                     Approve one plugin: install it (or turn it on) where it is missing.\n"
    "  cadrage [projet]   Start the Cadrage of a UQAC project, in a chat with a bundled agent.\n"
    "  status             The state of the UQAC plugins in every agent.\n"
    "  help               Show this message.\n"
    "Without [agent], init acts on every bundled agent and setup on every agent of this Hermes."
)


# --- Small helpers --------------------------------------------------------------------------------

def _read_yaml(path: Path) -> dict[str, Any]:
    try:
        import yaml
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _write_yaml(path: Path, data: dict[str, Any]) -> None:
    import yaml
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

    def required_plugins(self) -> list[str]:
        """The plugins listed in the bundled config.yaml, with this plugin always first."""
        cfg = _read_yaml(self.source / "config.yaml").get("plugins") or {}
        names = [str(n) for n in (cfg.get("enabled") or []) if str(n).strip()] if isinstance(cfg, dict) else []
        return [PLUGIN_NAME, *[n for n in names if n != PLUGIN_NAME]]


def bundled_agents() -> list[Agent]:
    agents = []
    for manifest in sorted(AGENTS_DIR.glob("*/distribution.yaml")):
        name = str(_read_yaml(manifest).get("name") or "").strip()
        if name:
            agents.append(Agent(name, manifest.parent.resolve()))
    return agents


def _pick(agent_name: str) -> tuple[list[Agent], str | None]:
    """The agents a command acts on, or an error message."""
    agents = bundled_agents()
    if not agents:
        return [], f"No agents are bundled in this plugin ({AGENTS_DIR}). Reinstall the plugin."
    if not agent_name:
        return agents, None
    chosen = [a for a in agents if a.name == agent_name]
    if not chosen:
        return [], f"No bundled agent named « {agent_name} ». Bundled: {', '.join(a.name for a in agents)}."
    return chosen, None


def _plugin_sources() -> dict[str, str]:
    """Plugin name → what to give `hermes plugins install` (agents/plugins.yaml); default: the name."""
    data = _read_yaml(PLUGIN_SOURCES_FILE)
    return {str(k): str(v) for k, v in data.items() if str(v).strip()}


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
        return f"Section: left in « {bots.get('sectionName') or bots['sectionId']} », where it already is."

    ui_meta["hermes-bots"] = {**bots, "sectionId": _section_id_in_use(), "sectionName": SECTION_NAME}
    data["ui_meta"] = ui_meta
    revisions = data.get("_ui_meta_revisions") if isinstance(data.get("_ui_meta_revisions"), dict) else {}
    current = revisions.get("hermes-bots", 0)
    revisions["hermes-bots"] = (current if isinstance(current, int) and not isinstance(current, bool) else 0) + 1
    data["_ui_meta_revisions"] = revisions
    try:
        _write_yaml(path, data)
    except Exception as exc:  # the agent works without a section: report, never fail the install
        return f"Section: could not file the agent into « {SECTION_NAME} » ({exc})."
    return f"Section: filed into « {SECTION_NAME} » in Hermes Desktop's Agents list."


# --- Copying the model setup ----------------------------------------------------------------------

def _copy_model_setup(agent: Agent) -> list[str]:
    """Copy the calling agent's model, provider and provider key to *agent*."""
    src_home = _current_home()
    if src_home.resolve() == agent.home.resolve():
        return [f"Model: not copied (this command ran inside {agent.label} itself)."]

    src = _read_yaml(src_home / "config.yaml")
    model = src.get("model") if isinstance(src.get("model"), dict) else {}
    provider = str(model.get("provider") or "").strip()
    if not provider:
        return [f"Model: not copied (this agent has no model set). Pick one for {agent.label} in Hermes Desktop."]

    settings: list[tuple[str, str]] = []
    notes: list[str] = []
    key_env = ""
    if provider.startswith("custom:"):
        name = provider.split(":", 1)[1]
        providers = src.get("providers") if isinstance(src.get("providers"), dict) else {}
        entry = providers.get(name) if isinstance(providers.get(name), dict) else {}
        for field, value in entry.items():
            if field == "api_key":
                notes.append(f"the provider's inline api_key was not copied; set it for {agent.label} yourself")
                continue
            if isinstance(value, (str, int, float, bool)):
                settings.append((f"providers.{name}.{field}", str(value)))
            else:
                notes.append(f"providers.{name}.{field} was not copied (not a single value)")
        key_env = str(entry.get("key_env") or "").strip()
    settings.append(("model.provider", provider))
    for field in ("default", "base_url"):
        value = model.get(field)
        if isinstance(value, (str, int, float)) and str(value):
            settings.append((f"model.{field}", str(value)))

    for path, value in settings:
        code, out = _run_hermes(["-p", agent.name, "config", "set", path, value], CONFIG_TIMEOUT_S)
        if code != 0:
            return [f"Model: copy failed at {path}.", _tail(out)]

    report = [f"Model: copied provider « {provider} » and model « {model.get('default', '')} »."]
    if key_env:
        value = os.environ.get(key_env) or _read_env_value(src_home / ".env", key_env)
        if value:
            _set_env_value(agent.home / ".env", key_env, value)
            report.append(f"Key: copied {key_env} to {agent.label}'s .env.")
        else:
            report.append(f"Key: {key_env} was not found in this agent; add it to {agent.label}'s .env.")
    report.extend(f"Note: {n}." for n in notes)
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


def _allow_cadrage(agent: HermesAgent) -> str | None:
    """In a bundled agent, let /uqac cadrage start a turn (Hermes allows it only with this setting)."""
    if agent.name not in {a.name for a in bundled_agents()}:
        return None
    path = f"plugins.entries.{PLUGIN_NAME}.allow_gateway_injection"
    if (((_read_yaml(agent.home / "config.yaml").get("plugins") or {}).get("entries") or {})
            .get(PLUGIN_NAME) or {}).get("allow_gateway_injection") is True:
        return None
    code, out = _run_hermes(["-p", agent.name, "config", "set", path, "true"], CONFIG_TIMEOUT_S)
    return ("✓ /uqac cadrage allowed to start a turn" if code == 0
            else f"✗ could not allow /uqac cadrage to start a turn:\n{_tail(out, 4)}")


def _preview(targets: list[HermesAgent], plugins: list[str], sources: dict[str, str]) -> str:
    """What setup would do in each agent; installs nothing."""
    blocks, todo = [], []
    for agent in targets:
        lines = []
        for name, version, state in _plugin_states(agent.home, plugins):
            if state == "enabled":
                lines.append(f"  ✓ {name} {version} — on")
            elif state == "disabled":
                lines.append(f"  • {name} {version} — installed but off: would be turned on")
            else:
                lines.append(f"  • {name} — missing: would be installed from « {sources.get(name, name)} », with its Python packages")
            if state != "enabled" and name not in todo:
                todo.append(name)
        note = _allow_cadrage(agent)
        blocks.append("\n".join([f"{agent.label}:", *lines, *([f"  {note}"] if note else [])]))
    if not todo:
        blocks.append("Every UQAC plugin is installed and on. Nothing to approve.")
    else:
        only = f" {targets[0].name}" if len(targets) == 1 else ""
        blocks.append("Nothing was installed. Approve each plugin you want, one at a time:\n"
                      + "\n".join(f"  /uqac setup confirm {n}{only}" for n in todo)
                      + ("\nAdd an agent's name at the end to act on that agent only." if not only else ""))
    return "\n\n".join(blocks)


def _confirm(plugin: str, targets: list[HermesAgent], sources: dict[str, str]) -> str:
    """Install or turn on one approved plugin in each target agent that lacks it."""
    lines = []
    for agent in targets:
        (_n, version, state), = _plugin_states(agent.home, [plugin])
        if state == "enabled":
            lines.append(f"✓ {agent.label}: {plugin} {version} — already on")
            continue
        if state == "missing":
            args = ["-p", agent.name, "plugins", "install", sources.get(plugin, plugin), "--enable", "--yes-deps"]
            verb = "installed and turned on"
        else:
            args = ["-p", agent.name, "plugins", "enable", plugin]
            verb = "turned on"
        code, out = _run_hermes(args, INSTALL_TIMEOUT_S)
        lines.append(f"✓ {agent.label}: {plugin} — {verb}" if code == 0
                     else f"✗ {agent.label}: {plugin} — failed (exit {code}):\n{_tail(out, 6)}")
    left = sorted({n for agent in targets for n, _v, st in _plugin_states(agent.home, all_required_plugins())
                   if st != "enabled"})
    lines.append("All UQAC plugins are on. Restart Hermes Desktop so the agents load them." if not left
                 else f"Still to approve: {', '.join(left)} (see /uqac setup).")
    return "\n".join(lines)


# --- Install / update -----------------------------------------------------------------------------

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
    return f"Source: now updated from this plugin (was {recorded or 'unknown'})."


def _init_one(agent: Agent) -> str:
    if agent.installed:
        switched = _point_at_bundled_source(agent)
        code, out = _run_hermes(["profile", "update", agent.name, "-y"], INSTALL_TIMEOUT_S)
        if code != 0 or "cancelled" in out.lower():
            return f"Update of {agent.label} failed (exit {code}):\n{_tail(out)}"
        head = [f"{agent.label} is updated to version {agent.version}. Its model and settings were kept.",
                *([switched] if switched else []), _file_into_section(agent)]
    else:
        code, out = _run_hermes(["profile", "install", str(agent.source), "-y"], INSTALL_TIMEOUT_S)
        if code != 0 or "cancelled" in out.lower() or not agent.installed:
            return f"Install of {agent.label} failed (exit {code}):\n{_tail(out)}"
        head = [f"{agent.label} is installed at version {agent.version}.",
                *_copy_model_setup(agent), _file_into_section(agent)]
    return "\n".join(head)


# --- Commands -------------------------------------------------------------------------------------

def init(agent_name: str = "") -> str:
    """Install or update the bundled agents (or the one named), then show what plugins each agent
    still needs. No plugin is installed without its own /uqac setup confirm."""
    agents, error = _pick(agent_name)
    if error:
        return error
    parts = [_init_one(a) for a in agents]
    parts.append(setup(agent_name))
    return "\n\n".join(parts)


def setup(args: str = "") -> str:
    """``[agent]``: show what is missing in every agent (or the one named); installs nothing.
    ``confirm <plugin> [agent]``: install or turn on that one plugin, the user's approval."""
    words = args.split()
    confirm = bool(words) and words[0].lower() == "confirm"
    if confirm:
        words = words[1:]
        if not words:
            return "Name the plugin to approve: /uqac setup confirm <plugin> [agent]. /uqac setup lists them."
        plugin, words = words[0], words[1:]
    agent_name = words[0] if words else ""
    targets = existing_agents()
    if agent_name:
        targets = [a for a in targets if a.name == agent_name]
        if not targets:
            return (f"No agent named « {agent_name} » in this Hermes. "
                    f"Agents: {', '.join(a.name for a in existing_agents())}.")
    plugins, sources = all_required_plugins(), _plugin_sources()
    if not confirm:
        return _preview(targets, plugins, sources)
    if plugin not in plugins:
        return f"« {plugin} » is not a UQAC plugin. /uqac setup confirm only accepts: {', '.join(plugins)}."
    return _confirm(plugin, targets, sources)


def status() -> str:
    """Every agent of this Hermes: version for bundled ones, and the state of each UQAC plugin."""
    bundled = {a.name: a for a in bundled_agents()}
    plugins = all_required_plugins()
    blocks = []
    for name in bundled:
        if not bundled[name].installed:
            blocks.append(f"« {name} »: not installed. Run /uqac init {name}.")
    for agent in existing_agents():
        head = (f"{agent.label}, version {bundled[agent.name].version}" if agent.name in bundled
                else agent.label)
        rows = [f"  {n:<24} {state:<9} {ver}" for n, ver, state in _plugin_states(agent.home, plugins)]
        blocks.append("\n".join([head, *rows]))
    return "\n\n".join(blocks)


def cadrage(project: str, inject, session_key: str) -> str:
    """Start the Cadrage in the calling chat (a bundled agent's) by queuing a user turn there."""
    here = _current_home().resolve()
    if not any(a.installed and a.home.resolve() == here for a in bundled_agents()):
        return "Type /uqac cadrage in a chat with a UQAC agent (Agents → uqac)."
    project = project.strip()
    text = ("Lance le cadrage (grill) du projet UQAC « " + project + " », selon la procédure de cadrage de tes instructions."
            if project else
            "Lance le cadrage (grill) d'un projet UQAC selon la procédure de cadrage de tes instructions. "
            "Commence par me demander de quel projet il s'agit, en me proposant les projets UQAC que tu trouves.")
    try:
        accepted = inject(text, role="user", session_key=session_key or None)
    except Exception as exc:
        return f"Could not start the Cadrage: {exc}"
    if not accepted:
        return "Could not start the Cadrage in this chat. Run /uqac setup (it allows /uqac cadrage), then restart Hermes Desktop."
    return "Cadrage started."


def run(raw_args: str, *, inject=None, session_key: str = "") -> str:
    action, _, rest = (raw_args or "").strip().partition(" ")
    action, rest = action.lower(), rest.strip()
    if action == "init":
        return init(rest)
    if action == "setup":
        return setup(rest)
    if action == "status":
        return status()
    if action == "cadrage":
        if inject is None:
            return "/uqac cadrage works in a chat with a UQAC agent, not in a terminal."
        return cadrage(rest, inject, session_key)
    return USAGE


# --- Entry points ---------------------------------------------------------------------------------

def make_chat_command(ctx):
    """Handler for ``/uqac``, bound to the plugin context: local chats only."""
    def chat_command(raw_args: str, *, platform: str = "", session_key: str = "", **_: Any) -> str:
        if (platform or "").lower() not in LOCAL_PLATFORMS:
            return "/uqac only works in a chat on this computer (Hermes Desktop, CLI or TUI)."
        return run(raw_args, inject=getattr(ctx, "inject_message", None), session_key=session_key)
    return chat_command


def setup_cli(subparser) -> None:
    subs = subparser.add_subparsers(dest="uqac_action")
    p = subs.add_parser("init", help="Install the bundled agents (or update them), then list the plugins to approve")
    p.add_argument("agent", nargs="?", default="", help="Only this agent (default: all)")
    p = subs.add_parser("setup", help="List the UQAC plugins to approve; `setup confirm <plugin> [agent]` installs one")
    p.add_argument("words", nargs="*", default=[], help="[agent] | confirm <plugin> [agent]")
    subs.add_parser("status", help="The state of the UQAC plugins in every agent")
    subparser.set_defaults(func=cli_command)


def cli_command(args) -> None:
    action = getattr(args, "uqac_action", "") or ""
    rest = " ".join(getattr(args, "words", None) or [getattr(args, "agent", "") or ""])
    print(run(f"{action} {rest}".strip()))
