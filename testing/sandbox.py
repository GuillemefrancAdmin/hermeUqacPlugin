"""A throwaway Hermes with this working tree's plugin loaded in it, for tests and AI agents (docs/TESTING.md).

``Sandbox`` makes an empty Hermes home in the temp folder, points this process at it, installs the guard and loads
the plugin the way Hermes does: as a package of ``hermes_plugins``, ``register(ctx)``, and the dashboard router. Hermes's own projects and kanban code is the real one. Replaced, because they reach outside:

- the file and folder dialogs: answered by ``answer_dialog``;
- the voice: a small fake .mp3 (the transcript is the real one);
- SourceBook: an in-memory copy of the functions the plugin calls;
- the video renderer and ffprobe: a stand-in .mp4, lengths from ``speech_rate`` (``renderer(False)``: not installed);
- opening a file or a folder in Windows: recorded in ``calls``;
- ``hermes kanban …``: run by Hermes's own code in this process;
- other programs and the network: refused and recorded (guard.py).

One sandbox per process: Hermes finds its home through the environment.
"""
from __future__ import annotations

import argparse
import atexit
import contextlib
import importlib
import importlib.util
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import types
from pathlib import Path
from typing import Any

import guard

REPO = Path(__file__).resolve().parent.parent
# Not the name Hermes gives the plugin: Hermes loads its enabled plugins when a card is finished, and the empty
# stand-in of _make_home would then replace the code under test.
PACKAGE = "hermes_plugins.uqac_project_management_tested"
PLUGIN = "uqac-project-management"
API_PREFIX = f"/api/plugins/{PLUGIN}"
SAMPLES = Path(__file__).resolve().parent / "samples"
READ_LIMIT = 200_000


class _Context:
    """The part of Hermes's plugin context that the plugin uses; keeps what it registers and sends."""

    def __init__(self) -> None:
        self.commands: dict[str, Any] = {}
        self.tools: dict[str, dict[str, Any]] = {}
        self.idle_tasks: dict[str, Any] = {}
        self.cli: dict[str, dict[str, Any]] = {}
        self.injected: list[str] = []
        self.accept_replies = True

    def register_command(self, name: str, handler: Any, **_: Any) -> None:
        self.commands[name] = handler

    def register_tool(self, name: str, schema: dict, handler: Any, **_: Any) -> None:
        self.tools[name] = {"schema": schema, "handler": handler}

    def register_idle_task(self, name: str, handler: Any, **_: Any) -> None:
        self.idle_tasks[name] = handler

    def register_cli_command(self, name: str, **kwargs: Any) -> None:
        self.cli[name] = kwargs

    def inject_message(self, text: str, **_: Any) -> bool:
        if self.accept_replies:
            self.injected.append(text)
        return self.accept_replies


class _Subprocess:
    """``subprocess`` as uqac_agent sees it: the dialogs get the test's answer, every other program is refused."""

    def __init__(self, sandbox: "Sandbox") -> None:
        self._sandbox = sandbox

    def __getattr__(self, name: str) -> Any:
        return getattr(subprocess, name)

    def run(self, cmd: list[str], **kwargs: Any) -> Any:
        if any("pick-path" in str(part) for part in cmd) or "osascript" in str(cmd[0]):
            answer = self._sandbox.dialog_answers.pop(0) if self._sandbox.dialog_answers else ""
            guard.record("dialog", [str(part) for part in cmd[-4:]], answer=answer)
            return subprocess.CompletedProcess(cmd, 0, stdout=answer, stderr="")
        if [str(part) for part in cmd[1:4]] == ["-m", "hermes_cli.main", "kanban"]:
            return _hermes_kanban(cmd)
        return subprocess.run(cmd, **kwargs)  # the guard refuses it


def _hermes_kanban(cmd: list[str]) -> subprocess.CompletedProcess:
    """``hermes kanban …`` run in this process, by Hermes's own command: starting Hermes takes seconds, and a new
    process would not have the guard."""
    from hermes_cli import kanban, kanban_parser
    parser = argparse.ArgumentParser(prog="hermes")
    kanban_parser.build_parser(parser.add_subparsers(dest="command"))
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = kanban.kanban_command(parser.parse_args([str(part) for part in cmd[3:]])) or 0
        except SystemExit as exc:
            code = exc.code if isinstance(exc.code, int) else 1
    return subprocess.CompletedProcess(cmd, code, stdout=out.getvalue(), stderr=err.getvalue())


