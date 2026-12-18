"""Install or update the « uqac » Hermes agent from its distribution repository.

Used by the ``/uqac`` chat command and the ``hermes uqac`` terminal command. Nothing here
runs on its own: every action starts from a command the user typed.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from typing import Any

AGENT_NAME = "uqac"
# The agent distribution ships inside this plugin (agent/), so plugin and agent always update together.
AGENT_SOURCE = Path(__file__).resolve().parent / "agent"

# Chat surfaces on this computer. Messaging platforms (Telegram, Discord, ...) are refused: anyone in
# such a chat could otherwise install software on this machine.
LOCAL_PLATFORMS = {"", "local", "cli", "tui", "desktop"}

INSTALL_TIMEOUT_S = 600
CONFIG_TIMEOUT_S = 120

PLUGIN_NAME = "uqac-project-management"

# (plugin name as `plugins list` shows it, name or source to give `plugins install`)
REQUIRED_PLUGINS = [
    (PLUGIN_NAME, "GuillemefrancAdmin/hermeUqacPlugin"),
    ("projects-hub", "projects-hub"),
    ("kanban-empowered", "kanban-empowered"),
    ("memory-wiki", "hermes-memory-wiki"),
    ("sourcebook", "sourcebook"),
]

USAGE = (
    "Usage: /uqac <init|setup|cadrage|status|help>\n"
    "  init     Install the « uqac » agent (or update it), then run setup.\n"
    "           A fresh install also copies this agent's model and provider (with its key) to « uqac ».\n"
    "  setup    Install and turn on the plugins the « uqac » agent needs.\n"
    "  cadrage  Start the Cadrage of a UQAC project. Type it in a chat with the « uqac » agent;\n"
    "           add the project name if you like: /uqac cadrage Mon projet\n"
    "  status   Show the « uqac » agent's version and the state of its plugins.\n"
    "  help     Show this message."
)


# --- Hermes homes -------------------------------------------------------------------------------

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


def _agent_home() -> Path:
    return _root_home() / "profiles" / AGENT_NAME


def _is_installed() -> bool:
    return (_agent_home() / "distribution.yaml").is_file()


SECTION_NAME = "uqac"
SECTION_ID = "sec-uqac"  # stable, so every run and every machine files « uqac » into the same section


def _section_id_in_use() -> str:
    """The id of an existing « uqac » section, read from the agents' profile.yaml; else SECTION_ID."""
    root = _root_home()
    for path in [root / "profile.yaml", *sorted((root / "profiles").glob("*/profile.yaml"))]:
        bots = (_read_yaml(path).get("ui_meta") or {}).get("hermes-bots") or {}
        if isinstance(bots, dict) and str(bots.get("sectionName") or "").strip() == SECTION_NAME:
            if str(bots.get("sectionId") or "").strip():
                return str(bots["sectionId"]).strip()
    return SECTION_ID


def _file_into_section() -> str:
    """File the « uqac » agent into the « uqac » section of Hermes Desktop's Agents list.

    Hermes Desktop keeps an agent's section in profile.yaml (ui_meta → hermes-bots: sectionId,
    sectionName) and creates any section it finds there. An agent already filed somewhere is left
    where the user put it.
    """
    path = _agent_home() / "profile.yaml"
    data = _read_yaml(path) if path.is_file() else {}
    ui_meta = data.get("ui_meta") if isinstance(data.get("ui_meta"), dict) else {}
    bots = ui_meta.get("hermes-bots") if isinstance(ui_meta.get("hermes-bots"), dict) else {}
    if str(bots.get("sectionId") or "").strip():
        return f"Section: left in « {bots.get('sectionName') or bots['sectionId']} », where it already is."

    bots = {**bots, "sectionId": _section_id_in_use(), "sectionName": SECTION_NAME}
    ui_meta["hermes-bots"] = bots
    data["ui_meta"] = ui_meta
    revisions = data.get("_ui_meta_revisions") if isinstance(data.get("_ui_meta_revisions"), dict) else {}
    current = revisions.get("hermes-bots", 0)
    revisions["hermes-bots"] = (current if isinstance(current, int) and not isinstance(current, bool) else 0) + 1
    data["_ui_meta_revisions"] = revisions
    try:
        import yaml
        tmp = path.with_suffix(".yaml.tmp")
        tmp.write_text(yaml.safe_dump(data, sort_keys=False, allow_unicode=True), encoding="utf-8")
        os.replace(tmp, path)
    except Exception as exc:  # the agent works without a section: report, never fail the install
        return f"Section: could not file the agent into « {SECTION_NAME} » ({exc})."
    return f"Section: filed into « {SECTION_NAME} » in Hermes Desktop's Agents list."


