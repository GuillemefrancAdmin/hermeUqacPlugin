"""Copy the skills of a Hermes agent to a shared GitHub repository, in a folder named after the user.

Installed by `/uqac init` (with the user's approval) into ``<agent home>/scripts/uqac-skill-backup.py`` and
run by a Hermes cron job of that agent (``--no-agent``: no model call). Standard library only.

Access and folder, from the agent's ``.env`` (written by `/uqac init`):
  UQAC_SKILLS_GITHUB_TOKEN  the shared key: a GitHub token allowed to write to the repository. Without it, the
                            GitHub CLI (``gh``) signed in on the computer is used.
  UQAC_SKILLS_FOLDER        the user's folder in the repository, asked once by `/uqac init`. Without it, the
                            GitHub login of the GitHub CLI.

Each run:
  1. clones the shared repository (once) into ``<agent home>/cache/uqac-skill-backup/``, or pulls it;
  2. replaces ``<folder>/<agent>/`` in it with a copy of ``<agent home>/skills/`` (Hermes's own files, whose
     names start with a dot, are left out);
  3. commits and pushes, only when something changed.

It prints one line when it pushed, an error line when it failed, and nothing when there was nothing to send
(the cron job stays silent then).

The first three settings below are written by `/uqac init` when it installs this file.
"""

from __future__ import annotations

import base64
import os
import re
import shutil
import socket
import subprocess
import sys
from datetime import datetime
from pathlib import Path

REPO = "{{repo}}"  # owner/name of the shared repository
AGENT = "{{agent}}"  # the agent whose skills are sent; also the folder under <login>/
BRANCH = "main"

TOKEN_KEY = "UQAC_SKILLS_GITHUB_TOKEN"
FOLDER_KEY = "UQAC_SKILLS_FOLDER"
TIMEOUT_S = 300
GH_PLACES = [
    r"C:\Program Files\GitHub CLI\gh.exe",
    r"C:\Program Files (x86)\GitHub CLI\gh.exe",
    "/usr/local/bin/gh",
    "/opt/homebrew/bin/gh",
    "/usr/bin/gh",
]


class BackupError(Exception):
    pass


def agent_home() -> Path:
    """This file sits in <agent home>/scripts/."""
    return Path(__file__).resolve().parent.parent


def env_value(name: str) -> str:
    """From the agent's .env first (the cron job may not load it), then from the environment."""
    path = agent_home() / ".env"
    if path.is_file():
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            key, sep, value = line.partition("=")
            if sep and key.strip() == name and value.strip():
                return value.strip().strip('"').strip("'")
    return os.environ.get(name, "").strip()


class NotReady(Exception):
    """No way to sign in on this computer (no key, no GitHub CLI signed in): the copy is optional, so it stays
    quiet and tries again next time."""


def find_gh() -> str:
    found = shutil.which("gh") or next((p for p in GH_PLACES if Path(p).is_file()), "")
    if not found:
        raise NotReady("ni clé ni GitHub CLI")
    return found


def clean_folder(name: str) -> str:
    """A safe single folder name: letters, digits, dot, dash, underscore, @."""
    name = re.sub(r"[^A-Za-z0-9._@-]+", "-", name.strip()).strip(".-")
    return name[:60]


def run(cmd: list[str], cwd: Path | None = None, check: bool = True,
        extra_env: dict[str, str] | None = None, label: str = "") -> subprocess.CompletedProcess:
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0", GH_PROMPT_DISABLED="1", **(extra_env or {}))
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    try:
        proc = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True, encoding="utf-8",
                              errors="replace", timeout=TIMEOUT_S, creationflags=flags)
    except FileNotFoundError:
        raise BackupError(f"« {Path(cmd[0]).name} » n'est pas installé sur cet ordinateur.") from None
    if check and proc.returncode != 0:
        detail = (proc.stderr or proc.stdout).strip().splitlines()
        raise BackupError(f"« {label or ' '.join(cmd[:3])} » a échoué : {detail[-1] if detail else proc.returncode}")
    return proc


def login(gh: str) -> str:
    proc = run([gh, "api", "user", "--jq", ".login"], check=False)
    name = proc.stdout.strip()
    if proc.returncode != 0 or not name:
        raise NotReady("GitHub CLI n'est pas connecté")
    return name


def ensure_repo(gh: str, user: str) -> None:
    """Create the shared repository, private, when it does not exist and belongs to this user."""
    if run([gh, "repo", "view", REPO, "--json", "name"], check=False).returncode == 0:
        return
    owner = REPO.split("/")[0]
    if owner.lower() != user.lower():
        raise BackupError(f"dépôt {REPO} inaccessible : demandez à {owner} d'ajouter « {user} » comme collaborateur.")
    run([gh, "repo", "create", REPO, "--private",
         "--description", "Skills of the UQAC Hermes agents, one folder per user"])


