"""The dossier d'affaires (Phase 3 of the LGGRI process) as a Microsoft Word document, standard library only.

It follows the SCT's « Dossier d'affaires allégé » (guide and example of November 2026): identification, version
history, acronyms, then 1. Description des besoins d'affaires (1.1 to 1.8), 2. Solutions analysées (2.1 to 2.4),
3. Gestion de projet et des risques (3.1, 3.2), 4. Efforts requis (4.1) and 5. Informations financières (5.1 to
5.4). At most 25 pages without the annexes.

Like ``dossier_docx`` (Phase 2): ``build_template`` writes ``agents/uqac/templates/dossier-affaires.docx`` with
``{{champ}}`` placeholders; a paragraph that holds only ``{{tableau.<nom>}}`` becomes a table built from the
agent's answers. The code computes every total, sub-total, percentage and risk gravity, so the figures of 4.1,
5.1, 5.2, 5.3 and 5.4 always agree with each other; ``check`` reports what does not follow the guide.
"""

from __future__ import annotations

import re
import zipfile
from pathlib import Path
from typing import Any

from . import dossier_docx as dd
from . import fiche_docx as fd

TEMPLATE = Path(__file__).resolve().parent / "agents" / "uqac" / "templates" / "dossier-affaires.docx"
UNKNOWN = fd.UNKNOWN
ORGANISME = dd.ORGANISME
WIDTH = dd.WIDTH

TEXT_FIELDS = (
    "titre", "code_projet", "date", "version", "statut", "organisme", "approuve_par", "approuve_le",
    "contexte", "criteres_note", "problematique", "besoins", "approche", "portee_inclus", "evolutions",
    "debut_execution", "echeancier_facteurs", "gestion_changement", "solutions_note", "solution_recommandee",
    "sodng", "resultats", "benefices", "materialisation", "gouvernance", "risques_demarche", "efforts_note",
    "couts_hypotheses", "capitalisation", "incidence_note", "montage_note",
)
TABLE_FIELDS = ("historique", "acronymes", "criteres", "exclusions", "duree_planification_mois",
                "duree_execution_mois", "jalons", "parties_prenantes", "beneficiaires", "initiatives", "solutions",
                "services_communs", "objectifs", "risques", "efforts", "couts", "repartition", "incidence", "montage")
FIELDS = TEXT_FIELDS + TABLE_FIELDS

PLAN_ROWS = (("mise_en_oeuvre", "Travaux de mise en œuvre"), ("gestion_projet", "Gestion de projet"),
             ("gestion_risques", "Gestion des risques"))
EXEC_ROWS = PLAN_ROWS + (("gestion_changement", "Gestion du changement"),)
COST_COLUMNS = (("remuneration", "Rémunération"), ("ressources_externes", "Ressources externes"),
                ("impartition", "Impartition"), ("acquisition", "Acquisition/ location/ autres frais"))
RESERVE_ROWS = (("aleas", "Réserve pour aléas (risques connus)"), ("imprevus", "Réserve pour imprévus (risques inconnus)"))
INCIDENCE_ROWS = (("amortissement_actuelle", "Amortissement — solution d'affaires actuelle"),
                  ("amortissement_nouvelle", "Amortissement — nouvelle solution d'affaires"),
                  ("recurrence_actuelle", "Exploitation et maintenance de la solution actuelle"),
                  ("recurrence_nouvelle", "Exploitation et maintenance de la nouvelle solution"))

_num, _total, _k, _jp, _pct, _dicts, _grid = dd._num, dd._total, dd._k, dd._jp, dd._pct, dd._dicts, dd._grid
_obj, _amounts, _years = dd._obj, dd._amounts, dd._years


ACCENT = "9333EA"  # the colour of phase 3 (see fiche_docx.ACCENT)


# --- Building the template ------------------------------------------------------------------------