def _fake_sourcebook() -> tuple[types.ModuleType, types.ModuleType]:
    """SourceBook's store and ingest, in memory."""
    store, ingest = types.ModuleType("store"), types.ModuleType("ingest")
    books: dict[str, dict[str, Any]] = {}

    def create_notebook(title: str, *_a: Any, **_k: Any) -> dict[str, Any]:
        nb = {"id": f"nb_test{len(books) + 1}", "title": title}
        books[nb["id"]] = {"meta": nb, "sources": []}
        return nb

    def add_source(nb: str, title: str, text: str, kind: str = "text", origin: str = "", **more: Any) -> dict:
        source = {"id": f"src_{len(books[nb]['sources']) + 1}", "title": title, "kind": kind, "origin": origin,
                  "text": text, **more}
        books[nb]["sources"] = [s for s in books[nb]["sources"] if not origin or s["origin"] != origin] + [source]
        return source

    def ingest_local_path(nb: str, local_path: str, **_: Any) -> dict[str, Any]:
        path = Path(local_path)
        files = sorted(f for f in path.rglob("*") if f.is_file()) if path.is_dir() else [path]
        added = [add_source(nb, f.name, f.read_bytes().decode("utf-8", errors="replace"), "file", str(f),
                            origin_path=str(f), mtime=f.stat().st_mtime) for f in files]
        return {"added": added, "skipped": [], "errors": []}

    store.create_notebook, store.add_source = create_notebook, add_source
    store.get_notebook = lambda nb: books[nb]["meta"]
    store.list_notebooks = lambda: [b["meta"] for b in books.values()]
    store.list_sources = lambda nb: list(books[nb]["sources"])
    store.get_source_text = lambda nb, src: next(s for s in books[nb]["sources"] if s["id"] == src)
    ingest.ingest_local_path = ingest_local_path
    ingest.ingest_url = lambda nb, url, title=None, **_: add_source(nb, title or url, f"(page {url})", "url", url)
    return store, ingest