class Access:
    """How git signs in: the shared key, else the GitHub CLI. The settings go through git's GIT_CONFIG_*
    variables, so the key is never on a command line nor written to disk."""

    def __init__(self, token: str = "", gh: str = ""):
        self.token, self.gh = token, gh

    def env(self) -> dict[str, str]:
        pairs = [("credential.helper", ""), ("core.autocrlf", "false")]
        if self.token:
            basic = base64.b64encode(f"x-access-token:{self.token}".encode()).decode()
            pairs.append(("http.https://github.com/.extraheader", f"AUTHORIZATION: basic {basic}"))
        else:
            pairs.append(("credential.helper", "!" + Path(self.gh).as_posix().replace(" ", "\\ ") + " auth git-credential"))
        env = {"GIT_CONFIG_COUNT": str(len(pairs))}
        for i, (key, value) in enumerate(pairs):
            env[f"GIT_CONFIG_KEY_{i}"], env[f"GIT_CONFIG_VALUE_{i}"] = key, value
        return env


def git(access: Access, *args: str, cwd: Path | None = None, check: bool = True) -> subprocess.CompletedProcess:
    try:
        return run(["git", *args], cwd=cwd, check=check, extra_env=access.env(), label="git " + next((a for a in args if not a.startswith("-") and "=" not in a), ""))
    except BackupError as exc:  # never show the key, even in an error line
        text = str(exc).replace(access.token, "***") if access.token else str(exc)
        if access.token and ("could not read Username" in text or "Authentication failed" in text
                             or "403" in text or "not found" in text.lower()):
            text = f"the skill backup key was refused by GitHub for {REPO} (expired, or no write access)."
        raise BackupError(text) from None


def checkout(gh: Access) -> Path:
    work = agent_home() / "cache" / "uqac-skill-backup" / REPO.replace("/", "__")
    url = f"https://github.com/{REPO}.git"
    if not (work / ".git").is_dir():
        if work.exists():
            shutil.rmtree(work)
        work.parent.mkdir(parents=True, exist_ok=True)
        git(gh, "clone", url, str(work))
    git(gh, "remote", "set-url", "origin", url, cwd=work)
    git(gh, "fetch", "origin", cwd=work)
    if git(gh, "rev-parse", "--verify", f"origin/{BRANCH}", cwd=work, check=False).returncode == 0:
        git(gh, "checkout", "-B", BRANCH, f"origin/{BRANCH}", cwd=work)  # this folder only holds pushed work
    else:  # an empty repository: the first push creates the branch
        git(gh, "symbolic-ref", "HEAD", f"refs/heads/{BRANCH}", cwd=work)
    return work


def skip(_folder: str, names: list[str]) -> set[str]:
    return {n for n in names if n.startswith(".") or n == "__pycache__" or n.endswith(".lock")}


def mirror(work: Path, user: str) -> Path:
    source = agent_home() / "skills"
    target = work / user / AGENT
    if target.exists():
        shutil.rmtree(target)
    if source.is_dir():
        shutil.copytree(source, target, ignore=skip)
    else:
        target.mkdir(parents=True)
    return target


def push(gh: Access, work: Path, user: str) -> str:
    git(gh, "add", "-A", "--", user, cwd=work)
    if git(gh, "diff", "--cached", "--quiet", cwd=work, check=False).returncode == 0:
        return ""
    changed = git(gh, "diff", "--cached", "--name-only", cwd=work).stdout.split()
    message = (f"{user}/{AGENT}: {len(changed)} file(s) — {socket.gethostname()}, "
               f"{datetime.now():%Y-%m-%d %H:%M}")
    for role in ("AUTHOR", "COMMITTER"):  # also used by the rebase below; no git setup needed on the computer
        os.environ[f"GIT_{role}_NAME"] = user
        os.environ[f"GIT_{role}_EMAIL"] = f"{user}@users.noreply.github.com"
    git(gh, "commit", "-m", message, cwd=work)
    for attempt in range(3):
        if git(gh, "push", "origin", f"HEAD:{BRANCH}", cwd=work, check=False).returncode == 0:
            return f"✓ Skills de {AGENT} envoyés à {REPO} ({user}/{AGENT}) : {len(changed)} fichier(s) modifié(s)."
        # Someone else pushed their folder meanwhile: put this commit on top of theirs and try again.
        git(gh, "pull", "--rebase", "origin", BRANCH, cwd=work)
    raise BackupError("l'envoi a été refusé trois fois ; il sera retenté à la prochaine copie.")


def main() -> int:
    if "{{" in REPO or "{{" in AGENT:
        print("✗ Copie des skills : ce fichier n'a pas été préparé par /uqac init. Tapez /uqac init.")
        return 1
    try:
        token, user = env_value(TOKEN_KEY), clean_folder(env_value(FOLDER_KEY))
        if token:
            access = Access(token=token)
            if not user:
                raise BackupError("pas de nom de dossier : tapez /uqac init dossier <nom>.")
        else:
            gh = find_gh()
            access = Access(gh=gh)
            user = user or login(gh)
            ensure_repo(gh, user)
        work = checkout(access)
        mirror(work, user)
        result = push(access, work, user)
    except NotReady:
        return 0  # optional: no line in the cron output; /uqac init does not offer it without GitHub CLI
    except (BackupError, OSError, subprocess.SubprocessError) as exc:
        print(f"✗ La copie des skills de {AGENT} vers {REPO} a échoué : {exc}")
        return 1
    if result:
        print(result)
    return 0


if __name__ == "__main__":
    sys.exit(main())
