"""The phase video's slides, drawn by the real renderer: what no automatic check can prove (docs/TESTING.md).

    python testing/render_sample.py <output folder> [--home <Hermes folder>] [--install]

Makes a silent video with one scene of each kind filled to its limits, plain, then over a white and a black picture, and one
.png of each scene to look at. --home: where the renderer is (default: this user's Hermes); --install installs it there first
as « /uqac init video » does.
"""
from __future__ import annotations

import argparse
import os
import shutil
import sys
import time
import types
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import phase_video as pv  # noqa: E402

WORDS = "Évaluer où héberger les serveurs près du lac, à coût maîtrisé, dès l’été prochain avec les équipes concernées "


def _text(length: int) -> str:
    return (WORDS * (length // len(WORDS) + 1))[:length].strip()


def _filled(fields: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for name, rule in fields.items():
        if rule is bool:
            out[name] = False
        elif len(rule) == 2:
            out[name] = "1 250 000,00 $" if name == "valeur" else _text(rule[0])
        else:
            out[name] = [_filled(rule[2]) if isinstance(rule[2], dict) else _text(rule[2]) for _ in range(rule[1])]
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--home", type=Path, default=Path(os.environ.get("LOCALAPPDATA", Path.home())) / "hermes")
    parser.add_argument("--install", action="store_true")
    args = parser.parse_args()
    pv._ua = lambda: types.SimpleNamespace(_root_home=lambda: args.home.resolve(), PLUGIN_NAME="uqac-project-management")
    if args.install:
        start = time.time()
        print(pv.install_renderer(), f"({time.time() - start:.0f} s)")
    if not pv.renderer_ready():
        print("The renderer is not installed there.")
        return 1
    folder = args.output.resolve()
    folder.mkdir(parents=True, exist_ok=True)
    scenes = [{"kind": kind, **_filled(fields)} for kind, fields in pv.KINDS.items()]
    next(s for s in scenes if s["kind"] == "comparaison")["colonnes"][1]["retenue"] = True
    pictures = {}
    for name, colour in (("blanc", "white"), ("noir", "black")):
        pv._run([shutil.which("ffmpeg") or "ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color={colour}:s=1344x768",
                 "-frames:v", "1", str(folder / f"{name}.png")], folder, 60)
        pictures[name] = f"{name}.png"
    every = scenes + [dict(s) for s in scenes] + [dict(s) for s in scenes]
    size = len(scenes)
    behind = {n: pictures["blanc" if n < 2 * size else "noir"] for n in range(size, 3 * size)}
    lengths = [3.0] * len(every)
    pv.page(every, lengths, [None] * len(every), 1, "Projet d’essai", "Fiche d’initiative", folder, behind)
    start = time.time()
    pv.render(folder, folder / "essai.mp4")
    print(f"{folder / 'essai.mp4'}: {pv.duration(folder / 'essai.mp4'):.1f} s of video, rendered in {time.time() - start:.0f} s")
    pv._run([shutil.which("ffmpeg") or "ffmpeg", "-v", "error", "-y", "-i", str(folder / "essai.mp4"),
             "-vf", "select=eq(mod(n\\,90)\\,76)", "-fps_mode", "vfr", str(folder / "scene-%02d.png")], folder, 120)
    return 0


if __name__ == "__main__":
    sys.exit(main())