def _document_xml() -> str:
    two = [3400, 6824]
    h, hint, p = dd._h, dd._hint, fd._p
    body = [
        fd.band("Dossier d'affaires", "{{titre}}", ACCENT, 400, 150, 150),
        fd._table(two, [fd._row([fd._cell(fd._label(label), two[0], fd.PALE), fd._cell(fd._value(ph, bold), two[1])])
                        for label, ph, bold in (
                            ("Projet", "{{titre}}", True), ("Code du projet", "{{code_projet}}", False),
                            ("Date", "{{date}}", False), ("Version", "{{version}}", True),
                            ("Statut", "{{statut}}", True), ("Organisme", "{{organisme}}", False),
                            ("Approuvé par", "{{approuve_par}}", False), ("Approuvé le", "{{approuve_le}}", False))]),
        fd.PAGE_BREAK,  # the cover ends here
        h("Historique des versions", 1),
        p("{{tableau.historique}}"),
        h("Acronymes et abréviations", 1),
        p("{{tableau.acronymes}}"),
        h("1. Description des besoins d'affaires", 1),
        h("1.1. Contexte du projet", 2),
        p("{{contexte}}"),
        h("1.2. Critères d'autorisation du projet", 2),
        hint("Le projet doit répondre à au moins un des trois critères (article 10 des Règles relatives à la "
             "gestion des projets en ressources informationnelles)."),
        p("{{tableau.criteres}}"),
        p("{{criteres_note}}"),
        h("1.3. Problématique à résoudre", 2),
        p("{{problematique}}"),
        h("1.4. Besoins d'affaires", 2),
        p("{{besoins}}"),
        h("Approche utilisée pour établir les besoins", 3),
        p("{{approche}}"),
        h("1.5. Portée globale du projet et exclusions", 2),
        h("Inclus dans la portée", 3),
        p("{{portee_inclus}}"),
        h("Exclus de la portée", 3),
        p("{{tableau.exclusions}}"),
        h("Pistes d'évolution", 3),
        p("{{evolutions}}"),
        h("1.6. Échéancier du projet", 2),
        p("{{tableau.echeancier}}"),
        p("{{debut_execution}}"),
        p("{{echeancier_facteurs}}"),
        h("Jalons stratégiques de la phase d'exécution", 3),
        p("{{tableau.jalons}}"),
        h("1.7. Parties prenantes", 2),
        p("{{tableau.parties_prenantes}}"),
        h("Bénéficiaires de la solution (utilisateurs)", 3),
        p("{{tableau.beneficiaires}}"),
        h("1.8. Gestion du changement", 2),
        p("{{gestion_changement}}"),
        h("2. Solutions analysées", 1),
        h("2.1. Liste des solutions envisagées", 2),
        h("Initiatives comparables", 3),
        p("{{tableau.initiatives}}"),
        h("Solutions envisagées", 3),
        p("{{tableau.solutions}}"),
        hint("Coût : total de la phase d'exécution. Récurrence : coût annuel moyen d'exploitation et d'entretien. "
             "Durée : phase d'exécution. Ressources externes : part des efforts."),
        p("{{solutions_note}}"),
        h("2.2. Solution recommandée", 2),
        p("{{solution_recommandee}}"),
        h("Services communs gouvernementaux", 3),
        p("{{tableau.services_communs}}"),
        h("Sources officielles de données numériques gouvernementales (SODNG)", 3),
        p("{{sodng}}"),
        h("2.3. Résultats attendus", 2),
        p("{{resultats}}"),
        p("{{tableau.objectifs}}"),
        h("2.4. Bénéfices attendus et indicateurs de performance", 2),
        p("{{benefices}}"),
        h("Plan de matérialisation des bénéfices", 3),
        p("{{materialisation}}"),
        h("3. Gestion de projet et des risques", 1),
        h("3.1. Mode de gouvernance", 2),
        p("{{gouvernance}}"),
        h("3.2. Risques identifiés et mesures d'atténuation", 2),
        p("{{risques_demarche}}"),
        p("{{tableau.risques}}"),
        hint("Gravité = probabilité × impact (de 1 à 4 chacun). Faible : 1 à 3 ; modéré : 4 à 6 ; élevé : 8 et 9 ; "
             "très élevé : 12 et plus."),
        h("4. Efforts requis", 1),
        h("4.1. Évaluation des efforts des ressources (en jours-personnes)", 2),
        p("{{tableau.efforts}}"),
        p("{{efforts_note}}"),
        h("5. Informations financières", 1),
        h("5.1. Coût total et répartition du budget selon les phases du projet (en k$)", 2),
        p("{{tableau.couts}}"),
        p("{{couts_hypotheses}}"),
        h("5.2. Répartition annuelle des investissements et des dépenses du projet, par contributeur (en k$)", 2),
        p("{{tableau.repartition}}"),
        p("{{capitalisation}}"),
        h("5.3. Incidence budgétaire (en k$)", 2),
        p("{{tableau.incidence}}"),
        p("{{incidence_note}}"),
        h("5.4. Montage financier (en k$)", 2),
        p("{{tableau.montage}}"),
        p("{{montage_note}}"),
        p(after=0),
    ]
    sect = ('<w:sectPr><w:footerReference w:type="default" r:id="rIdFooter"/>'
            '<w:pgSz w:w="12240" w:h="15840"/>'
            '<w:pgMar w:top="1080" w:right="1008" w:bottom="1080" w:left="1008" w:header="567" w:footer="567" '
            'w:gutter="0"/><w:titlePg/></w:sectPr>')
    return (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
            f'<w:document xmlns:w="{fd.W_NS}" xmlns:r="{fd.R_NS}" xmlns:v="{fd.V_NS}"><w:body>{"".join(body)}{sect}</w:body></w:document>')


