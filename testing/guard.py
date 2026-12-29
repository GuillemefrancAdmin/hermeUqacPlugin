"""Keeps a test run away from the user's computer: a Python audit hook that refuses, for this whole process,

- writing, deleting, renaming or opening a database outside the sandbox folder;
- starting any program (Hermes, Word, PowerShell, git…);
- reaching any other computer.

A refusal is a PermissionError, which the plugin handles like any other failure, and is recorded in ``calls``. It
guards against accidents, not against hostile code. An audit hook cannot be removed: only test processes install it.
"""
from __future__ import annotations

import os
import re
import sys
import threading
import time
import urllib.parse
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

calls: list[dict[str, Any]] = []  # what the plugin tried to do outside: programs, files opened, network, writes
_allowed: list[str] = []
_local = threading.local()
_installed = False
_LOOPBACK = {"127.0.0.1", "::1", "localhost", "", None}
_DEVICES = {"nul", "con", "conin$", "conout$", "/dev/null", "/dev/tty"}
# audit event → the positions of the paths it changes
_CHANGES = {"os.remove": (0,), "os.rmdir": (0,), "os.mkdir": (0,), "os.rename": (0, 1), "os.link": (1,),
            "os.symlink": (1,), "os.truncate": (0,), "os.chmod": (0,), "os.utime": (0,), "shutil.rmtree": (0,)}


def record(kind: str, detail: Any, **more: Any) -> None:
    calls.append({"kind": kind, "detail": detail, "when": time.strftime("%H:%M:%S"), **more})
    del calls[:-500]


@contextmanager
def trusted() -> Iterator[None]:
    """The harness's own work in this thread (starting ``check`` in its own process)."""
    _local.trusted = True
    try:
        yield
    finally:
        _local.trusted = False


def inside(path: Any) -> bool:
    if isinstance(path, int):  # an already open file
        return True
    text = os.fsdecode(path)
    if text.lower().removeprefix("\\\\.\\") in _DEVICES:
        return True
    real = os.path.normcase(os.path.realpath(text))
    return any(real == root or real.startswith(root + os.sep) for root in _allowed)


def _refuse(kind: str, detail: Any) -> None:
    record(kind, detail, refused=True)
    raise PermissionError(f"refused by the UQAC test sandbox: {kind} {detail}")


def _hook(event: str, args: tuple) -> None:
    if event == "open":
        path, mode, flags = args
        writes = (any(c in mode for c in "wax+") if isinstance(mode, str)
                  else bool((flags or 0) & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND)))
        if writes and path is not None and not inside(path) and not getattr(_local, "trusted", False):
            _refuse("write", os.fsdecode(path))
    elif event in _CHANGES:
        if getattr(_local, "trusted", False):
            return
        for position in _CHANGES[event]:
            if position < len(args) and not inside(args[position]):
                _refuse(event, os.fsdecode(args[position]))
    elif event == "sqlite3.connect":
        text = os.fsdecode(args[0])
        if text in ("", ":memory:") or "mode=ro" in text or "mode=memory" in text:
            return
        if text.startswith("file:"):
            text = urllib.parse.unquote(text[5:].split("?")[0])
            text = re.sub(r"^/+(?=[A-Za-z]:)", "", text)
        if not inside(text):
            _refuse("database", text)
    elif event in ("subprocess.Popen", "os.startfile", "os.startfile/2", "os.system", "os.exec", "os.posix_spawn"):
        if not getattr(_local, "trusted", False):
            _refuse("program", str(args[1] if event == "subprocess.Popen" and args[1] else args[0])[:500])
    elif event == "socket.connect":
        address = args[1]
        if isinstance(address, tuple) and address[0] not in _LOOPBACK:
            _refuse("network", f"{address[0]}:{address[1]}")
    elif event == "socket.getaddrinfo":
        host = os.fsdecode(args[0]) if args[0] is not None else None
        if host not in _LOOPBACK:
            _refuse("network", host)


def install(folder: Path) -> None:
    global _installed
    _allowed.append(os.path.normcase(os.path.realpath(folder)))
    if not _installed:
        sys.addaudithook(_hook)
        _installed = True