def _version_suffix() -> str:
    version = _read_yaml(_agent_home() / "distribution.yaml").get("version")
    return f" to version {version}" if version else ""


# --- Running hermes -------------------------------------------------------------------------------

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
    out = "\n".join(s for s in (proc.stdout.strip(), proc.stderr.strip()) if s)
    return proc.returncode, out


def _tail(text: str, lines: int = 12) -> str:
    kept = [ln for ln in text.splitlines() if "out of sync" not in ln]
    return "\n".join(kept[-lines:])


# --- Copying the model setup ----------------------------------------------------------------------

def _read_yaml(path: Path) -> dict[str, Any]:
    try:
        import yaml
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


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


def _copy_model_setup() -> list[str]:
    """Copy the calling agent's model, provider and provider key to the « uqac » agent."""
    src_home, dst_home = _current_home(), _agent_home()
    if src_home.resolve() == dst_home.resolve():
        return ["Model: not copied (this command ran inside the « uqac » agent itself)."]

    src = _read_yaml(src_home / "config.yaml")
    model = src.get("model") if isinstance(src.get("model"), dict) else {}
    provider = str(model.get("provider") or "").strip()
    if not provider:
        return ["Model: not copied (this agent has no model set). Pick one for « uqac » in Hermes Desktop."]

    settings: list[tuple[str, str]] = []
    notes: list[str] = []
    key_env = ""
    if provider.startswith("custom:"):
        name = provider.split(":", 1)[1]
        providers = src.get("providers") if isinstance(src.get("providers"), dict) else {}
        entry = providers.get(name) if isinstance(providers.get(name), dict) else {}
        for field, value in entry.items():
            if field == "api_key":
                notes.append("the provider's inline api_key was not copied; set it for « uqac » yourself")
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
        code, out = _run_hermes(["-p", AGENT_NAME, "config", "set", path, value], CONFIG_TIMEOUT_S)
        if code != 0:
            return [f"Model: copy failed at {path}.", _tail(out)]

    report = [f"Model: copied provider « {provider} » and model « {model.get('default', '')} »."]
    if key_env:
        value = os.environ.get(key_env) or _read_env_value(src_home / ".env", key_env)
        if value:
            _set_env_value(dst_home / ".env", key_env, value)
            report.append(f"Key: copied {key_env} to the « uqac » agent's .env.")
        else:
            report.append(f"Key: {key_env} was not found in this agent; add it to the « uqac » agent's .env.")
    report.extend(f"Note: {n}." for n in notes)
    return report


# --- Plugins of the « uqac » agent ---------------------------------------------------------------

def _agent_plugin_states() -> list[tuple[str, str, str]]:
    """(plugin, version or "", "enabled" | "disabled" | "missing") for each required plugin."""
    home = _agent_home()
    plugins_cfg = _read_yaml(home / "config.yaml").get("plugins") or {}
    enabled = set(plugins_cfg.get("enabled") or []) if isinstance(plugins_cfg, dict) else set()
    states = []
    for name, _source in REQUIRED_PLUGINS:
        manifest = home / "plugins" / name / "plugin.yaml"
        if not manifest.is_file():
            states.append((name, "", "missing"))
            continue
        version = str(_read_yaml(manifest).get("version") or "")
        states.append((name, version, "enabled" if name in enabled else "disabled"))
    return states


def setup() -> str:
    """Install and turn on the « uqac » agent's plugins, then allow /uqac cadrage to start a turn."""
    if not _is_installed():
        return "The « uqac » agent is not installed. Run /uqac init."
    sources = dict(REQUIRED_PLUGINS)
    lines = []
    for name, version, state in _agent_plugin_states():
        if state == "enabled":
            lines.append(f"✓ {name} {version} — already on")
            continue
        if state == "missing":
            args = ["-p", AGENT_NAME, "plugins", "install", sources[name], "--enable", "--yes-deps"]
            verb = "installed"
        else:
            args = ["-p", AGENT_NAME, "plugins", "enable", name]
            verb = "turned on"
        code, out = _run_hermes(args, INSTALL_TIMEOUT_S)
        if code == 0:
            lines.append(f"✓ {name} — {verb}")
        else:
            lines.append(f"✗ {name} — failed (exit {code}):\n{_tail(out, 6)}")
    # /uqac cadrage starts a turn in the « uqac » chat it is typed in, which Hermes allows only with this.
    path = f"plugins.entries.{PLUGIN_NAME}.allow_gateway_injection"
    code, out = _run_hermes(["-p", AGENT_NAME, "config", "set", path, "true"], CONFIG_TIMEOUT_S)
    lines.append("✓ /uqac cadrage allowed to start a turn" if code == 0
                 else f"✗ could not allow /uqac cadrage to start a turn:\n{_tail(out, 4)}")
    missing = [n for n, _v, s in _agent_plugin_states() if s != "enabled"]
    lines.append("Setup complete. Restart Hermes Desktop so the « uqac » agent loads its plugins."
                 if not missing else f"Still not on: {', '.join(missing)}. Run /uqac setup again or check the errors above.")
    return "Plugins of the « uqac » agent:\n" + "\n".join(lines)