def build_template(path: Path = TEMPLATE) -> Path:
    """Write the Word template of the dossier d'affaires."""
    path.parent.mkdir(parents=True, exist_ok=True)
    footer = dd._footer_xml().replace("Dossier d'opportunité", "Dossier d'affaires")
    parts = dict(fd._PARTS, **{"word/document.xml": _document_xml(), "word/styles.xml": dd._styles_xml(ACCENT),
                               "word/footer1.xml": footer})
    parts["docProps/core.xml"] = parts["docProps/core.xml"].replace("Fiche d'initiative (FO-STI-001)",
                                                                    "Dossier d'affaires")
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for name in ("[Content_Types].xml", "_rels/.rels", *sorted(set(parts) - {"[Content_Types].xml", "_rels/.rels"})):
            z.writestr(name, parts[name])
    return path


# --- Small helpers --------------------------------------------------------------------------------

def _section(label: str, n: int) -> tuple[list[Any], str]:
    """A shaded row that names the part of the table below it."""
    return ([label] + [""] * (n - 1), "total")


# --- Tables built from the answers -----------------------------------------------------------------

def _table_acronymes(fields: dict) -> str:
    rows = sorted(([r.get("sigle") or "", r.get("signification") or ""], "") for r in _dicts(fields.get("acronymes")))
    return _grid(["Sigle", "Signification"], [2000, 8224], rows or [(["—", "—"], "")])


def _table_exclusions(fields: dict) -> str:
    rows = [([r.get("element") or "", r.get("projet") or "—", r.get("etat") or "—"], "")
            for r in _dicts(fields.get("exclusions"))]
    return _grid(["Éléments exclus de la portée", "Projet qui supporte l'élément exclu, le cas échéant",
                  "État du projet (réalisé, en cours, à venir)"], [4424, 3600, 2200], rows or [([UNKNOWN, "—", "—"], "")])


def _durations(fields: dict) -> tuple[float | None, float | None]:
    return _num(fields.get("duree_planification_mois")), _num(fields.get("duree_execution_mois"))


def _table_echeancier(fields: dict) -> str:
    plan, run = _durations(fields)
    months = lambda v: UNKNOWN if v is None else f"{_jp(v)} mois"  # noqa: E731
    return _grid(["Phase", "Durée"], [5112, 5112], [
        (["Phase de planification (réelle)", months(plan)], ""),
        (["Phase d'exécution (estimée)", months(run)], ""),
        (["Durée totale du projet", months(_total([plan, run]))], "total"),
    ])


def _table_jalons(fields: dict) -> str:
    rows = [([str(i), r.get("description") or "", r.get("debut") or UNKNOWN, r.get("fin") or UNKNOWN], "")
            for i, r in enumerate(_dicts(fields.get("jalons")), 1)]
    return _grid(["Numéro du jalon", "Description du jalon stratégique", "Date de début estimée (AAAA-MM-JJ)",
                  "Date de fin estimée (AAAA-MM-JJ)"], [1100, 5524, 1800, 1800],
                 rows or [(["1", UNKNOWN, UNKNOWN, UNKNOWN], "")])


def _table_parties_prenantes(fields: dict) -> str:
    rows = [([r.get("partie") or r.get("nom") or "", r.get("roles") or ""], "")
            for r in _dicts(fields.get("parties_prenantes"))]
    return _grid(["Parties prenantes à la réalisation du projet", "Rôles et responsabilités"], [3400, 6824],
                 rows or [([UNKNOWN, UNKNOWN], "")])


def _table_beneficiaires(fields: dict) -> str:
    rows = [([r.get("categorie") or "", r.get("precisions") or ""], "") for r in _dicts(fields.get("beneficiaires"))]
    return _grid(["Catégorie", "Précisions supplémentaires"], [3000, 7224], rows or [([UNKNOWN, UNKNOWN], "")])


def _table_initiatives(fields: dict) -> str:
    rows = [([r.get("nom") or "", r.get("description") or "", r.get("mutualisation") or UNKNOWN], "")
            for r in _dicts(fields.get("initiatives"))]
    return _grid(["Nom", "Description", "Potentiel de mutualisation"], [2400, 4824, 3000],
                 rows or [([UNKNOWN, UNKNOWN, UNKNOWN], "")])


