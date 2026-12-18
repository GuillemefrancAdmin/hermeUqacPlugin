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
AGENT_REPO = "github.com/GuillemefrancAdmin/hermeUqacAgent"

# Chat surfaces on this computer. Messaging platforms (Telegram, Discord, ...) are refused: anyone in
# such a chat could otherwise install software on this machine.
LOCAL_PLATFORMS = {"", "local", "cli", "tui", "desktop"}

INSTALL_TIMEOUT_S = 600
CONFIG_TIMEOUT_S = 120

USAGE = (
    "Usage: /uqac <init|status|help>\n"
    "  init    Install the « uqac » agent, or update it when already installed.\n"
    "          A fresh install also copies this agent's model and provider (with its key) to « uqac ».\n"
    "  status  Show whether the « uqac » agent is installed, and its version.\n"
    "  help    Show this message."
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


# --- Commands -------------------------------------------------------------------------------------

def install_or_update() -> str:
    if _is_installed():
        code, out = _run_hermes(["profile", "update", AGENT_NAME, "-y"], INSTALL_TIMEOUT_S)
        if code != 0 or "cancelled" in out.lower():
            return f"Update of the « uqac » agent failed (exit {code}):\n{_tail(out)}"
        return (f"The « uqac » agent is updated{_version_suffix()}. Its model and settings were kept.\n"
                "Open it in Hermes Desktop (Agents → uqac).")

    code, out = _run_hermes(["profile", "install", AGENT_REPO, "-y"], INSTALL_TIMEOUT_S)
    if code != 0 or "cancelled" in out.lower() or not _is_installed():
        return f"Install of the « uqac » agent failed (exit {code}):\n{_tail(out)}"
    lines = ["The « uqac » agent is installed.", *_copy_model_setup(),
             "Next: open Agents → uqac in Hermes Desktop and say « configure-toi » to install its plugins."]
    return "\n".join(lines)


def status() -> str:
    if not _is_installed():
        return "The « uqac » agent is not installed. Run /uqac init."
    code, out = _run_hermes(["profile", "info", AGENT_NAME], CONFIG_TIMEOUT_S)
    return _tail(out, 20) if code == 0 else f"The « uqac » agent is installed, but its info failed:\n{_tail(out)}"


def run(action: str) -> str:
    action = (action or "").strip().lower()
    if action == "init":
        return install_or_update()
    if action == "status":
        return status()
    return USAGE


# --- Entry points ---------------------------------------------------------------------------------

def chat_command(raw_args: str, *, platform: str = "", **_: Any) -> str:
    """Handler for ``/uqac``: local chats only."""
    if (platform or "").lower() not in LOCAL_PLATFORMS:
        return "/uqac only works in a chat on this computer (Hermes Desktop, CLI or TUI)."
    return run(raw_args)


def setup_cli(subparser) -> None:
    subs = subparser.add_subparsers(dest="uqac_agent_action")
    subs.add_parser("init", help="Install the « uqac » agent, or update it when already installed")
    subs.add_parser("status", help="Show whether the « uqac » agent is installed, and its version")
    subparser.set_defaults(func=cli_command)


def cli_command(args) -> None:
    print(run(getattr(args, "uqac_agent_action", "") or ""))