class Sandbox:
    def __init__(self) -> None:
        self.lock = threading.RLock()
        self.base = Path(os.path.realpath(tempfile.mkdtemp(prefix="uqac-plugin-test-")))
        sys.dont_write_bytecode = True
        guard.install(self.base)
        (self.base / "tmp").mkdir()
        tempfile.tempdir = str(self.base / "tmp")
        atexit.register(shutil.rmtree, self.base, ignore_errors=True)
        self.dialog_answers: list[str] = []
        self._run = 0
        self.reset()

    # --- State ------------------------------------------------------------------------------------------

    def reset(self, agent_installed: bool = True, sourcebook: bool = True) -> dict[str, Any]:
        """A new empty Hermes, and the plugin loaded again from the working tree (code edits are picked up)."""
        with self.lock:
            self._run += 1  # a new folder: an open database never blocks the reset
            root = self.base / f"run-{self._run}"
            self.home, self.work = root / "hermes", root / "work"
            self.work.mkdir(parents=True)
            self.home.mkdir()
            self.agent_installed = agent_installed
            self.dialog_answers.clear()
            guard.calls.clear()
            self._make_home()
            self._use_home("uqac" if agent_installed else "default")
            self._load(sourcebook)
            return self.info()

    def _make_home(self) -> None:
        config = {"plugins": {"enabled": [PLUGIN], "entries": {PLUGIN: {"allow_gateway_injection": True}}}}
        homes = [self.home]
        if self.agent_installed:
            agent = self.home / "profiles" / "uqac"
            shutil.copytree(REPO / "agents" / "uqac", agent)
            homes.append(agent)
        for home in homes:  # JSON is YAML: no YAML library needed here
            (home / "config.yaml").write_text(json.dumps(config, indent=2), encoding="utf-8")
            plugin = home / "plugins" / PLUGIN
            plugin.mkdir(parents=True)
            shutil.copyfile(REPO / "plugin.yaml", plugin / "plugin.yaml")
            # what Hermes finds when it loads its plugins; the code under test is loaded by _load
            (plugin / "__init__.py").write_text("def register(ctx):\n    pass\n", encoding="utf-8")

    def _use_home(self, agent: str) -> None:
        os.environ["HERMES_HOME"] = str(self.home if agent == "default" else self.home / "profiles" / agent)

    def _load(self, sourcebook: bool) -> None:
        for name in [n for n in sys.modules if n.startswith(("hermes_plugins.", "uqac_project_management_"))]:
            del sys.modules[name]
        parent = sys.modules.setdefault("hermes_plugins", types.ModuleType("hermes_plugins"))
        parent.__path__ = getattr(parent, "__path__", [])
        if sourcebook:
            store, ingest = _fake_sourcebook()
            sys.modules["hermes_plugins.sourcebook.core.store"] = store
            sys.modules["hermes_plugins.sourcebook.core.ingest"] = ingest
        package = self._module(PACKAGE, REPO / "__init__.py", [str(REPO)])
        self.agent = importlib.import_module(PACKAGE + ".uqac_agent")
        self._replace_outside(self.agent, importlib.import_module(PACKAGE + ".step_audio"))
        self._replace_renderer(importlib.import_module(PACKAGE + ".phase_video"))
        self.context = _Context()
        package.register(self.context)

        api = self._module(PACKAGE + "_dashboard", REPO / "dashboard" / "plugin_api.py")
        self._replace_outside(api._uqac_agent())  # the dashboard loads its own copy of uqac_agent
        self._replace_outside(types.ModuleType("unused"), api._step_audio_module())  # and of step_audio
        self._replace_renderer(api._phase_video_module())  # and of phase_video
        api._DESKTOP_VERSION.append("test sandbox")
        api._bring_to_front_later = lambda *_a, **_k: None
        os.startfile = lambda path, *_a, **_k: guard.record("open", str(path))
        from fastapi import FastAPI
        self.app = FastAPI(title="UQAC plugin dashboard API (test sandbox)")
        self.app.include_router(api.router)

    @staticmethod
    def _module(name: str, path: Path, search: list[str] | None = None) -> types.ModuleType:
        spec = importlib.util.spec_from_file_location(name, path, submodule_search_locations=search)
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
        return module

    def _replace_outside(self, agent: types.ModuleType, audio: types.ModuleType | None = None) -> None:
        agent.subprocess = _Subprocess(self)
        if audio is not None:
            audio._edge = lambda text, out: out.write_bytes(b"ID3 UQAC test recording: " + text.encode("utf-8"))

    def _replace_renderer(self, video: types.ModuleType) -> None:
        """No Node.js, browser or FFmpeg: every program of phase_video is answered here."""
        self.speech_rate = 15.5  # characters a second
        self.programs: list[list[str]] = []  # what phase_video ran
        self.program_fails = ""  # a word of a command that must fail

        def run(cmd: list[str], cwd: Path, timeout: int) -> tuple[int, str]:
            self.programs.append([str(part) for part in cmd])
            if self.program_fails and self.program_fails in [str(part) for part in cmd]:
                return 1, "panne simulée"
            if "render" in cmd:
                Path(cmd[cmd.index("-o") + 1]).write_bytes(b"UQAC test video")
            elif "format=duration" in cmd:
                spoken = Path(cmd[-1]).read_bytes().partition(b": ")[2].decode("utf-8")
                return 0, str(len(spoken) / self.speech_rate)
            elif "--version" in cmd:
                return 0, "v24.0.0"
            elif "ffmpeg" in str(cmd[0]):
                Path(cmd[-1]).write_bytes(b"UQAC test clip")
            elif "install" in cmd:
                self._fake_renderer(Path(cwd))
            return 0, ""

        video._run = run

    def _fake_renderer(self, folder: Path) -> None:
        for name in ("hyperframes/bin/hyperframes.mjs", "gsap/dist/gsap.min.js"):
            path = folder / "node_modules" / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("", encoding="utf-8")

    def renderer(self, installed: bool = True) -> None:
        """The video renderer, installed or not."""
        video = self.module("phase_video")
        folder = video.renderer_dir()
        if installed:
            self._fake_renderer(folder)
            (folder / "installed.json").write_text(json.dumps({"hyperframes": video.HYPERFRAMES}), encoding="utf-8")
        else:
            shutil.rmtree(folder, ignore_errors=True)

    def info(self) -> dict[str, Any]:
        return {"plugin_version": self.agent._read_yaml(REPO / "plugin.yaml").get("version"), "plugin_code": str(REPO),
                "hermes_home": str(self.home), "work_folder": str(self.work), "agent_installed": self.agent_installed,
                "tools": sorted(self.context.tools), "commands": [f"/{c}" for c in self.context.commands],
                "api_prefix": API_PREFIX,
                "samples": sorted(p.stem for p in SAMPLES.glob("*.json"))}

    # --- The plugin's three entrances ---------------------------------------------------------------------

    def tool(self, name: str, args: dict[str, Any] | None = None) -> str:
        """Call a tool the plugin registered, as the uqac agent would."""
        with self.lock:
            if name not in self.context.tools:
                raise KeyError(f"unknown tool {name!r}; the plugin registers {sorted(self.context.tools)}")
            return self.context.tools[name]["handler"](args or {})

    def command(self, text: str, platform: str = "desktop", agent: str = "") -> dict[str, Any]:
        """Type a /uqac command in a chat: its answer, and the message it starts an agent reply with, if any."""
        with self.lock:
            name, _, rest = text.strip().lstrip("/").partition(" ")
            if name not in self.context.commands:
                raise KeyError(f"unknown command /{name}; the plugin registers {sorted(self.context.commands)}")
            before, usual = len(self.context.injected), os.environ["HERMES_HOME"]
            if agent:
                self._use_home(agent)
            try:
                answer = self.context.commands[name](rest, platform=platform, session_key="test")
            finally:
                os.environ["HERMES_HOME"] = usual
            return {"answer": answer, "agent_prompts": self.context.injected[before:]}

    def api(self, method: str, path: str, body: Any = None, query: dict[str, Any] | None = None) -> dict[str, Any]:
        """Call a dashboard route; *path* with or without the /api/plugins/… prefix."""
        from starlette.testclient import TestClient
        with self.lock:
            client = TestClient(self.app, raise_server_exceptions=False)
            response = client.request(method.upper(), "/" + path.removeprefix(API_PREFIX).lstrip("/"), json=body,
                                      params=query)
            try:
                content = response.json()
            except ValueError:
                content = response.text
            return {"status": response.status_code, "body": content}

    def module(self, name: str) -> types.ModuleType:
        """One of the plugin's own modules, as it was loaded."""
        return importlib.import_module(f"{PACKAGE}.{name}")

    # --- Test material ------------------------------------------------------------------------------------

    def sample(self, name: str) -> dict[str, Any]:
        path = SAMPLES / f"{name}.json"
        if path.parent != SAMPLES or not path.is_file():
            raise KeyError(f"unknown sample {name!r}; there are {sorted(p.stem for p in SAMPLES.glob('*.json'))}")
        return json.loads(path.read_text(encoding="utf-8"))

    def new_project(self, name: str = "Projet test") -> dict[str, Any]:
        """A UQAC project in the work folder: its folder and the id the dashboard routes take."""
        report = self.tool("uqac_project", {"action": "create", "name": name, "parent": str(self.work)})
        folder = str(self.work / self.agent._folder_name(name))
        listed = self.api("GET", "/projects")["body"]["projects"]
        project = next((p for p in listed if p["folder"] and Path(p["folder"]) == Path(folder)), None)
        return {"id": project["id"] if project else None, "folder": folder, "report": report}

    def _inside(self, path: str) -> Path:
        target = Path(path)
        target = target if target.is_absolute() else self.work / target
        if not guard.inside(target):
            raise PermissionError(f"{target} is outside the sandbox")
        return target

    def files(self, path: str = "") -> list[str]:
        folder = self._inside(path or str(self.work))
        return [f"{f.relative_to(folder).as_posix()} ({f.stat().st_size} bytes)" for f in sorted(folder.rglob("*"))
                if f.is_file()][:1000]

    def read(self, path: str) -> str:
        """A text file of the sandbox, or the text of a Word document with its comments."""
        target = self._inside(path)
        if target.suffix.lower() == ".docx":
            return importlib.import_module(PACKAGE + ".fiche_docx").read(target)
        return target.read_bytes()[:READ_LIMIT].decode("utf-8", errors="replace")

    def write(self, path: str, text: str) -> str:
        target = self._inside(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
        return str(target)

    def answer_dialog(self, path: str) -> list[str]:
        """What the user chooses in the next file or folder dialog ("" = closes it without choosing)."""
        self.dialog_answers.append(path)
        return self.dialog_answers