def _table_solutions(fields: dict) -> str:
    thousands = lambda v: UNKNOWN if v is None else f"{_k(v)} k$"  # noqa: E731
    rows = []
    for i, r in enumerate(_dicts(fields.get("solutions")), 1):
        name = f"{i}. {r.get('nom') or ''}" + (" (recommandée)" if r.get("recommandee") is True else "")
        quo = "statu quo" in str(r.get("nom") or "").lower()
        cost, recur, months, ext = (_num(r.get(k)) for k in ("cout_k", "recurrence_k", "duree_mois", "externes_pct"))
        facts = [f"Coût : {'S. O.' if quo and cost is None else thousands(cost)}",
                 f"Récurrence/an : {thousands(recur)}",
                 f"Durée : {'S. O.' if quo and months is None else UNKNOWN if months is None else _jp(months) + ' mois'}",
                 f"Ressources externes : {'S. O.' if quo and ext is None else UNKNOWN if ext is None else _jp(ext) + ' %'}"]
        rows.append(([name, r.get("adequation") or UNKNOWN, "\n".join(facts), r.get("avantages") or UNKNOWN,
                      r.get("inconvenients") or UNKNOWN], "total" if r.get("recommandee") is True else ""))
    return _grid(["Options", "Adéquation avec les besoins d'affaires", "Éléments à considérer",
                  "Principaux avantages", "Principaux inconvénients"], [1800, 2200, 2024, 2100, 2100],
                 rows or [(["1. Statu quo", UNKNOWN, "Coût : S. O.", UNKNOWN, UNKNOWN], "")])


def _table_services_communs(fields: dict) -> str:
    rows = []
    for r in _dicts(fields.get("services_communs")):
        used = r.get("utilise")
        used = "Oui" if used is True else "Non" if used is False else str(used or UNKNOWN)
        rows.append(([r.get("service") or "", used, r.get("justification") or UNKNOWN], ""))
    return _grid(["Service commun gouvernemental", "Utilisé", "Justification"], [3400, 1100, 5724],
                 rows or [([UNKNOWN, UNKNOWN, UNKNOWN], "")])


def _table_objectifs(fields: dict) -> str:
    rows = [([r.get("objectif") or "", r.get("resultats") or "", r.get("moyens") or ""], "")
            for r in _dicts(fields.get("objectifs"))]
    return _grid(["Objectifs d'affaires", "Résultats attendus", "Moyens retenus"], [2800, 3600, 3824],
                 rows or [([UNKNOWN, UNKNOWN, UNKNOWN], "")])


def _gravity(p: float | None, i: float | None) -> str:
    if p is None or i is None:
        return UNKNOWN
    g = p * i
    level = "faible" if g <= 3 else "modéré" if g <= 6 else "élevé" if g < 12 else "très élevé"
    return f"{_jp(g)} ({level})"


def _table_risques(fields: dict) -> str:
    rows = []
    for i, r in enumerate(_dicts(fields.get("risques")), 1):
        p0, i0, p1, i1 = (_num(r.get(k)) for k in ("probabilite", "impact", "probabilite_residuelle", "impact_residuel"))
        rows.append(([str(i), r.get("titre") or "", _jp(p0), _jp(i0), _gravity(p0, i0), r.get("mesures") or UNKNOWN,
                      _jp(p1), _jp(i1), _gravity(p1, i1)], ""))
    return _grid(["N°", "Titre du risque", "Prob.", "Impact", "Gravité initiale", "Mesure d'atténuation",
                  "Prob. rés.", "Impact rés.", "Gravité résiduelle"],
                 [450, 1800, 700, 880, 1050, 2644, 700, 880, 1120],
                 rows or [(["1", UNKNOWN, UNKNOWN, UNKNOWN, UNKNOWN, UNKNOWN, UNKNOWN, UNKNOWN, UNKNOWN], "")])


def _effort_lines(given: dict, rows: tuple) -> list[tuple[str, float | None, float | None, float | None]]:
    out = []
    for key, label in rows:
        row = _obj(given.get(key))
        internal, external = _num(row.get("internes")), _num(row.get("externes"))
        out.append((label, internal, external, _total([internal, external])))
    return out


def _table_efforts(fields: dict) -> str:
    given = _obj(fields.get("efforts"))
    plan = _effort_lines(_obj(given.get("planification")), PLAN_ROWS)
    run = _effort_lines(_obj(given.get("execution")), EXEC_ROWS)
    sums = lambda lines, i: _total([l[i] for l in lines])  # noqa: E731
    plan_t, run_t = [sums(plan, i) for i in (1, 2, 3)], [sums(run, i) for i in (1, 2, 3)]
    grand = [_total([a, b]) for a, b in zip(plan_t, run_t)]
    rows = [_section("Étape de réalisation — phase de planification", 5)]
    rows += [([f"Efforts réels — {label}", _jp(i), _jp(e), _jp(t), _pct(t, plan_t[2])], "") for label, i, e, t in plan]
    rows.append((["Total — phase de planification", *(_jp(v) for v in plan_t), _pct(plan_t[2], plan_t[2])], "total"))
    rows.append(_section("Étape de réalisation — phase d'exécution", 5))
    rows += [([label, _jp(i), _jp(e), _jp(t), _pct(t, run_t[2])], "") for label, i, e, t in run]
    rows.append((["Total — phase d'exécution", *(_jp(v) for v in run_t), _pct(run_t[2], run_t[2])], "total"))
    rows.append((["Grand total", *(_jp(v) for v in grand), ""], "total"))
    rows.append((["Ratios internes — externes (selon jours-personnes)", _pct(grand[0], grand[2]),
                  _pct(grand[1], grand[2]), "", ""], "total"))
    people = _obj(given.get("personnes"))
    if people:
        ip, ep = _num(people.get("internes")), _num(people.get("externes"))
        rows.append((["Nombre total de personnes impliquées — phase d'exécution", _jp(ip), _jp(ep),
                      _jp(_total([ip, ep])), ""], ""))
    return _grid(["Catégorie", "Internes (j-p)", "Externes (j-p)", "Total (j-p)", "%"], [4224, 1600, 1600, 1600, 1200],
                 rows, numeric_from=1)


