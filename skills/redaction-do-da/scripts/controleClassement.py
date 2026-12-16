#!/usr/bin/env python3
"""Structure type d'un projet DO/DA : création de l'arborescence et contrôle de classement.

Applique la section 8 de gabarits/structureProjetDo.md (agentSpecialisteDo).

Usage :
    python controleClassement.py creer    <dossierProjet> [--code 1234567] [--nom "Nom du projet"] [--organisme ABC]
    python controleClassement.py verifier <dossierProjet> [--depot 1Do|2Da]

`verifier` imprime un rapport Markdown et sort avec le code 1 s'il y a au moins une anomalie.
Bibliothèque standard seulement.
"""
from __future__ import annotations

import argparse
import re
import sys
import unicodedata
from pathlib import Path

SOUS_DOSSIERS = [
    "0Commun/sourcesRecues", "0Commun/references", "0Commun/efvp", "0Commun/correspondance",
    "1Do/brouillons", "1Do/annexes", "1Do/sigri", "1Do/revue",
    "2Da/brouillons", "2Da/annexes", "2Da/sigri", "2Da/revue",
]
FICHIERS_RACINE = {"README.md", "DECISIONS.md"}
EXCEPTIONS_NOM = FICHIERS_RACINE | {".gitkeep", ".gitignore"}
CODE_PROVISOIRE = "0000000"

# Jeu d'autorisation (racine de 1Do/ ou 2Da/) — section 4 de structureProjetDo.md.
RE_DOSSIER = {"1Do": re.compile(r"^\d{7}Do[A-Z][A-Za-z0-9]*V1(\.\d+)*\.pdf$"),
              "2Da": re.compile(r"^\d{7}Da[A-Z][A-Za-z0-9]*V1(\.\d+)*\.pdf$")}
RE_AVIS = re.compile(r"^\d{7}AvisDi[A-Z][A-Za-z0-9]*\.pdf$")
RE_DECISION = re.compile(r"^(cad\d+[A-Z][A-Za-z0-9]*|\d{7}Autorisation[A-Z][A-Za-z0-9]*)\.pdf$")

README_MODELE = """# {nom}

## Fiche du projet

| Champ | Valeur |
|---|---|
| Nom du projet | {nom} |
| Acronyme / dossier | `{dossier}` |
| Code de projet SIGRI | {code} |
| Organisme | {organisme} |
| Autorité d'autorisation (Annexe 1 des Règles) | [à confirmer par l'organisme] |
| Phase en cours | Avant-projet — rédaction du DO |
| Dépôt SIGRI (30 jours après l'autorisation) | — |

{note_code}
## Registre des documents

| Fichier | Nom d'origine | Type | Reçu / produit le | Version | Statut |
|---|---|---|---|---|---|

Statuts : `recu`, `brouillon`, `enRevue`, `final`, `depose` (avec la date de dépôt au SIGRI).
"""

DECISIONS_MODELE = """# DECISIONS — {nom}

Convention : date, décision, raison.
"""


def nom_conforme(nom: str) -> list[str]:
    """Retourne la liste des écarts à la règle de nommage (vide si conforme)."""
    if nom in EXCEPTIONS_NOM:
        return []
    ecarts = []
    if any(unicodedata.combining(c) for c in unicodedata.normalize("NFD", nom)):
        ecarts.append("accent")
    if " " in nom:
        ecarts.append("espace")
    if "'" in nom or "\u2019" in nom:
        ecarts.append("apostrophe")
    if "-" in nom or "_" in nom:
        ecarts.append("tiret ou soulignement")
    if nom[:1].isalpha() and nom[:1].isupper():
        ecarts.append("majuscule initiale (camelCase attendu)")
    return ecarts


def lire_registre(readme: Path) -> set[str]:
    """Chemins (relatifs au projet) cités en première colonne du registre."""
    if not readme.is_file():
        return set()
    chemins = set()
    dans_registre = False
    for ligne in readme.read_text(encoding="utf-8").splitlines():
        if ligne.startswith("## "):
            dans_registre = ligne.lower().startswith("## registre")
            continue
        if dans_registre and ligne.startswith("|"):
            cellule = ligne.strip("|").split("|")[0].strip()
            m = re.fullmatch(r"`([^`]+)`", cellule)
            if m:
                chemins.add(m.group(1).replace("\\", "/"))
    return chemins


def creer(projet: Path, code: str, nom: str, organisme: str) -> None:
    for sous in SOUS_DOSSIERS:
        (projet / sous).mkdir(parents=True, exist_ok=True)
    readme = projet / "README.md"
    if not readme.exists():
        note = ""
        if code == CODE_PROVISOIRE:
            note = ("> Code SIGRI provisoire `0000000` : à remplacer dès son attribution, puis renommer "
                    "les fichiers [non vérifié : le moment d'attribution du code n'est pas décrit dans les sources].\n")
        readme.write_text(README_MODELE.format(nom=nom, dossier=projet.name + "/", code=code,
                                               organisme=organisme, note_code=note), encoding="utf-8")
    decisions = projet / "DECISIONS.md"
    if not decisions.exists():
        decisions.write_text(DECISIONS_MODELE.format(nom=nom), encoding="utf-8")
    print(f"Arborescence prête : {projet}")
    for sous in SOUS_DOSSIERS:
        print(f"  {sous}/")


