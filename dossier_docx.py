"""The dossier d'opportunité (Phase 2 of the LGGRI process) as a Microsoft Word document, standard library only.

It follows the SCT's « Dossier d'opportunité allégé » (guide and example of November 2026): identification,
version history, then 1. Description des besoins d'affaires (1.1 to 1.6), 2. Présentation des solutions possibles
(2.1, 2.2), 3. Échéancier, budget et bénéfices (3.1 to 3.3) and 4. Phase de planification (4.1 to 4.4).

``build_template`` writes ``agents/uqac/templates/dossier-opportunite.docx``, in the style of the fiche
d'initiative (``fiche_docx``), with ``{{champ}}`` placeholders. A paragraph that holds only ``{{tableau.<nom>}}``
is replaced by a table built from the agent's answers. The code computes every total, sub-total and percentage
of those tables, and the planning-phase totals of 3.1 and 3.2, so the figures always agree with each other.

``fill`` writes a version; ``read`` (from ``fiche_docx``) reports the comments the user wrote in Word.
"""

from __future__ import annotations

import re
import zipfile
from pathlib import Path
from typing import Any

from . import fiche_docx as fd

TEMPLATE = Path(__file__).resolve().parent / "agents" / "uqac" / "templates" / "dossier-opportunite.docx"
UNKNOWN = fd.UNKNOWN
ORGANISME = "Université du Québec à Chicoutimi (UQAC)"

TEXT_FIELDS = (
    "titre", "code_projet", "date", "version", "statut", "organisme", "approuve_par", "approuve_le",
    "contexte", "donnees", "criteres_note", "problematique", "besoins", "approche", "situation_souhaitee",
    "contexte_technologique", "portee_inclus", "portee_exclus", "dependances", "scenarios_note", "benefices",
    "debut_planification", "reserves_justification", "capitalisation",
)
TABLE_FIELDS = ("historique", "criteres", "clientele", "initiatives", "scenarios", "duree_planification_mois",
                "duree_execution_mois", "budget_execution_k", "jalons", "efforts", "budget", "repartition")
FIELDS = TEXT_FIELDS + TABLE_FIELDS

CRITERIA = (
    ("loi", "Projet découlant d'une loi, d'un règlement ou d'une orientation gouvernementale"),
    ("benefices", "Projet pour lequel des bénéfices sont démontrés (cadre gouvernemental de gestion des bénéfices)"),
    ("desuetude", "Projet répondant à la désuétude d'un actif informationnel (le statu quo est un risque majeur "
                  "pour la continuité des services ou des opérations)"),
)
EFFORT_ROWS = (("mise_en_oeuvre", "Efforts estimés — travaux de mise en œuvre"),
               ("gestion_projet", "Efforts estimés — gestion de projet"),
               ("gestion_risques", "Efforts estimés — gestion des risques"))
EFFORT_COLUMNS = (("internes", "internes"), ("externes", "externes"))
BUDGET_COLUMNS = (("remuneration", "Rémunération"), ("ressources_externes", "Ressources externes"),
                  ("impartition", "Impartition"), ("acquisition", "Acquisition, location, autres frais"))
BUDGET_ROWS = (("mise_en_oeuvre", "Travaux de mise en œuvre"), ("gestion_projet", "Gestion de projet"),
               ("gestion_risques", "Gestion des risques"))
RESERVE_ROWS = (("aleas", "Réserve pour aléas (risques connus)"), ("imprevus", "Réserve pour imprévus (risques inconnus)"))

ACCENT = "0D9488"  # the colour of phase 2 (see fiche_docx.ACCENT)
WIDTH = 10224  # the text width of a letter page with the fiche's margins, in twentieths of a point


# --- Building the template ------------------------------------------------------------------------

def _h(text: str, level: int) -> str:
    return fd._p(text, style=f"Heading{level}")


def _hint(text: str) -> str:
    return fd._p(text, color=fd.GREY, size=18)