def _cost_line(given: dict, key: str) -> list[float | None]:
    row = _obj(given.get(key))
    return [_num(row.get(col)) for col, _c in COST_COLUMNS]


def cost_totals(fields: dict) -> dict[str, float | None]:
    """The planning total, the execution total before and after reserves, the reserves and the grand total (k$)."""
    given = _obj(fields.get("couts"))
    plan, run = _obj(given.get("planification")), _obj(given.get("execution"))
    plan_t = _total([_total(_cost_line(plan, k)) for k, _l in PLAN_ROWS]) if plan else None
    before = _total([_total(_cost_line(run, k)) for k, _l in EXEC_ROWS]) if run else None
    reserves = _total([_total(_cost_line(run, k)) for k, _l in RESERVE_ROWS]) if run else None
    execution = _total([before, reserves])
    return {"planification": plan_t, "avant_reserves": before, "reserves": reserves, "execution": execution,
            "total": _total([plan_t, execution])}


def _table_couts(fields: dict) -> str:
    given = _obj(fields.get("couts"))
    plan, run = _obj(given.get("planification")), _obj(given.get("execution"))
    n = len(COST_COLUMNS)
    column = lambda lines, i: _total([l[i] for l in lines])  # noqa: E731
    plan_lines = {k: _cost_line(plan, k) for k, _l in PLAN_ROWS}
    work = {k: _cost_line(run, k) for k, _l in EXEC_ROWS}
    reserves = {k: _cost_line(run, k) for k, _l in RESERVE_ROWS}
    plan_cols = [column(list(plan_lines.values()), i) for i in range(n)]
    work_cols = [column(list(work.values()), i) for i in range(n)]
    res_cols = [column(list(reserves.values()), i) for i in range(n)]
    run_cols = [_total([a, b]) for a, b in zip(work_cols, res_cols)]
    grand_cols = [_total([a, b]) for a, b in zip(plan_cols, run_cols)]
    plan_t, run_t = _total(plan_cols), _total(run_cols)

    def cells(label: str, values: list[float | None], whole: float | None) -> list[str]:
        t = _total(values)
        return [label, *(_k(v) for v in values), _k(t), _pct(t, whole)]

    rows = [_section("Étape de réalisation — phase de planification (montants réels)", n + 3)]
    rows += [(cells(label, plan_lines[k], plan_t), "") for k, label in PLAN_ROWS]
    rows.append((cells("Total — phase de planification", plan_cols, plan_t), "total"))
    rows.append(_section("Étape de réalisation — phase d'exécution", n + 3))
    rows += [(cells(label, work[k], run_t), "") for k, label in EXEC_ROWS]
    rows.append((cells("Sous-total — phase d'exécution avant réserves", work_cols, run_t), "total"))
    rows += [(cells(label, reserves[k], run_t), "") for k, label in RESERVE_ROWS]
    rows.append((cells("Sous-total — réserves", res_cols, run_t), "total"))
    rows.append((cells("Total — phase d'exécution", run_cols, run_t), "total"))
    rows.append((cells("Grand total", grand_cols, None)[:-1] + [""], "total"))
    return _grid(["Catégorie", *(c for _k2, c in COST_COLUMNS), "Total k$", "%"],
                 [2174, 1450, 1300, 1250, 1500, 1400, 1150], rows, numeric_from=1)


def _repartition_totals(fields: dict) -> dict[str, float | None]:
    given = _obj(fields.get("repartition"))
    n = len(_years(given, 5))
    out = {}
    for phase in ("planification", "execution"):
        contributors = _dicts(given.get(phase))
        values = [v for c in contributors for key in ("investissements", "depenses") for v in _amounts(c.get(key), n)]
        out[phase] = _total(values) if contributors else None
    out["total"] = _total([out["planification"], out["execution"]])
    return out