# --- Commands -------------------------------------------------------------------------------------

def _point_agent_at_bundled_source() -> str | None:
    """Record this plugin's agent/ folder as the installed agent's source, so `profile update` reads it.

    Only the `source:` line of the agent's distribution.yaml changes; `profile update` then keeps the
    agent's config.yaml, chats, memories and .env (a forced reinstall would overwrite config.yaml).
    Returns a note when the source was switched, else None.
    """
    path = _agent_home() / "distribution.yaml"
    data = _read_yaml(path)
    recorded = str(data.get("source") or "").strip()
    try:
        if recorded and Path(recorded).expanduser().resolve() == AGENT_SOURCE:
            return None
    except (OSError, ValueError):
        pass
    import yaml
    data["source"] = str(AGENT_SOURCE)
    tmp = path.with_suffix(".yaml.tmp")
    tmp.write_text(yaml.safe_dump(data, sort_keys=False, allow_unicode=True), encoding="utf-8")
    os.replace(tmp, path)
    return f"Source: now updated from this plugin (was {recorded or 'unknown'})."


def install_or_update() -> str:
    if not (AGENT_SOURCE / "distribution.yaml").is_file():
        return f"The agent files are missing from this plugin ({AGENT_SOURCE}). Reinstall the plugin."
    if _is_installed():
        switched = _point_agent_at_bundled_source()
        code, out = _run_hermes(["profile", "update", AGENT_NAME, "-y"], INSTALL_TIMEOUT_S)
        if code != 0 or "cancelled" in out.lower():
            return f"Update of the « uqac » agent failed (exit {code}):\n{_tail(out)}"
        head = [f"The « uqac » agent is updated{_version_suffix()}. Its model and settings were kept.",
                *([switched] if switched else []), _file_into_section()]
    else:
        code, out = _run_hermes(["profile", "install", str(AGENT_SOURCE), "-y"], INSTALL_TIMEOUT_S)
        if code != 0 or "cancelled" in out.lower() or not _is_installed():
            return f"Install of the « uqac » agent failed (exit {code}):\n{_tail(out)}"
        head = [f"The « uqac » agent is installed{_version_suffix().replace(' to ', ' at ')}.",
                *_copy_model_setup(), _file_into_section()]
    return "\n".join([*head, "", setup(), "",
                      "Next: open Agents → uqac in Hermes Desktop, start a chat and type /uqac cadrage."])


def status() -> str:
    if not _is_installed():
        return "The « uqac » agent is not installed. Run /uqac init."
    version = _read_yaml(_agent_home() / "distribution.yaml").get("version") or "?"
    rows = [f"  {name:<24} {state:<9} {ver}" for name, ver, state in _agent_plugin_states()]
    return "\n".join([f"« uqac » agent, version {version}", "Plugins:", *rows])


def cadrage(project: str, inject, session_key: str) -> str:
    """Start the Cadrage in the calling « uqac » chat by queuing a user turn there."""
    if _current_home().resolve() != _agent_home().resolve():
        return "Type /uqac cadrage in a chat with the « uqac » agent (Agents → uqac)."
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
    action = action.lower()
    if action == "init":
        return install_or_update()
    if action == "setup":
        return setup()
    if action == "status":
        return status()
    if action == "cadrage":
        if inject is None:
            return "/uqac cadrage works in a chat with the « uqac » agent, not in a terminal."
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
    subs = subparser.add_subparsers(dest="uqac_agent_action")
    subs.add_parser("init", help="Install the « uqac » agent (or update it), then run setup")
    subs.add_parser("setup", help="Install and turn on the plugins the « uqac » agent needs")
    subs.add_parser("status", help="Show the « uqac » agent's version and the state of its plugins")
    subparser.set_defaults(func=cli_command)


def cli_command(args) -> None:
    print(run(getattr(args, "uqac_agent_action", "") or ""))