def _document_xml() -> str:
    two = [3400, 6824]
    body = [
        fd.band("Dossier d'opportunité", "{{titre}}", ACCENT, 400, 150, 150),
        fd._table(two, [fd._row([fd._cell(fd._label(label), two[0], fd.PALE), fd._cell(fd._value(ph, bold), two[1])])
                        for label, ph, bold in (
                            ("Projet", "{{titre}}", True), ("Code du projet", "{{code_projet}}", False),
                            ("Date", "{{date}}", False), ("Version", "{{version}}", True),
                            ("Statut", "{{statut}}", True), ("Organisme", "{{organisme}}", False),
                            ("Approuvé par", "{{approuve_par}}", False), ("Approuvé le", "{{approuve_le}}", False))]),
        fd.PAGE_BREAK,  # the cover ends here
        _h("Historique des versions", 1),
        fd._p("{{tableau.historique}}"),
        _h("1. Description des besoins d'affaires", 1),
        _h("1.1. Contexte du projet", 2),
        fd._p("{{contexte}}"),
        _h("Nature des données concernées", 3),
        fd._p("{{donnees}}"),
        _h("1.2. Critères d'autorisation du projet", 2),
        _hint("Le projet doit répondre à au moins un des trois critères (article 10 des Règles relatives à la "
              "gestion des projets en ressources informationnelles)."),
        fd._p("{{tableau.criteres}}"),
        fd._p("{{criteres_note}}"),
        _h("1.3. Problématique à résoudre", 2),
        fd._p("{{problematique}}"),
        _h("1.4. Besoins d'affaires", 2),
        fd._p("{{besoins}}"),
        _h("Clientèle cible", 3),
        fd._p("{{tableau.clientele}}"),
        _h("Approche utilisée pour établir les besoins", 3),
        fd._p("{{approche}}"),
        _h("1.5. Situation souhaitée", 2),
        fd._p("{{situation_souhaitee}}"),
        _h("Contexte d'affaires et technologique", 3),
        fd._p("{{contexte_technologique}}"),
        _h("1.6. Portée globale du projet", 2),
        _h("Inclus dans la portée", 3),
        fd._p("{{portee_inclus}}"),
        _h("Exclus de la portée", 3),
        fd._p("{{portee_exclus}}"),
        _h("Interactions et dépendances", 3),
        fd._p("{{dependances}}"),
        _h("2. Présentation des solutions possibles", 1),
        _h("2.1. Liste d'initiatives comparables", 2),
        fd._p("{{tableau.initiatives}}"),
        _h("2.2. Liste des scénarios de solution retenus pour analyse", 2),
        fd._p("{{tableau.scenarios}}"),
        fd._p("{{scenarios_note}}"),
        _h("3. Échéancier, budget et bénéfices du projet", 1),
        _h("3.1. Échéancier envisagé", 2),
        fd._p("{{tableau.echeancier}}"),
        _h("3.2. Budget envisagé", 2),
        fd._p("{{tableau.budget_global}}"),
        _h("3.3. Bénéfices attendus", 2),
        fd._p("{{benefices}}"),
        _h("4. Phase de planification du projet", 1),
        _h("4.1. Échéancier envisagé de la phase de planification", 2),
        fd._p("{{debut_planification}}"),
        fd._p("{{tableau.jalons}}"),
        _h("4.2. Évaluation des efforts des ressources (en jours-personnes)", 2),
        fd._p("{{tableau.efforts}}"),
        _h("4.3. Répartition du budget de la phase de planification (en k$)", 2),
        fd._p("{{tableau.budget}}"),
        fd._p("{{reserves_justification}}"),
        _h("4.4. Répartition annuelle des investissements et des dépenses, par contributeur (en k$)", 2),
        fd._p("{{tableau.repartition}}"),
        fd._p("{{capitalisation}}"),
        fd._p(after=0),
    ]
    sect = ('<w:sectPr><w:footerReference w:type="default" r:id="rIdFooter"/>'
            '<w:pgSz w:w="12240" w:h="15840"/>'
            '<w:pgMar w:top="1080" w:right="1008" w:bottom="1080" w:left="1008" w:header="567" w:footer="567" '
            'w:gutter="0"/><w:titlePg/></w:sectPr>')
    return (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
            f'<w:document xmlns:w="{fd.W_NS}" xmlns:r="{fd.R_NS}" xmlns:v="{fd.V_NS}"><w:body>{"".join(body)}{sect}</w:body></w:document>')