def _table_repartition(fields: dict) -> str:
    given = _obj(fields.get("repartition"))
    years = _years(given, 5)
    n = len(years)
    by_year = lambda group: [_total([g[i] for g in group]) if group else None for i in range(n)]  # noqa: E731

    def cells(label: str, values: list[float | None], whole: float | None) -> list[str]:
        t = _total(values)
        return [label, *(_k(v) for v in values), _k(t), _pct(t, whole)]

    rows, phase_years, all_inv, all_dep = [], {}, [], []
    for phase, title in (("planification", "Phase de planification"), ("execution", "Phase d'exécution")):
        contributors = _dicts(given.get(phase))
        inv = [_amounts(c.get("investissements"), n) for c in contributors]
        dep = [_amounts(c.get("depenses"), n) for c in contributors]
        all_inv += inv
        all_dep += dep
        phase_years[phase] = by_year(inv + dep)
        whole = _total(phase_years[phase])
        rows.append(_section(title, n + 3))
        for c, i_row, d_row in zip(contributors, inv, dep):
            name = str(c.get("nom") or "Contributeur")
            rows.append((cells(f"{name} — investissements en ressources informationnelles", i_row, whole), ""))
            rows.append((cells(f"{name} — dépenses en ressources informationnelles", d_row, whole), ""))
        rows.append((cells(f"Total — {title.lower()}", phase_years[phase], whole), "total"))
    grand_years = [_total([a, b]) for a, b in zip(phase_years["planification"], phase_years["execution"])]
    grand = _total(grand_years)
    rows.append((cells("Total — investissements du projet", by_year(all_inv), grand), "total"))
    rows.append((cells("Total — dépenses du projet", by_year(all_dep), grand), "total"))
    rows.append((cells("Grand total", grand_years, grand), "total"))
    first = WIDTH - 1050 * n - 1150 - 1150
    return _grid(["Catégorie / contributeur", *years, "Total k$", "%"], [first, *([1050] * n), 1150, 1150], rows,
                 numeric_from=1)


