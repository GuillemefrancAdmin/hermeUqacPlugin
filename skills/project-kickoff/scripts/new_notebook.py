"""Create (or find) the SourceBook notebook of a project and print its id as JSON.

SourceBook gives the agent no tool to create a notebook, so the project-kickoff skill calls this script.
It loads only SourceBook's storage module (standard library only) and writes where SourceBook itself does:
<HERMES_HOME>/plugin-data/sourcebook/notebooks/<nb_id>/.

Usage:  python new_notebook.py "<project name>"
Output: {"id": "nb_...", "title": "...", "created": true|false}
"""
from __future__ import annotations

import importlib.util
import json
import os
import sys
from pathlib import Path


def _load_store():
    home = Path(os.environ.get("HERMES_HOME") or Path.home() / ".hermes")
    store_py = home / "plugins" / "sourcebook" / "core" / "store.py"
    if not store_py.is_file():
        sys.exit(json.dumps({"error": f"SourceBook plugin not found at {store_py}"}))
    spec = importlib.util.spec_from_file_location("sourcebook_store", store_py)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main() -> None:
    if len(sys.argv) < 2 or not sys.argv[1].strip():
        sys.exit(json.dumps({"error": "usage: new_notebook.py \"<project name>\""}))
    title = sys.argv[1].strip()
    store = _load_store()
    # Reuse a notebook that already has this exact title (re-running the kickoff must not duplicate it).
    for nb in store.list_notebooks():
        if (nb.get("title") or "").strip().lower() == title.lower():
            print(json.dumps({"id": nb["id"], "title": nb["title"], "created": False}, ensure_ascii=False))
            return
    nb = store.create_notebook(title, icon="book-open")
    print(json.dumps({"id": nb["id"], "title": nb["title"], "created": True}, ensure_ascii=False))


if __name__ == "__main__":
    main()