def _styles_xml(accent: str = ACCENT) -> str:
    """The fiche's styles with the document's *accent*, plus a third heading level."""
    styles = fd._styles_xml(accent)
    heading3 = ('<w:style w:type="paragraph" w:styleId="Heading3"><w:name w:val="heading 3"/><w:basedOn w:val="Normal"/>'
                '<w:next w:val="Normal"/><w:uiPriority w:val="9"/><w:qFormat/><w:pPr><w:keepNext/><w:keepLines/>'
                '<w:spacing w:before="140" w:after="80"/><w:outlineLvl w:val="2"/></w:pPr>'
                f'<w:rPr><w:b/><w:i/><w:color w:val="{fd.NAVY}"/><w:sz w:val="20"/><w:szCs w:val="20"/></w:rPr></w:style>')
    return styles.replace("</w:styles>", heading3 + "</w:styles>")


def _footer_xml() -> str:
    return fd._footer_xml().replace("FO-STI-001 · Fiche d\\'initiative", "Dossier d'opportunité").replace(
        "FO-STI-001 · Fiche d'initiative", "Dossier d'opportunité")


def build_template(path: Path = TEMPLATE) -> Path:
    """Write the Word template of the dossier d'opportunité."""
    path.parent.mkdir(parents=True, exist_ok=True)
    parts = dict(fd._PARTS, **{"word/document.xml": _document_xml(), "word/styles.xml": _styles_xml(),
                               "word/footer1.xml": _footer_xml()})
    parts["docProps/core.xml"] = parts["docProps/core.xml"].replace("Fiche d'initiative (FO-STI-001)",
                                                                    "Dossier d'opportunité")
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for name in ("[Content_Types].xml", "_rels/.rels", *sorted(set(parts) - {"[Content_Types].xml", "_rels/.rels"})):
            z.writestr(name, parts[name])
    return path


# --- Numbers --------------------------------------------------------------------------------------

_SEVERAL_NUMBERS = re.compile(r"\d[^\d]*[^\d\s,.][^\d]*\d")  # « 12 à 15 », « 12 k$ (2027) »: not one number


def _num(value: Any) -> float | None:
    """A number from the agent: 12, 12.5, « 12,5 », « 12 k$ »; None when unknown or not one number."""
    if isinstance(value, bool) or value is None:
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if _SEVERAL_NUMBERS.search(str(value)):
        return None
    text = re.sub(r"[^\d,.\-]", "", str(value).replace("\u00a0", "").replace(" ", "")).replace(",", ".")
    try:
        return float(text) if text not in ("", "-", ".") else None
    except ValueError:
        return None


def _total(values: list[float | None]) -> float | None:
    return None if any(v is None for v in values) else sum(values)  # type: ignore[arg-type]


def _k(value: float | None) -> str:
    """240.0 → « 240,0 » (k$, one decimal, French)."""
    return UNKNOWN if value is None else f"{value:,.1f}".replace(",", "\u00a0").replace(".", ",")


def _jp(value: float | None) -> str:
    """Days-persons: whole numbers when they are whole."""
    if value is None:
        return UNKNOWN
    return f"{value:,.0f}".replace(",", "\u00a0") if value == int(value) else f"{value:,.1f}".replace(",", "\u00a0").replace(".", ",")


def _pct(part: float | None, whole: float | None) -> str:
    if part is None or not whole:
        return "—" if whole == 0 else UNKNOWN
    return f"{100 * part / whole:.1f}".removesuffix(".0").replace(".", ",") + " %"  # 62,5 %: a column adds up to 100


def _range(value: Any) -> tuple[float | None, float | None]:
    """« 36 », [36, 48] or {« min »: 36, « max »: 48}: the low and high ends."""
    if isinstance(value, dict):
        return _num(value.get("min")), _num(value.get("max"))
    if isinstance(value, (list, tuple)):
        nums = [_num(v) for v in value][:2] or [None]
        return nums[0], nums[-1]
    low = _num(value)
    return low, low


def _span(low: float | None, high: float | None, unit: str, fmt) -> str:
    if low is None or high is None:
        return UNKNOWN
    return f"{fmt(low)} {unit}" if low == high else f"entre {fmt(low)} et {fmt(high)} {unit}"


# --- Tables built from the answers -----------------------------------------------------------------