def _table_incidence(fields: dict) -> str:
    given = _obj(fields.get("incidence"))
    years = _years(given, 8)
    n = len(years)
    lines = {key: _amounts(given.get(key), n) for key, _l in INCIDENCE_ROWS}
    by_year = lambda keys: [_total([lines[k][i] for k in keys]) for i in range(n)]  # noqa: E731
    amort = by_year(("amortissement_actuelle", "amortissement_nouvelle"))
    recur = by_year(("recurrence_actuelle", "recurrence_nouvelle"))
    grand = [_total([a, b]) for a, b in zip(amort, recur)]
    cells = lambda label, values: [label, *(_k(v) for v in values), _k(_total(values))]  # noqa: E731
    rows = [(cells(label, lines[key]), "") for key, label in INCIDENCE_ROWS]
    rows.append((cells("Total — amortissement", amort), "total"))
    rows.append((cells("Total — récurrence", recur), "total"))
    rows.append((cells("Grand total (charge d'exploitation)", grand), "total"))
    width = min(1000, (WIDTH - 2400 - 1000) // n)
    return _grid(["Catégorie", *years, "Total k$"], [WIDTH - width * n - 1000, *([width] * n), 1000], rows,
                 numeric_from=1)


def montage_total(fields: dict) -> float | None:
    given = _obj(fields.get("montage"))
    n = len(_years(given, 4))
    sources = _dicts(given.get("sources"))
    return _total([v for s in sources for key in ("investissements", "depenses") for v in _amounts(s.get(key), n)]) \
        if sources else None


def _table_montage(fields: dict) -> str:
    given = _obj(fields.get("montage"))
    years = _years(given, 4)
    n = len(years)
    groups = {"gouvernement": [], "autre": []}
    for s in _dicts(given.get("sources")):
        groups["autre" if str(s.get("groupe") or "").lower().startswith("autre") else "gouvernement"].append(s)

    def pairs(s: dict) -> list[float | None]:
        inv, dep = _amounts(s.get("investissements"), n), _amounts(s.get("depenses"), n)
        return [v for i in range(n) for v in (inv[i], dep[i])]

    def cells(label: str, values: list[float | None]) -> list[str]:
        return [label, *(_k(v) for v in values), _k(_total(values))]

    # A group without a source gives 0, but only once a source is known: before that, the financing is unknown.
    empty = 0.0 if any(groups.values()) else None
    rows, group_totals = [], {}
    for key, title in (("gouvernement", "Gouvernement du Québec"), ("autre", "Autres que le gouvernement du Québec")):
        rows.append(_section(title, 2 * n + 2))
        lines = [pairs(s) for s in groups[key]]
        rows += [(cells(str(s.get("nom") or "Source"), line), "") for s, line in zip(groups[key], lines)]
        group_totals[key] = [_total([l[i] for l in lines]) if lines else empty for i in range(2 * n)]
    rows.append((cells("Total — gouvernement du Québec", group_totals["gouvernement"]), "total"))
    rows.append((cells("Total — autres que le gouvernement du Québec", group_totals["autre"]), "total"))
    rows.append((cells("Grand total", [_total([a, b]) for a, b in zip(group_totals["gouvernement"],
                                                                     group_totals["autre"])]), "total"))
    titles = ["Sources de financement"] + [f"{y} {kind}" for y in years for kind in ("Inv.", "Dép.")] + ["Total k$"]
    width = min(900, (WIDTH - 2200 - 1000) // (2 * n))
    return _grid(titles, [WIDTH - width * 2 * n - 1000, *([width] * (2 * n)), 1000], rows, numeric_from=1)


TABLES = {"historique": dd._table_historique, "acronymes": _table_acronymes, "criteres": dd._table_criteres,
          "exclusions": _table_exclusions, "echeancier": _table_echeancier, "jalons": _table_jalons,
          "parties_prenantes": _table_parties_prenantes, "beneficiaires": _table_beneficiaires,
          "initiatives": _table_initiatives, "solutions": _table_solutions,
          "services_communs": _table_services_communs, "objectifs": _table_objectifs, "risques": _table_risques,
          "efforts": _table_efforts, "couts": _table_couts, "repartition": _table_repartition,
          "incidence": _table_incidence, "montage": _table_montage}


# --- Checks ---------------------------------------------------------------------------------------

LISTS = ("acronymes", "exclusions", "jalons", "parties_prenantes", "beneficiaires", "initiatives", "solutions",
         "services_communs", "objectifs", "risques")
SOLUTION_NUMBERS = (("cout_k", "coût"), ("recurrence_k", "récurrence"), ("duree_mois", "durée"),
                    ("externes_pct", "ressources externes"))
RISK_NUMBERS = (("probabilite", "probabilité"), ("impact", "impact"),
                ("probabilite_residuelle", "probabilité résiduelle"), ("impact_residuel", "impact résiduel"))


def _figure_notes(fields: dict) -> list[str]:
    """Every figure that is missing, unreadable or ignored, table by table."""
    notes = dd.list_notes(fields, LISTS)
    for key, label in (("duree_planification_mois", "de planification"), ("duree_execution_mois", "d'exécution")):
        notes += dd.value_note("1.6", f"la durée de la phase {label}", fields.get(key), [_num(fields.get(key))])
    for s in _dicts(fields.get("solutions")):
        quo = "statu quo" in str(s.get("nom") or "").lower()  # the status quo has no cost, duration or resources
        gaps = [label + dd._unreadable(s.get(key)) for key, label in SOLUTION_NUMBERS if _num(s.get(key)) is None
                and not (quo and key != "recurrence_k" and dd._absent(s.get(key)))]
        if gaps:
            notes.append(f"2.1 : {s.get('nom') or 'solution sans nom'} — chiffres manquants : {', '.join(gaps)}.")
    for r in _dicts(fields.get("risques")):
        bad = [label + dd._unreadable(r.get(key)) for key, label in RISK_NUMBERS if _num(r.get(key)) not in (1, 2, 3, 4)]
        if bad:
            notes.append(f"3.2 : {r.get('titre') or 'risque sans titre'} — il faut un nombre de 1 à 4 pour : "
                         f"{', '.join(bad)}.")
    efforts, couts = _obj(fields.get("efforts")), _obj(fields.get("couts"))
    for phase, label, effort_rows, cost_rows in (
            ("planification", "planification", PLAN_ROWS, PLAN_ROWS),
            ("execution", "exécution", EXEC_ROWS, (*EXEC_ROWS, *RESERVE_ROWS))):
        notes += dd.number_notes(f"4.1, {label}", efforts.get(phase), effort_rows, dd.EFFORT_COLUMNS)
        notes += dd.number_notes(f"5.1, {label}", couts.get(phase), cost_rows, COST_COLUMNS)
    if efforts.get("personnes"):
        notes += dd.number_notes("4.1", {"personnes": efforts["personnes"]}, (("personnes", "Personnes impliquées"),),
                                 dd.EFFORT_COLUMNS)
    split, incidence, montage = (_obj(fields.get(k)) for k in ("repartition", "incidence", "montage"))
    notes += dd.list_notes({f"repartition.{p}": split.get(p) for p in ("planification", "execution")}
                           | {"montage.sources": montage.get("sources")},
                           ("repartition.planification", "repartition.execution", "montage.sources"))
    lines = [line for phase, label in (("planification", "planification"), ("execution", "exécution"))
             for line in dd.yearly_lines(split.get(phase), f"{label}, ") or [(label, None)]]
    notes += dd.year_notes("5.2", split, 5, lines)
    notes += dd.year_notes("5.3", incidence, 8, [(label, incidence.get(key)) for key, label in INCIDENCE_ROWS])
    return notes + dd.year_notes("5.4", montage, 4, dd.yearly_lines(montage.get("sources")))


def check(fields: dict) -> list[str]:
    """What does not follow the guide, for the agent to fix or to tell the user (French)."""
    notes = []
    criteres = _obj(fields.get("criteres"))
    if not any(re.match(r"^\s*oui\b", str(criteres.get(k) or ""), re.I) for k, _l in dd.CRITERIA):
        notes.append("1.2 : aucun critère d'autorisation n'est à « Oui » ; le projet doit en remplir au moins un.")
    jalons = _dicts(fields.get("jalons"))
    if not 4 <= len(jalons) <= 8:
        notes.append(f"1.6 : {len(jalons)} jalon(s) stratégique(s) ; le guide en demande de quatre à huit pour la "
                     "phase d'exécution.")
    if not str(fields.get("debut_execution") or "").strip():
        notes.append("1.6 : le mois et l'année du début de la phase d'exécution manquent.")
    solutions = _dicts(fields.get("solutions"))
    if not any("statu quo" in str(s.get("nom") or "").lower() for s in solutions):
        notes.append("2.1 : le statu quo manque ; il sert de base de comparaison aux autres solutions.")
    chosen = [s for s in solutions if s.get("recommandee") is True]
    if len(chosen) != 1:
        notes.append(f"2.1 et 2.2 : {len(chosen)} solution(s) marquée(s) « recommandée » ; il en faut une seule.")
    if not str(fields.get("benefices") or "").strip():
        notes.append("2.4 : aucun bénéfice ; sans bénéfice démontré, un projet qualifié ne peut pas être autorisé.")
    if not _dicts(fields.get("risques")):
        notes.append("3.2 : aucun risque dans le tableau des risques.")
    notes += dd.empty_notes(fields, FIELDS, ("benefices", "debut_execution"))  # these two have their note above
    notes += _figure_notes(fields)
    unchecked = "n'a pas pu être vérifiée : il manque des chiffres."
    totals = cost_totals(fields)
    if not totals["avant_reserves"] or totals["reserves"] is None:
        notes.append(f"5.1 : la part des réserves (de 15 % à 20 %) {unchecked}")
    if totals["avant_reserves"] and totals["reserves"] is not None:
        share = 100 * totals["reserves"] / totals["avant_reserves"]
        if not 15 <= share <= 20:
            notes.append(f"5.1 : les réserves font {round(share)} % du coût d'exécution avant réserves ; le guide "
                         "recommande de 15 % à 20 % (justifier l'écart dans les hypothèses).")
    spread = _repartition_totals(fields)
    for phase, label in (("planification", "de planification"), ("execution", "d'exécution")):
        if totals[phase] is None or spread[phase] is None:
            notes.append(f"5.2 : l'égalité entre la répartition annuelle de la phase {label} et son coût (5.1) {unchecked}")
        elif abs(totals[phase] - spread[phase]) > 0.05:
            notes.append(f"5.2 : la répartition annuelle de la phase {label} totalise {_k(spread[phase])} k$, mais le "
                         f"coût de la phase (5.1) est de {_k(totals[phase])} k$ ; les deux doivent être égaux.")
    funded = montage_total(fields)
    if totals["total"] is None or funded is None:
        notes.append(f"5.4 : l'égalité entre le montage financier et le coût total du projet (5.1) {unchecked}")
    elif abs(totals["total"] - funded) > 0.05:
        notes.append(f"5.4 : le montage financier totalise {_k(funded)} k$, mais le coût total du projet (5.1) est de "
                     f"{_k(totals['total'])} k$ ; les deux doivent être égaux.")
    return notes


# --- Filling --------------------------------------------------------------------------------------

def fill(fields: dict[str, Any], out: Path, template: Path = TEMPLATE) -> Path:
    """Write *out*: the template with the answers in place of its placeholders and tables."""
    if not template.is_file():
        build_template(template)
    with zipfile.ZipFile(template) as src:
        parts = {info.filename: src.read(info.filename) for info in src.infolist()}
    xml = parts["word/document.xml"].decode("utf-8")
    values = dict(fields)
    values.setdefault("organisme", ORGANISME)

    def table(m: re.Match) -> str:
        build = TABLES.get(m.group(1))
        return (build(values) + fd._p(after=0)) if build else m.group(0)

    xml = dd._TABLE_PARA.sub(table, xml)
    xml = fd._PARA.sub(lambda m: fd._fill_paragraph(m.group(0), values), xml)
    parts["word/document.xml"] = xml.encode("utf-8")
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_name(out.name + ".tmp")
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in parts.items():
            z.writestr(name, data)
    tmp.replace(out)
    return out


read = fd.read
