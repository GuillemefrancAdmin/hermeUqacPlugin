"""List the sources of a SourceBook notebook with their stored URL, for the ANALYSIS.md « Sources » section.

SourceBook saves each source's URL and title in <notebook>/sources/<source_id>/meta.json, so no web search
is needed to find them again.

Usage:  python list_sources.py <nb_id>
Output: one line per source:  s_xxx | title | url
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path


def main() -> None:
    if len(sys.argv) < 2:
        sys.exit("usage: list_sources.py <nb_id>")
    home = Path(os.environ.get("HERMES_HOME") or Path.home() / ".hermes")
    src_dir = home / "plugin-data" / "sourcebook" / "notebooks" / sys.argv[1] / "sources"
    if not src_dir.is_dir():
        sys.exit(f"no sources folder: {src_dir}")
    rows = 0
    for d in sorted(p for p in src_dir.iterdir() if p.is_dir()):
        meta = d / "meta.json"
        try:
            m = json.loads(meta.read_text(encoding="utf-8"))
        except Exception:
            m = {}
        url = m.get("url") or m.get("origin") or m.get("source_url") or "(pas d'URL : fichier ou texte importé)"
        title = (m.get("title") or d.name).replace("\n", " ").strip()
        print(f"{d.name} | {title} | {url}")
        rows += 1
    print(f"-- {rows} sources")


if __name__ == "__main__":
    main()