def _text_cell(text: Any, width: int, *, bold: bool = False, fill: str = "", right: bool = False) -> str:
    lines, bullets = ([""], False) if text == "" else fd._lines(text)  # « » is a cell left empty on purpose
    # « À préciser » in a narrow column: smaller margins and letters, so that Word never cuts « préciser ».
    narrow = width < 1100 and text == UNKNOWN
    size, side = (min(19, (width - 80) // 42), 40) if narrow else (19, None)
    paras = []
    for line in lines:
        line, bullet = fd._item(line, bullets)
        jc = '<w:jc w:val="right"/>' if right else ""
        ppr = f'<w:pPr><w:spacing w:before="0" w:after="0"/>{jc}</w:pPr>'
        rpr = fd._rpr(bold=bold, color=fd.INK if bold else fd.TEXT, size=size)
        paras.append(f'<w:p>{ppr}<w:r>{rpr}<w:t xml:space="preserve">{fd.escape(fd.french(("• " if bullet else "") + line))}'
                     f'</w:t></w:r></w:p>')
    return fd._cell("".join(paras), width, fill, side)


def _together(row: str) -> str:
    """The row, kept on the same page as the next one."""
    return re.sub(r"<w:pPr>(?!<w:keepNext/>)", "<w:pPr><w:keepNext/>", row)


def _grid(titles: list[str], widths: list[int], rows: list[tuple[list[Any], str]], numeric_from: int = 99) -> str:
    """A table: a header row, then rows of (cells, kind) where kind is « » or « total » (bold, shaded)."""
    out = [fd._header_row(titles, widths)]
    for cells, kind in rows:
        out.append(fd._row([_text_cell(c, w, bold=kind == "total", fill=fd.PALE if kind == "total" else "",
                                       right=i >= numeric_from)
                            for i, (c, w) in enumerate(zip(cells, widths))]))
    for i, (cells, _kind) in enumerate(rows[:-1], 1):  # a row that names the part below it stays with that part
        if len(cells) > 1 and all(c == "" for c in cells[1:]):
            out[i] = _together(out[i])
    if len(rows) <= 6 and sum(len(str(c)) for cells, _kind in rows for c in cells) <= 600:  # a short table is never cut
        out[:-1] = [_together(row) for row in out[:-1]]
    return fd._table(widths, out)


def _dicts(value: Any) -> list[dict]:
    return [v for v in value if isinstance(v, dict)] if isinstance(value, (list, tuple)) else []


def _obj(value: Any) -> dict:
    return value if isinstance(value, dict) else {}


def _amounts(value: Any, n: int) -> list[float | None]:
    """A list of amounts, one per year: missing trailing ones are 0, an absent list is unknown."""
    values = [_num(v) for v in value][:n] if isinstance(value, (list, tuple)) else []
    return values + [0.0] * (n - len(values)) if values else [None] * n


def _years(given: dict, limit: int) -> list[str]:
    years = given.get("annees")
    return [str(y) for y in years][:limit] if isinstance(years, (list, tuple)) and years else ["Année 1"]


def _table_historique(fields: dict) -> str:
    rows = [([r.get("version") or "—", r.get("description") or r.get("action") or "", r.get("date") or "",
              r.get("contributeur") or r.get("acteur") or ""], "") for r in _dicts(fields.get("historique"))]
    return _grid(["Version", "Description", "Date", "Contributeur"], [1200, 5224, 1600, 2200], rows or [(["—"] * 4, "")])


def _table_criteres(fields: dict) -> str:
    given = fields.get("criteres") if isinstance(fields.get("criteres"), dict) else {}
    rows = []
    for key, label in CRITERIA:
        answer = str(given.get(key) or "").strip() or UNKNOWN
        found = re.match(r"^\s*(Oui|Non)\b\s*[—–:,-]?\s*(.*)$", answer, re.I | re.S)
        yes_no, why = (found.group(1).capitalize(), found.group(2).strip()) if found else (UNKNOWN, answer)
        rows.append(([label, yes_no, why or ("—" if yes_no == "Non" else UNKNOWN)], ""))
    return _grid(["Critère", "Répond", "Justification"], [3900, 1100, 5224], rows)


def _table_clientele(fields: dict) -> str:
    rows = [([r.get("categorie") or "", r.get("precisions") or ""], "") for r in _dicts(fields.get("clientele"))]
    return _grid(["Catégorie", "Précisions"], [3000, 7224], rows or [([UNKNOWN, UNKNOWN], "")])


def _table_initiatives(fields: dict) -> str:
    rows = [([r.get("nom") or "", r.get("description") or "", r.get("cout") or UNKNOWN, r.get("duree") or UNKNOWN], "")
            for r in _dicts(fields.get("initiatives"))]
    return _grid(["Initiative (organisme)", "Description et potentiel de mutualisation", "Coût approx.", "Durée"],
                 [2200, 4624, 2000, 1400], rows or [([UNKNOWN, UNKNOWN, "", ""], "")])


def _table_scenarios(fields: dict) -> str:
    rows = []
    for i, r in enumerate(_dicts(fields.get("scenarios")), 1):
        kept = r.get("retenu")
        kept = "Oui" if kept is True else "Non" if kept is False else str(kept or UNKNOWN)
        rows.append(([str(i), r.get("nom") or "", r.get("description") or "", kept], ""))
    return _grid(["N°", "Scénario", "Description", "Retenu pour analyse"], [600, 2600, 5224, 1800],
                 rows or [(["1", "Statu quo", UNKNOWN, "Oui (référence)"], "")])


def _planning_total(fields: dict) -> float | None:
    budget = fields.get("budget") if isinstance(fields.get("budget"), dict) else {}
    cells = [_num((budget.get(row) or {}).get(col)) if isinstance(budget.get(row), dict) else None
             for row, _l in (*BUDGET_ROWS, *RESERVE_ROWS) for col, _c in BUDGET_COLUMNS]
    return _total(cells) if budget else None


def _spread_total(fields: dict) -> float | None:
    rep = _obj(fields.get("repartition"))
    lines, n = yearly_lines(rep.get("contributeurs")), len(_years(rep, MAX_YEARS))
    return _total([v for _name, value in lines for v in _amounts(value, n)]) if lines else None


def _known_planning_total(fields: dict) -> tuple[float | None, str]:
    """The cost of the planning phase and its section: the budget (4.3), or the annual split (4.4) when only the
    total is known, so 3.2 and 4.3 never say « À préciser » for an amount 4.4 gives."""
    plan = _planning_total(fields)
    if plan is None and (spread := _spread_total(fields)) is not None:
        return spread, "4.4"
    return plan, "4.3"


def _table_echeancier(fields: dict) -> str:
    plan, _ = _range(fields.get("duree_planification_mois"))
    low, high = _range(fields.get("duree_execution_mois"))
    total = (plan + low if plan is not None and low is not None else None,
             plan + high if plan is not None and high is not None else None)
    fmt = lambda v: _jp(v)  # noqa: E731 — months, whole when whole
    return _grid(["Phase", "Durée estimée"], [5112, 5112], [
        (["Phase de planification", _span(plan, plan, "mois", fmt)], ""),
        (["Phase d'exécution", _span(low, high, "mois", fmt)], ""),
        (["Durée globale du projet", _span(*total, "mois", fmt)], "total"),
    ])


def _table_budget_global(fields: dict) -> str:
    plan, ref = _known_planning_total(fields)
    low, high = _range(fields.get("budget_execution_k"))
    total = (plan + low if plan is not None and low is not None else None,
             plan + high if plan is not None and high is not None else None)
    return _grid(["Phase", "Coût estimé"], [5112, 5112], [
        ([f"Phase de planification (voir {ref})", _span(plan, plan, "k$", _k)], ""),
        (["Phase d'exécution (fourchette, à titre indicatif)", _span(low, high, "k$", _k)], ""),
        (["Coût total prévu", _span(*total, "k$", _k)], "total"),
    ])


def _table_jalons(fields: dict) -> str:
    rows = [([str(i), r.get("description") or "", r.get("debut") or UNKNOWN, r.get("fin") or UNKNOWN], "")
            for i, r in enumerate(_dicts(fields.get("jalons")), 1)]
    return _grid(["N°", "Jalon stratégique", "Début estimé", "Fin estimée"], [600, 6024, 1800, 1800],
                 rows or [(["1", UNKNOWN, UNKNOWN, UNKNOWN], "")])


def _table_efforts(fields: dict) -> str:
    given = fields.get("efforts") if isinstance(fields.get("efforts"), dict) else {}
    lines = []
    for key, label in EFFORT_ROWS:
        row = given.get(key) if isinstance(given.get(key), dict) else {}
        internal, external = _num(row.get("internes")), _num(row.get("externes"))
        lines.append((label, internal, external, _total([internal, external])))
    internal_all = _total([l[1] for l in lines])
    external_all = _total([l[2] for l in lines])
    grand = _total([internal_all, external_all])
    rows = [([label, _jp(i), _jp(e), _jp(t), _pct(t, grand)], "") for label, i, e, t in lines]
    rows.append((["Grand total — phase de planification", _jp(internal_all), _jp(external_all), _jp(grand), _pct(grand, grand)],
                 "total"))
    rows.append((["Ratios internes — externes", _pct(internal_all, grand), _pct(external_all, grand), "", ""], "total"))
    return _grid(["Catégorie", "Internes (j-p)", "Externes (j-p)", "Total (j-p)", "%"], [4224, 1600, 1600, 1600, 1200],
                 rows, numeric_from=1)


def _table_budget(fields: dict) -> str:
    given = fields.get("budget") if isinstance(fields.get("budget"), dict) else {}

    def line(key: str) -> list[float | None]:
        row = given.get(key) if isinstance(given.get(key), dict) else {}
        return [_num(row.get(col)) for col, _c in BUDGET_COLUMNS]

    work = {key: line(key) for key, _l in BUDGET_ROWS}
    reserves = {key: line(key) for key, _l in RESERVE_ROWS}
    column = lambda group, i: _total([v[i] for v in group.values()])  # noqa: E731
    sub_work = [column(work, i) for i in range(len(BUDGET_COLUMNS))]
    sub_res = [column(reserves, i) for i in range(len(BUDGET_COLUMNS))]
    grand_cols = [_total([a, b]) for a, b in zip(sub_work, sub_res)]
    grand = _total(grand_cols)

    def cells(label: str, values: list[float | None]) -> list[str]:
        t = _total(values)
        return [label, *(_k(v) for v in values), _k(t), _pct(t, grand)]

    rows = [(cells(label, work[key]), "") for key, label in BUDGET_ROWS]
    rows.append((cells("Sous-total — avant réserves", sub_work), "total"))
    rows += [(cells(label, reserves[key]), "") for key, label in RESERVE_ROWS]
    rows.append((cells("Sous-total — réserves", sub_res), "total"))
    known, _ref = _known_planning_total(fields)
    rows.append((["Grand total — phase de planification", *(_k(v) for v in grand_cols), _k(known), _pct(known, known)],
                 "total"))
    return _grid(["Catégorie", *(c for _k2, c in BUDGET_COLUMNS), "Total k$", "%"],
                 [2074, 1500, 1300, 1300, 1500, 1400, 1150], rows, numeric_from=1)


def _table_repartition(fields: dict) -> str:
    given = fields.get("repartition") if isinstance(fields.get("repartition"), dict) else {}
    years = _years(given, MAX_YEARS)
    n = len(years)
    contributors = _dicts(given.get("contributeurs"))
    invest = [_amounts(c.get("investissements"), n) for c in contributors]
    spend = [_amounts(c.get("depenses"), n) for c in contributors]
    by_year = lambda group: [_total([g[i] for g in group]) if group else None for i in range(n)]  # noqa: E731
    inv_year, dep_year = by_year(invest), by_year(spend)
    all_year = [_total([a, b]) for a, b in zip(inv_year, dep_year)]
    grand = _total(all_year)

    def cells(label: str, values: list[float | None]) -> list[str]:
        t = _total(values)
        return [label, *(_k(v) for v in values), _k(t), _pct(t, grand)]

    rows = []
    for c, inv, dep in zip(contributors, invest, spend):
        name = str(c.get("nom") or "Contributeur")
        rows.append((cells(f"{name} — investissements en ressources informationnelles", inv), ""))
        rows.append((cells(f"{name} — dépenses en ressources informationnelles", dep), ""))
        rows.append((cells(f"Total — {name}", [_total([a, b]) for a, b in zip(inv, dep)]), "total"))
    rows.append((cells("Total — investissements", inv_year), "total"))
    rows.append((cells("Total — dépenses", dep_year), "total"))
    rows.append((cells("Grand total — phase de planification", all_year), "total"))
    first = WIDTH - 1150 * n - 1150 - 1150
    return _grid(["Catégorie / contributeur", *years, "Total k$", "%"], [first, *([1150] * n), 1150, 1150], rows,
                 numeric_from=1)


TABLES = {"historique": _table_historique, "criteres": _table_criteres, "clientele": _table_clientele,
          "initiatives": _table_initiatives, "scenarios": _table_scenarios, "echeancier": _table_echeancier,
          "budget_global": _table_budget_global, "jalons": _table_jalons, "efforts": _table_efforts,
          "budget": _table_budget, "repartition": _table_repartition}


# --- Checks ---------------------------------------------------------------------------------------
# A figure left out or unreadable makes the totals that use it « À préciser », and a check on these totals cannot
# run: each is reported, so a wrong budget never passes for a verified one.

MAX_YEARS = 4
LISTS = ("clientele", "initiatives", "scenarios", "jalons")


def _absent(value: Any) -> bool:
    return value is None or value == "" or value == []


def _unreadable(value: Any) -> str:
    if _absent(value) or str(value).strip().lower() == UNKNOWN.lower():  # said to be unknown, not misread
        return ""
    return f" « {str(value)[:40]} » illisible"


# Filled by the tool or outside the project, or already reported by a check of their own.
NOT_REPORTED = {"code_projet", "date", "version", "statut", "organisme", "approuve_par", "approuve_le", "historique",
                "criteres", "jalons", "scenarios", "solutions", "risques", "efforts", "budget", "couts", "repartition",
                "incidence", "montage", "duree_planification_mois", "duree_execution_mois", "budget_execution_k"}


def empty_notes(fields: dict, names: tuple[str, ...], also: tuple[str, ...] = ()) -> list[str]:
    """The fields nobody filled, all at once: a forgotten section is found at the first version, not the third."""
    empty = [n for n in names if n not in NOT_REPORTED and n not in also
             and (fields.get(n) is None or not str(fields[n]).strip())]  # an empty list says « none »
    return [f"Champs vides, « À préciser » dans le document : {', '.join(empty)}."] if empty else []


def list_notes(fields: dict, names: tuple[str, ...]) -> list[str]:
    """The table fields that are not a list of objects: what is not one is left out of the document."""
    notes = []
    for name in names:
        value = fields.get(name)
        if _absent(value):
            continue
        if not isinstance(value, (list, tuple)):
            notes.append(f"{name} : ce champ n'est pas une liste ; il est absent du document.")
        elif len(_dicts(value)) < len(value):
            notes.append(f"{name} : {len(value) - len(_dicts(value))} ligne(s) mal formée(s), absente(s) du document.")
    return notes


def number_notes(ref: str, given: Any, rows: tuple, columns: tuple, also: tuple[str, ...] = ()) -> list[str]:
    """The figures of a table (rows × columns) that are missing or unreadable, and the names it does not have."""
    given = _obj(given)
    if not given:
        return [f"{ref} : aucun chiffre ; les totaux restent « À préciser »."]
    gaps = []
    unknown = [str(k) for k in given if k not in {key for key, _l in rows} and k not in also]
    for key, label in rows:
        row = _obj(given.get(key))
        missing = [name + _unreadable(row.get(col)) for col, name in columns if _num(row.get(col)) is None]
        if missing:
            gaps.append(f"{label} ({', '.join(missing)})" if row else label)
        unknown += [f"{key}.{k}" for k in row if k not in {col for col, _n in columns}]
    notes = []
    if gaps:
        notes.append(f"{ref} : chiffres manquants ou illisibles — {' ; '.join(gaps)}. Les totaux qui en dépendent "
                     "restent « À préciser » (écrire 0 quand il n'y a rien).")
    if unknown:
        notes.append(f"{ref} : noms inconnus, ignorés — {', '.join(unknown)}.")
    return notes


def year_notes(ref: str, given: Any, limit: int, lines: list[tuple[str, Any]]) -> list[str]:
    """The amounts per year of a table that are missing, unreadable, or do not match its years."""
    years = _obj(given).get("annees")
    if not isinstance(years, (list, tuple)) or not years:
        return [f"{ref} : les années (« annees ») manquent ; le tableau n'a qu'une « Année 1 »."] + (
            year_notes(ref, {"annees": ["Année 1"]}, limit, lines))
    notes = []
    if len(years) > limit:
        notes.append(f"{ref} : {len(years)} années, mais le tableau en montre {limit} ; les suivantes sont ignorées.")
    n = min(len(years), limit)
    if not lines:
        notes.append(f"{ref} : aucun montant ; les totaux restent « À préciser ».")
    for name, value in lines:
        if not isinstance(value, (list, tuple)) or not value:
            notes.append(f"{ref} : {name} — montants manquants{_unreadable(value)} ; les totaux restent « À préciser ».")
            continue
        bad = [str(v) for v in value[:n] if _num(v) is None]
        if bad:
            notes.append(f"{ref} : {name} — montants illisibles ({', '.join(bad)}) ; les totaux restent « À préciser ».")
        if len(value) < n:
            notes.append(f"{ref} : {name} — {len(value)} montant(s) pour {n} années ; les autres comptent pour 0.")
        elif len(value) > len(years):
            notes.append(f"{ref} : {name} — {len(value)} montants pour {len(years)} année(s) ; le surplus est ignoré.")
    return notes


def yearly_lines(items: Any, prefix: str = "") -> list[tuple[str, Any]]:
    """(label, amounts) of the investments and the expenses of each contributor or source."""
    return [(f"{prefix}{c.get('nom') or 'sans nom'}, {label}", c.get(key)) for c in _dicts(items)
            for key, label in (("investissements", "investissements"), ("depenses", "dépenses"))]


def value_note(ref: str, label: str, value: Any, numbers: Any) -> list[str]:
    """A single figure, or a [min, max], that is missing or unreadable."""
    return [f"{ref} : {label} manque{_unreadable(value)} ; reste « À préciser »."] if None in numbers else []


def check(fields: dict) -> list[str]:
    """What does not follow the guide, for the agent to fix or to tell the user (French)."""
    notes = []
    criteres = fields.get("criteres") if isinstance(fields.get("criteres"), dict) else {}
    if not any(re.match(r"^\s*oui\b", str(criteres.get(k) or ""), re.I) for k, _l in CRITERIA):
        notes.append("1.2 : aucun critère d'autorisation n'est à « Oui » ; le projet doit en remplir au moins un.")
    scenarios = _dicts(fields.get("scenarios"))
    if not any("statu quo" in str(s.get("nom") or "").lower() for s in scenarios):
        notes.append("2.2 : le statu quo manque ; il sert de base de comparaison aux autres scénarios.")
    jalons = _dicts(fields.get("jalons"))
    if not 2 <= len(jalons) <= 4:
        notes.append(f"4.1 : {len(jalons)} jalon(s) stratégique(s) ; le guide en demande de deux à quatre.")
    plan = _planning_total(fields)
    rep = _obj(fields.get("repartition"))
    lines = yearly_lines(rep.get("contributeurs"))
    spread = _spread_total(fields)
    months, run, cost = (fields.get(k) for k in ("duree_planification_mois", "duree_execution_mois",
                                                 "budget_execution_k"))
    notes += list_notes(fields, LISTS) + list_notes({"repartition.contributeurs": rep.get("contributeurs")},
                                                    ("repartition.contributeurs",))
    notes += empty_notes(fields, FIELDS)
    notes += value_note("3.1", "la durée de la phase de planification", months, _range(months))
    notes += value_note("3.1", "la durée de la phase d'exécution", run, _range(run))
    notes += value_note("3.2", "le budget de la phase d'exécution", cost, _range(cost))
    notes += number_notes("4.2", fields.get("efforts"), EFFORT_ROWS, EFFORT_COLUMNS)
    notes += number_notes("4.3", fields.get("budget"), (*BUDGET_ROWS, *RESERVE_ROWS), BUDGET_COLUMNS)
    notes += year_notes("4.4", rep, MAX_YEARS, lines)
    if plan is None or spread is None:
        notes.append("4.4 : l'égalité entre la répartition annuelle et le budget (4.3) n'a pas pu être vérifiée : il "
                     "manque des chiffres.")
    elif abs(plan - spread) > 0.05:
        notes.append(f"4.4 : la répartition annuelle totalise {_k(spread)} k$, mais le budget de la phase de "
                     f"planification (4.3) est de {_k(plan)} k$ ; les deux doivent être égaux.")
    return notes


# --- Filling --------------------------------------------------------------------------------------

_TABLE_PARA = re.compile(r"<w:p(?:\s[^>]*?)?(?<!/)>(?:(?!</w:p>).)*?\{\{\s*tableau\.(\w+)\s*\}\}.*?</w:p>", re.S)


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
        # An empty paragraph after each table, so two tables never merge and comments have a place.
        return (build(values) + fd._p(after=0)) if build else m.group(0)

    xml = _TABLE_PARA.sub(table, xml)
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
