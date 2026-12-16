"""Monitor script of the cron job « surveiller-reponses-do » (profile specialistedo).

Prints one line per DO/DA project whose latest collection questions file is fully
answered and whose answers are newer than the latest draft:

    PRET | <project folder> | <questions file> | <answered>/<total> | <answers files> | <digest>

Prints nothing otherwise. Hermes runs the agent only when this output changes, so
the output must stay stable between ticks (no time stamps). Standard library only.

Parsing matches the Projects Hub « Questions » tab (plugins/projects-hub/dashboard/plugin_api.py).
Projects folder: env HERMES_PROJECTS_ROOT, else the first line of surveillerReponses.cfg beside
this script (written by Install-HermesCustom.ps1), else D:/Github/hermesProject.
"""
import hashlib
import os
import re
import sys
from pathlib import Path



def projects_root():
    if os.environ.get("HERMES_PROJECTS_ROOT"):
        return Path(os.environ["HERMES_PROJECTS_ROOT"])
    cfg = Path(__file__).with_suffix(".cfg")
    if cfg.is_file():
        first = cfg.read_text(encoding="utf-8-sig").strip().splitlines()
        if first and first[0].strip():
            return Path(first[0].strip())
    return Path("D:/Github/hermesProject")


ROOT = projects_root()
FILE_RE = re.compile(r"^(?P<base>.*Questions.*?)V(?P<ver>\d+(?:\.\d+)*)\.md$")
HEAD_RE = re.compile(r"^\*\*Q(?P<num>\d+)\.\s*(?P<text>.+?)\*\*")
ROW_RE = re.compile(r"^\|\s*Q(?P<num>\d+)\s*\|")
SKIP = {".git", "node_modules", ".venv", "venv", "__pycache__", "dist", "build", ".hermes-project"}
MAX_DEPTH = 7
MAX_ENTRIES = 20000


def find_question_files(root):
    """Latest version of each questions file, per (folder, base name)."""
    best = {}
    seen = 0
    stack = [(root, 0)]
    while stack and seen < MAX_ENTRIES:
        d, depth = stack.pop()
        try:
            entries = list(os.scandir(d))
        except OSError:
            continue
        for e in entries:
            seen += 1
            if e.is_dir(follow_symlinks=False):
                if e.name not in SKIP and not e.name.startswith(".") and depth < MAX_DEPTH:
                    stack.append((Path(e.path), depth + 1))
                continue
            m = FILE_RE.match(e.name)
            if not m:
                continue
            ver = tuple(int(x) for x in m.group("ver").split("."))
            key = (str(Path(e.path).parent), m.group("base"))
            if key not in best or ver > best[key][0]:
                best[key] = (ver, Path(e.path))
    return sorted((v[1] for v in best.values()), key=lambda p: str(p).lower())


def project_of(qfile):
    """(project folder, phase folder name, answers suffix) or None when not a DO/DA project."""
    anc = qfile.parent
    while True:
        if (anc / "0Commun").is_dir():
            phase = "2Da" if "2Da" in qfile.relative_to(anc).parts else "1Do"
            return anc, phase, "ReponsesCollecte" + ("Da" if phase == "2Da" else "Do") + ".md"
        if anc == ROOT or anc.parent == anc:
            return None
        anc = anc.parent


def question_ids(qfile):
    ids = []
    for line in qfile.read_text(encoding="utf-8").splitlines():
        m = HEAD_RE.match(line.strip())
        if m:
            ids.append("Q" + m.group("num"))
    return ids


def answers(folder, suffix, base):
    """{qid: answer} (last saved wins) and the answers files that hold rows of this questions file."""
    out, files = {}, []
    if not folder.is_dir():
        return out, files
    for p in sorted(folder.glob("*" + suffix)):
        try:
            lines = p.read_text(encoding="utf-8").splitlines()
        except OSError:
            continue
        used = False
        for line in lines:
            if not ROW_RE.match(line):
                continue
            cells = [c.strip() for c in re.split(r"(?<!\\)\|", line.strip().strip("|"))]
            if len(cells) < 6 or cells[5] != base or not cells[3]:
                continue
            out[cells[0]] = cells[3]
            used = True
        if used:
            files.append(p)
    return out, files


def latest_draft_mtime(project, phase):
    drafts = project / phase / "brouillons"
    times = [p.stat().st_mtime for p in drafts.glob("*") if p.is_file()] if drafts.is_dir() else []
    return max(times) if times else 0.0


def main():
    lines = []
    for qfile in find_question_files(ROOT):
        info = project_of(qfile)
        if not info:
            continue
        project, phase, suffix = info
        try:
            ids = question_ids(qfile)
        except OSError:
            continue
        if not ids:
            continue
        base = FILE_RE.match(qfile.name).group("base")
        got, files = answers(project / "0Commun" / "correspondance", suffix, base)
        done = [q for q in ids if q in got]
        if len(done) < len(ids):
            continue
        newest_answer = max(p.stat().st_mtime for p in files)
        if newest_answer <= latest_draft_mtime(project, phase):
            continue  # already integrated
        digest = hashlib.sha256("\n".join(q + "=" + got[q] for q in ids).encode("utf-8")).hexdigest()[:12]
        lines.append(" | ".join([
            "PRET",
            str(project),
            str(qfile.relative_to(project)),
            "%d/%d" % (len(done), len(ids)),
            ", ".join(p.name for p in files),
            digest,
        ]))
    if lines:
        sys.stdout.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