def verifier(projet: Path, depot: str | None) -> int:
    anomalies: list[str] = []
    if not projet.is_dir():
        print(f"Dossier introuvable : {projet}")
        return 2

    # 1. Arborescence attendue.
    for f in sorted(FICHIERS_RACINE):
        if not (projet / f).is_file():
            anomalies.append(f"Fichier obligatoire absent à la racine : `{f}`")
    for sous in SOUS_DOSSIERS:
        if not (projet / sous).is_dir():
            anomalies.append(f"Dossier attendu absent : `{sous}/`")

    # 2. Racine du projet : README.md et DECISIONS.md seulement (plus les trois dossiers).
    for p in sorted(projet.iterdir()):
        if p.is_file() and p.name not in FICHIERS_RACINE:
            anomalies.append(f"Fichier à la racine du projet (à classer) : `{p.name}`")
        if p.is_dir() and p.name not in {"0Commun", "1Do", "2Da"} and not p.name.startswith("."):
            anomalies.append(f"Dossier hors structure à la racine : `{p.name}/`")

    # 3. Racine des dossiers de phase : jeu d'autorisation seulement, une seule version du dossier.
    for phase in ("1Do", "2Da"):
        racine = projet / phase
        if not racine.is_dir():
            continue
        dossiers = []
        for p in sorted(racine.iterdir()):
            if not p.is_file():
                continue
            if RE_DOSSIER[phase].match(p.name):
                dossiers.append(p.name)
            elif not (RE_AVIS.match(p.name) or RE_DECISION.match(p.name)):
                anomalies.append(f"`{phase}/{p.name}` : n'appartient pas au jeu d'autorisation "
                                 f"(à déplacer dans brouillons/, annexes/, sigri/ ou revue/)")
        if len(dossiers) > 1:
            anomalies.append(f"`{phase}/` : plusieurs versions du dossier à la racine ({', '.join(dossiers)}) ; "
                             f"garder la dernière, déplacer les autres dans brouillons/ [non vérifié : convention de l'agent]")

    # 4. Nommage et registre.
    registre = lire_registre(projet / "README.md")
    for p in sorted(projet.rglob("*")):
        rel = p.relative_to(projet).as_posix()
        if any(part.startswith(".") for part in p.relative_to(projet).parts):
            continue
        ecarts = nom_conforme(p.name)
        if ecarts:
            anomalies.append(f"Nom non conforme `{rel}` : {', '.join(ecarts)}")
        if p.is_file() and p.name not in EXCEPTIONS_NOM and rel not in registre:
            anomalies.append(f"Absent du registre du README.md : `{rel}`")
        if p.is_file() and p.name.startswith(CODE_PROVISOIRE):
            anomalies.append(f"Code SIGRI provisoire dans `{rel}` : renommer dès que le code est attribué [non vérifié]")

    # 5. Contrôle avant dépôt.
    if depot:
        racine = projet / depot
        noms = [p.name for p in racine.iterdir() if p.is_file()] if racine.is_dir() else []
        if not any(RE_DOSSIER[depot].match(n) for n in noms):
            anomalies.append(f"Dépôt {depot} : dossier V1.x en PDF absent de la racine `{depot}/`")
        if not any(RE_AVIS.match(n) for n in noms):
            anomalies.append(f"Dépôt {depot} : Avis et recommandation du DI absent")
        if not any(RE_DECISION.match(n) for n in noms):
            anomalies.append(f"Dépôt {depot} : document d'autorisation absent (résolution `cad…` ou "
                             f"`<code>Autorisation…` [non vérifié : nom de ce document sans exemple])")
        readme = projet / "README.md"
        texte = readme.read_text(encoding="utf-8") if readme.is_file() else ""
        if not re.search(r"`depose`\s*\|?\s*\d{4}-\d{2}-\d{2}|depose[^\n|]*\d{4}-\d{2}-\d{2}", texte):
            anomalies.append(f"Dépôt {depot} : date de dépôt au SIGRI non inscrite au registre (délai : 30 jours)")

    print(f"# Contrôle de classement — `{projet.name}/`\n")
    if anomalies:
        print(f"**{len(anomalies)} anomalie(s)**\n")
        for a in anomalies:
            print(f"- {a}")
        return 1
    print("Aucune anomalie : structure, nommage et registre conformes.")
    return 0


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    c = sp.add_parser("creer")
    c.add_argument("projet", type=Path)
    c.add_argument("--code", default=CODE_PROVISOIRE)
    c.add_argument("--nom", default=None)
    c.add_argument("--organisme", default="[à confirmer par l'organisme]")
    v = sp.add_parser("verifier")
    v.add_argument("projet", type=Path)
    v.add_argument("--depot", choices=["1Do", "2Da"], default=None)
    a = ap.parse_args()
    if a.cmd == "creer":
        ecarts = nom_conforme(a.projet.name)
        if ecarts:
            print(f"Nom de dossier de projet non conforme ({', '.join(ecarts)}) : {a.projet.name}")
            return 2
        creer(a.projet, a.code, a.nom or a.projet.name, a.organisme)
        return 0
    return verifier(a.projet, a.depot)


if __name__ == "__main__":
    sys.exit(main())
