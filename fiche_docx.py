"""The fiche d'initiative (form FO-STI-001) as a Microsoft Word document, with the standard library only.

``build_template`` writes ``agents/uqac/templates/fiche-initiative.docx``: a real Word document in the
style of the STI fiche, with ``{{champ}}`` placeholders. It can be opened and restyled in Word; keep each
placeholder alone in its paragraph or table cell.

``read`` reports a fiche the user opened in Word: its text as it is now, the comments with the text
each one points at, and the tracked changes; the agent writes the next version from it.

``fill`` copies the template and replaces the placeholders with the agent's answers:

- a text with line breaks becomes one paragraph per line; a list becomes one bullet (« • ») per item;
- the table row holding ``{{historique.acteur}}`` is repeated for each entry of ``historique`` (columns
  Version, Acteur, Action, Date; a row without a version shows « — »);
- a missing or empty field becomes « À préciser ».

A paragraph that holds a placeholder is rebuilt with the formatting of the run where the placeholder
starts, so a placeholder Word has split over several runs is still found.
"""

from __future__ import annotations

import re
import zipfile
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape as _xml_escape

TEMPLATE = Path(__file__).resolve().parent / "agents" / "uqac" / "templates" / "fiche-initiative.docx"
UNKNOWN = "À préciser"

FIELDS = (
    "date", "numero", "titre", "statut",
    "promotrice_nom", "promotrice_courriel", "promotrice_service",
    "mandataire_nom", "mandataire_courriel", "initiatrice_nom", "initiatrice_courriel",
    "situation_actuelle", "difficultes", "situation_souhaitee", "benefices", "parties_prenantes",
    "cartographie", "actif_informationnel", "obligation_legale",
)
HISTORY_FIELDS = ("version", "acteur", "action", "date")

NAVY, INK, TEXT, PALE, VALUE_INK, GREY = "2C3E6B", "111111", "333333", "EEF2F7", "1A3060", "888888"
ZEBRA, RULE = "F7F9FC", "D5DCE8"
# Each document's accent is its phase's colour on the UQAC Projets page (PHASE_LOOK in desktop/plugin.js).
ACCENT = "6366F1"
UNIVERSITY = "Université du Québec à Chicoutimi"

V_NS = "urn:schemas-microsoft-com:vml"
W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
R_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"


# --- Building the template ------------------------------------------------------------------------

def _rpr(bold: bool = False, color: str = "", size: int = 0, shade: str = "") -> str:
    parts = ["<w:b/>" if bold else "", f'<w:color w:val="{color}"/>' if color else "",
             f'<w:sz w:val="{size}"/><w:szCs w:val="{size}"/>' if size else "",
             f'<w:shd w:val="clear" w:color="auto" w:fill="{shade}"/>' if shade else ""]
    inner = "".join(parts)
    return f"<w:rPr>{inner}</w:rPr>" if inner else ""


def _p(text: str = "", *, style: str = "", bold: bool = False, color: str = "", size: int = 0,
       shade: str = "", para_shade: str = "", after: int | None = None, keep_next: bool = False) -> str:
    ppr = "".join([
        f'<w:pStyle w:val="{style}"/>' if style else "",
        "<w:keepNext/>" if keep_next else "",
        f'<w:shd w:val="clear" w:color="auto" w:fill="{para_shade}"/>' if para_shade else "",
        f'<w:spacing w:before="0" w:after="{after}"/>' if after is not None else "",
    ])
    run = f'<w:r>{_rpr(bold, color, size, shade)}<w:t xml:space="preserve">{escape(french(text))}</w:t></w:r>' if text else ""
    return f"<w:p>{f'<w:pPr>{ppr}</w:pPr>' if ppr else ''}{run}</w:p>"


def band(title: str, subtitle: str, accent: str, height: int, before: int, gap: int) -> str:
    """The colour band at the top of the first page, *height* points high, with an accent line under it, and on it the
    university, the title and *subtitle*. The band is drawn behind the text; each paragraph is shaded too, so the white
    text stays readable in a program that does not draw it. *before*: the space above the title, *gap*:
    under the band, in points."""
    def rect(name: str, top: int, high: int, color: str) -> str:
        return (f'<w:r><w:pict><v:rect id="{name}" style="position:absolute;margin-left:0;margin-top:{top}pt;width:612pt;'
                f'height:{high}pt;z-index:-1;mso-position-horizontal-relative:page;mso-position-vertical-relative:page" '
                f'fillcolor="#{color}" stroked="f"/></w:pict></w:r>')

    def line(text: str, size: int, color: str, above: int, below: int, style: str = "", drawing: str = "") -> str:
        name = f'<w:pStyle w:val="{style}"/>' if style else ""
        return (f'<w:p><w:pPr>{name}<w:shd w:val="clear" w:color="auto" w:fill="{NAVY}"/>'
                f'<w:spacing w:before="{above * 20}" w:after="{below * 20}"/></w:pPr>{drawing}'
                f'<w:r>{_rpr(bool(style), color, size)}<w:t xml:space="preserve">{escape(french(text))}</w:t></w:r></w:p>')

    drawing = rect("bande", 0, height, NAVY) + rect("filet", height, 6, accent)
    return (line(UNIVERSITY, 20, "D5DEF0", 0, 0, drawing=drawing) + line(title, 60 if before > 40 else 44, "FFFFFF", before, 4, "Title")
            + line(subtitle, 28 if before > 40 else 21, "FFFFFF", 0, 0) + _p(after=gap * 20))


PAGE_BREAK = ('<w:p><w:pPr><w:spacing w:before="0" w:after="0" w:line="20" w:lineRule="exact"/></w:pPr>'
              '<w:r><w:br w:type="page"/></w:r></w:p>')

# Word wants a paragraph after a table that ends the document: 1 point high, so it never makes a blank last page.
LAST_P = ('<w:p><w:pPr><w:spacing w:before="0" w:after="0" w:line="20" w:lineRule="exact"/><w:rPr><w:sz w:val="2"/>'
          "</w:rPr></w:pPr></w:p>")


def _cell(content: str, width: int, fill: str = "", side: int | None = None) -> str:
    """A table cell; *side* replaces the left and right margins of the table's style."""
    shd = f'<w:shd w:val="clear" w:color="auto" w:fill="{fill}"/>' if fill else ""
    mar = "" if side is None else (f'<w:tcMar><w:left w:w="{side}" w:type="dxa"/><w:right w:w="{side}" w:type="dxa"/>'
                                   "</w:tcMar>")
    return (f'<w:tc><w:tcPr><w:tcW w:w="{width}" w:type="dxa"/>{shd}{mar}<w:vAlign w:val="center"/></w:tcPr>'
            f"{content}</w:tc>")


def _table(widths: list[int], rows: list[str]) -> str:
    grid = "".join(f'<w:gridCol w:w="{w}"/>' for w in widths)
    return (f'<w:tbl><w:tblPr><w:tblStyle w:val="FicheTable"/><w:tblW w:w="{sum(widths)}" w:type="dxa"/>'
            f'<w:tblLayout w:type="fixed"/><w:tblLook w:val="04A0" w:firstRow="1" w:lastRow="0" '
            f'w:firstColumn="0" w:lastColumn="0" w:noHBand="0" w:noVBand="1"/></w:tblPr>'
            f"<w:tblGrid>{grid}</w:tblGrid>{''.join(rows)}</w:tbl>")


def _row(cells: list[str], header: bool = False) -> str:
    trpr = "<w:trPr><w:tblHeader/><w:cantSplit/></w:trPr>" if header else "<w:trPr><w:cantSplit/></w:trPr>"
    return f"<w:tr>{trpr}{''.join(cells)}</w:tr>"


def _label(text: str) -> str:
    return _p(text, bold=True, color=INK, size=19, after=0)


def _value(placeholder: str, highlighted: bool = False) -> str:
    if highlighted:
        return _p(placeholder, bold=True, color=VALUE_INK, size=20, after=0)
    return _p(placeholder, color=TEXT, size=20, after=0)


def _header_row(titles: list[str], widths: list[int]) -> str:
    # keep_next: the header row stays on the page of the first row below it.
    return _row([_cell(_p(t, bold=True, color="FFFFFF", size=19, after=0, keep_next=True), w, NAVY)
                 for t, w in zip(titles, widths)], header=True)


def _document_xml() -> str:
    two = [3400, 6800]
    three = [3400, 3600, 3200]
    q = [7200, 3000]
    hist = [1200, 2800, 4200, 2000]
    body = [
        band("Fiche d'initiative", "{{date}}", ACCENT, 132, 8, 30),
        _table(two, [
            _row([_cell(_label("Numéro"), two[0], PALE), _cell(_value("{{numero}}"), two[1])]),
            _row([_cell(_label("Titre"), two[0], PALE), _cell(_value("{{titre}}"), two[1])]),
            _row([_cell(_label("Statut du flux de travail"), two[0], PALE),
                  _cell(_value("{{statut}}", True), two[1])]),
        ]),
        _p("Personne promotrice, initiatrice et mandataire", style="Heading1"),
        _table(three, [
            _header_row(["Rôle", "Nom", "Courriel"], three),
            _row([_cell(_label("Personne promotrice (directeur ou directrice de service)"), three[0], PALE),
                  _cell(_value("{{promotrice_nom}}", True), three[1]),
                  _cell(_value("{{promotrice_courriel}}"), three[2])]),
            _row([_cell(_label("Service de la personne promotrice"), three[0], PALE),
                  _cell(_value("{{promotrice_service}}", True), three[1]), _cell(_p(), three[2])]),
            _row([_cell(_label("Personne mandataire"), three[0], PALE),
                  _cell(_value("{{mandataire_nom}}", True), three[1]),
                  _cell(_value("{{mandataire_courriel}}"), three[2])]),
            _row([_cell(_label("Personne initiatrice"), three[0], PALE),
                  _cell(_value("{{initiatrice_nom}}", True), three[1]),
                  _cell(_value("{{initiatrice_courriel}}"), three[2])]),
        ]),
        _p("Description de l'initiative", style="Heading1"),
        _p("Situation actuelle", style="Heading2"),
        _p("{{situation_actuelle}}"),
        _p("Difficultés rencontrées", style="Heading2"),
        _p("{{difficultes}}"),
        _p("Situation souhaitée", style="Heading2"),
        _p("{{situation_souhaitee}}"),
        _p("Êtes-vous en mesure d'identifier des bénéfices, des améliorations, des optimisations ou des gains "
           "suite à la mise en place de votre initiative ?", style="Heading2"),
        _p("{{benefices}}"),
        _p("Partie(s) prenante(s) bénéficiant de cette opportunité", style="Heading2"),
        _p("{{parties_prenantes}}"),
        _p("Questions de qualification", style="Heading1"),
        _table(q, [
            _header_row(["Question", "Réponse"], q),
            _row([_cell(_p("Est-ce qu'une cartographie du processus actuel/ciblé est existante ?", after=0), q[0]),
                  _cell(_value("{{cartographie}}", True), q[1])]),
            _row([_cell(_p("Est-ce que votre initiative est pour le maintien d'un actif informationnel ? "
                           "(renouvellement de licence, serveur, réseautique, maintenance, etc.)", after=0), q[0]),
                  _cell(_value("{{actif_informationnel}}", True), q[1])]),
            _row([_cell(_p("Est-ce que votre initiative est une obligation en vertu d'une loi ou d'une "
                           "réglementation ?", after=0), q[0]),
                  _cell(_value("{{obligation_legale}}", True), q[1])]),
        ]),
        _p("Historique du flux", style="Heading1"),
        _table(hist, [
            _header_row(["Version", "Acteur", "Action", "Date"], hist),
            _row([_cell(_value("{{historique.version}}"), hist[0]), _cell(_value("{{historique.acteur}}"), hist[1]),
                  _cell(_value("{{historique.action}}"), hist[2]), _cell(_value("{{historique.date}}"), hist[3])]),
        ]),
        LAST_P,
    ]
    sect = ('<w:sectPr><w:footerReference w:type="default" r:id="rIdFooter"/>'
            '<w:pgSz w:w="12240" w:h="15840"/>'
            '<w:pgMar w:top="1080" w:right="1008" w:bottom="1080" w:left="1008" w:header="567" w:footer="567" '
            'w:gutter="0"/></w:sectPr>')
    return (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
            f'<w:document xmlns:w="{W_NS}" xmlns:r="{R_NS}" xmlns:v="{V_NS}"><w:body>{"".join(body)}{sect}</w:body></w:document>')


def _styles_xml(accent: str = ACCENT) -> str:
    def heading(sid: str, name: str, size: int, before: int, border: bool, level: int) -> str:
        bdr = (f'<w:pBdr><w:bottom w:val="single" w:sz="12" w:space="4" w:color="{accent}"/></w:pBdr>'
               if border else "")
        return (f'<w:style w:type="paragraph" w:styleId="{sid}"><w:name w:val="{name}"/><w:basedOn w:val="Normal"/>'
                f'<w:next w:val="Normal"/><w:uiPriority w:val="9"/><w:qFormat/>'
                f'<w:pPr><w:keepNext/><w:keepLines/>{bdr}<w:spacing w:before="{before}" w:after="120"/>'
                f'<w:outlineLvl w:val="{level}"/></w:pPr>'
                f'<w:rPr><w:b/><w:color w:val="{INK if level else NAVY}"/><w:sz w:val="{size}"/>'
                f'<w:szCs w:val="{size}"/></w:rPr></w:style>')
    return (
        f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<w:styles xmlns:w="{W_NS}">'
        '<w:docDefaults><w:rPrDefault><w:rPr><w:rFonts w:ascii="Calibri" w:hAnsi="Calibri" w:eastAsia="Calibri" '
        'w:cs="Calibri"/><w:sz w:val="21"/><w:szCs w:val="21"/><w:lang w:val="fr-CA" w:eastAsia="en-US" '
        'w:bidi="ar-SA"/></w:rPr></w:rPrDefault><w:pPrDefault><w:pPr><w:spacing w:after="120" w:line="264" '
        'w:lineRule="auto"/></w:pPr></w:pPrDefault></w:docDefaults>'
        '<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/><w:qFormat/>'
        f'<w:rPr><w:color w:val="{TEXT}"/></w:rPr></w:style>'
        '<w:style w:type="paragraph" w:styleId="Title"><w:name w:val="Title"/><w:basedOn w:val="Normal"/>'
        '<w:next w:val="Normal"/><w:uiPriority w:val="10"/><w:qFormat/><w:pPr><w:spacing w:before="0" '
        f'w:after="60" w:line="240" w:lineRule="auto"/></w:pPr><w:rPr><w:b/><w:color w:val="{NAVY}"/><w:sz w:val="44"/><w:szCs w:val="44"/>'
        '</w:rPr></w:style>'
        + heading("Heading1", "heading 1", 30, 360, True, 0)
        + heading("Heading2", "heading 2", 22, 200, False, 1)
        + '<w:style w:type="paragraph" w:styleId="Footer"><w:name w:val="footer"/><w:basedOn w:val="Normal"/>'
        f'<w:pPr><w:spacing w:after="0"/></w:pPr><w:rPr><w:color w:val="{GREY}"/><w:sz w:val="18"/></w:rPr></w:style>'
        '<w:style w:type="table" w:default="1" w:styleId="TableNormal"><w:name w:val="Normal Table"/>'
        '<w:tblPr><w:tblInd w:w="0" w:type="dxa"/><w:tblCellMar><w:top w:w="0" w:type="dxa"/>'
        '<w:left w:w="108" w:type="dxa"/><w:bottom w:w="0" w:type="dxa"/><w:right w:w="108" w:type="dxa"/>'
        '</w:tblCellMar></w:tblPr></w:style>'
        '<w:style w:type="table" w:styleId="FicheTable"><w:name w:val="Fiche Table"/><w:basedOn w:val="TableNormal"/>'
        '<w:tblPr><w:tblStyleRowBandSize w:val="1"/><w:tblInd w:w="110" w:type="dxa"/><w:tblBorders>'
        + "".join(f'<w:{side} w:val="{kind}" w:sz="{size}" w:space="0" w:color="{color}"/>'
                  for side, kind, size, color in (
                      ("top", "single", 8, NAVY), ("left", "nil", 0, "auto"), ("bottom", "single", 8, NAVY),
                      ("right", "nil", 0, "auto"), ("insideH", "single", 4, RULE), ("insideV", "single", 4, "E8ECF3")))
        + '</w:tblBorders><w:tblCellMar><w:top w:w="80" w:type="dxa"/><w:left w:w="110" w:type="dxa"/>'
        '<w:bottom w:w="80" w:type="dxa"/><w:right w:w="110" w:type="dxa"/></w:tblCellMar></w:tblPr>'
        f'<w:tblStylePr w:type="band2Horz"><w:tcPr><w:shd w:val="clear" w:color="auto" w:fill="{ZEBRA}"/></w:tcPr>'
        '</w:tblStylePr></w:style>'
        '</w:styles>')


def _footer_xml() -> str:
    return (f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n<w:ftr xmlns:w="{W_NS}" xmlns:r="{R_NS}">'
            '<w:p><w:pPr><w:pStyle w:val="Footer"/><w:pBdr><w:top w:val="single" w:sz="6" w:space="6" w:color="D5DCE8"/></w:pBdr><w:tabs><w:tab w:val="right" w:pos="10224"/></w:tabs></w:pPr>'
            '<w:r><w:t>FO-STI-001 · Fiche d\'initiative</w:t></w:r><w:r><w:tab/><w:t xml:space="preserve">Page </w:t></w:r>'
            '<w:r><w:fldChar w:fldCharType="begin"/></w:r><w:r><w:instrText xml:space="preserve"> PAGE </w:instrText>'
            '</w:r><w:r><w:fldChar w:fldCharType="separate"/></w:r><w:r><w:t>1</w:t></w:r>'
            '<w:r><w:fldChar w:fldCharType="end"/></w:r></w:p></w:ftr>')


_PARTS = {
    "[Content_Types].xml": (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/word/document.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
        '<Override PartName="/word/styles.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>'
        '<Override PartName="/word/footer1.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.footer+xml"/>'
        '<Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>'
        '</Types>'),
    "_rels/.rels": (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
        'Target="word/document.xml"/>'
        '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" '
        'Target="docProps/core.xml"/></Relationships>'),
    "word/_rels/document.xml.rels": (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rIdStyles" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" '
        'Target="styles.xml"/>'
        '<Relationship Id="rIdFooter" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/footer" '
        'Target="footer1.xml"/></Relationships>'),
    "docProps/core.xml": (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        '<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
        'xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:title>Fiche d\'initiative (FO-STI-001)</dc:title>'
        '<dc:language>fr-CA</dc:language></cp:coreProperties>'),
}


def build_template(path: Path = TEMPLATE) -> Path:
    """Write the Word template of the fiche d'initiative."""
    path.parent.mkdir(parents=True, exist_ok=True)
    parts = dict(_PARTS, **{"word/document.xml": _document_xml(), "word/styles.xml": _styles_xml(),
                            "word/footer1.xml": _footer_xml()})
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for name in ("[Content_Types].xml", "_rels/.rels", *sorted(set(parts) - {"[Content_Types].xml", "_rels/.rels"})):
            z.writestr(name, parts[name])
    return path


# --- Filling the template -------------------------------------------------------------------------

_PARA = re.compile(r"<w:p(?:\s[^>]*?)?(?<!/)>.*?</w:p>", re.S)
_ROW = re.compile(r"<w:tr(?:\s[^>]*?)?(?<!/)>.*?</w:tr>", re.S)
_TEXT = re.compile(r"<w:t(?:\s[^>]*)?>([^<]*)</w:t>")
_RUN = re.compile(r"<w:r(?:\s[^>]*?)?(?<!/)>.*?</w:r>", re.S)
_PLACEHOLDER = re.compile(r"\{\{\s*([\w.]+)\s*\}\}")


def escape(text: str) -> str:
    """*text* for the XML of a Word file, without the control characters that XML forbids (they come with text
    pasted from a PDF, and Word then refuses to open the file)."""
    return _xml_escape(re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]", "", text))


_BEFORE_SIGN = re.compile(r" (?=(?:[;:!?»%€$]|k\$)(?:[\s).,;]|$))")
_THOUSANDS = re.compile(r"\b(\d{1,3}) (?=\d{3}\b)")


def french(text: str) -> str:
    """*text* with the no-break spaces of French, so that no line starts with « ; », « : », « % » or « $ »."""
    return _THOUSANDS.sub("\\1\u00a0", _BEFORE_SIGN.sub("\u00a0", text)).replace("« ", "«\u00a0")


def _unescape(text: str) -> str:
    return (text.replace("&lt;", "<").replace("&gt;", ">").replace("&quot;", '"')
            .replace("&apos;", "'").replace("&amp;", "&"))


def _lines(value: Any) -> tuple[list[str], bool]:
    """The paragraphs of a value, and whether they are list items."""
    if isinstance(value, (list, tuple)):
        items = [str(v).strip() for v in value if str(v or "").strip()]
        return (items, True) if items else ([UNKNOWN], False)
    text = str(value if value is not None else "").strip()
    return ([line.strip() for line in text.splitlines() if line.strip()] or [UNKNOWN]), False


def _item(line: str, bullets: bool) -> tuple[str, bool]:
    """A line and whether it is a list item: « - x » or « • x » in a text is an item too."""
    item = re.sub(r"^[-*•]\s+", "", line)
    return item, bullets or item != line


def _fill_paragraph(para: str, values: dict[str, Any]) -> str:
    runs = _RUN.findall(para)
    text = _unescape("".join(_TEXT.findall(para)))
    if "{{" not in text:
        return para
    ppr = re.search(r"<w:pPr>.*?</w:pPr>", para, re.S)
    ppr_xml = ppr.group(0) if ppr else ""
    open_tag = re.match(r"<w:p(?:\s[^>]*?)?>", para).group(0)
    # The formatting of the run where the first placeholder starts.
    rpr = ""
    for run in runs:
        if "{" in "".join(_TEXT.findall(run)):
            found = re.search(r"<w:rPr>.*?</w:rPr>", run, re.S)
            rpr = found.group(0) if found else ""
            break
    whole = _PLACEHOLDER.fullmatch(text.strip())
    if whole:
        lines, bullets = _lines(values.get(whole.group(1)))
    else:
        filled = _PLACEHOLDER.sub(lambda m: " ".join(_lines(values.get(m.group(1)))[0]), text)
        lines, bullets = [filled], False
    out = []
    for line in lines:
        p_props = ppr_xml
        line, bullet = _item(line, bullets)
        if bullet:
            indent = '<w:ind w:left="360" w:hanging="240"/>'
            p_props = (p_props.replace("</w:pPr>", indent + "</w:pPr>") if p_props
                       else f"<w:pPr>{indent}</w:pPr>")
            line = f"• {line}"
        out.append(f'{open_tag}{p_props}<w:r>{rpr}<w:t xml:space="preserve">{escape(french(line))}</w:t></w:r></w:p>')
    return "".join(out)


def _history_rows(row: str, entries: Any) -> str:
    if not isinstance(entries, (list, tuple)) or not entries:
        entries = [{}]
    out = []
    for entry in entries:
        entry = entry if isinstance(entry, dict) else {"action": str(entry)}
        values = {f"historique.{k}": entry.get(k) for k in HISTORY_FIELDS}
        values["historique.version"] = entry.get("version") or "—"  # rows from the STI system have no version
        out.append(_PARA.sub(lambda m: _fill_paragraph(m.group(0), values), row))
    return "".join(out)


def fill(fields: dict[str, Any], out: Path, template: Path = TEMPLATE) -> Path:
    """Write *out*: the template with *fields* in place of its placeholders."""
    if not template.is_file():
        build_template(template)
    with zipfile.ZipFile(template) as src:
        parts = {info.filename: src.read(info.filename) for info in src.infolist()}
    xml = parts["word/document.xml"].decode("utf-8")
    xml = _ROW.sub(lambda m: _history_rows(m.group(0), fields.get("historique"))
                   if "historique." in _unescape("".join(_TEXT.findall(m.group(0)))) else m.group(0), xml)
    xml = _PARA.sub(lambda m: _fill_paragraph(m.group(0), fields), xml)
    parts["word/document.xml"] = xml.encode("utf-8")
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_name(out.name + ".tmp")
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
        for name, data in parts.items():
            z.writestr(name, data)
    tmp.replace(out)
    return out



# --- Reading a fiche the user commented in Word ---------------------------------------------------

_TOKEN = re.compile(r"<(/?)w:(delText|t|commentRangeStart|commentRangeEnd|tab|br|pStyle|p|tc|tr|ins|del)\b([^>]*)>")
_HEADINGS = {"Title": "# ", "Heading1": "## ", "Heading2": "### ", "Heading3": "#### ", "Titre": "# ", "Titre1": "## ",
             "Titre2": "### ", "Titre3": "#### "}


def _attr(attrs: str, name: str) -> str:
    found = re.search(rf'\b{name}="([^"]*)"', attrs)
    return _unescape(found.group(1)) if found else ""


def _document_lines(xml: str) -> tuple[list[str], dict[str, tuple[int, str]], list[str]]:
    """The text of the document, line by line (accepted text: insertions kept, deletions left out); for each
    comment id, the line where it starts and the text it is anchored to; and the tracked changes."""
    lines: list[str] = []
    para: list[str] = []
    prefix = ""
    row: list[str] | None = None
    cell: list[str] = []
    open_comments: dict[str, list[str]] = {}
    anchors: dict[str, tuple[int, str]] = {}
    starts: dict[str, int] = {}
    changes: list[str] = []
    change: tuple[str, str, list[str]] | None = None
    pos = 0
    for m in _TOKEN.finditer(xml):
        closing, tag, attrs = m.group(1), m.group(2), m.group(3)
        self_closing = attrs.rstrip().endswith("/")
        if tag in ("t", "delText") and not closing:
            end = xml.find("<", m.end())
            text = _unescape(xml[m.end():end]).replace("\u00a0", " ")  # see french()
            if change is not None:
                change[2].append(text)
            if tag == "t":
                para.append(text)
                for chunks in open_comments.values():
                    chunks.append(text)
        elif tag == "tab" and not closing:
            para.append("\t")
        elif tag == "br" and not closing:
            para.append("\n")
        elif tag == "pStyle":
            prefix = _HEADINGS.get(_attr(attrs, "w:val"), "")
        elif tag == "p" and not closing and not self_closing:
            para, prefix = [], ""
        elif tag == "p" and (closing or self_closing):
            text = "".join(para).strip()
            if row is not None:
                cell.append(text)
            elif text:
                lines.append(prefix + text)
            para = []
        elif tag == "tr":
            if not closing:
                row = []
            else:
                cells = [c for c in (row or [])]
                if any(cells):
                    lines.append("| " + " | ".join(cells) + " |")
                row = None
        elif tag == "tc" and row is not None:
            if not closing:
                cell = []
            else:
                row.append(" / ".join(c for c in cell if c))
        elif tag == "commentRangeStart":
            cid = _attr(attrs, "w:id")
            open_comments[cid] = []
            starts[cid] = len(lines)
        elif tag == "commentRangeEnd":
            cid = _attr(attrs, "w:id")
            anchors[cid] = (starts.get(cid, len(lines)), "".join(open_comments.pop(cid, [])).strip())
        elif tag in ("ins", "del"):
            if not closing and not self_closing:
                change = (tag, _attr(attrs, "w:author"), [])
            elif closing and change is not None:
                kind, author, texts = change
                if "".join(texts).strip():
                    changes.append(f"{'Ajouté' if kind == 'ins' else 'Supprimé'} par {author or '?'} : "
                                   f"« {''.join(texts).strip()} »")
                change = None
    return lines, anchors, changes


def _comments(parts: dict[str, bytes]) -> list[dict[str, str]]:
    xml = parts.get("word/comments.xml", b"").decode("utf-8", "replace")
    extended = parts.get("word/commentsExtended.xml", b"").decode("utf-8", "replace")
    done = {_attr(a, "w15:paraId"): _attr(a, "w15:done") == "1" for a in re.findall(r"<w15:commentEx\b([^>]*)>", extended)}
    parent = {_attr(a, "w15:paraId"): _attr(a, "w15:paraIdParent")
              for a in re.findall(r"<w15:commentEx\b([^>]*)>", extended)}
    out, para_to_id = [], {}
    for m in re.finditer(r"<w:comment\b([^>]*)>(.*?)</w:comment>", xml, re.S):
        attrs, body = m.group(1), m.group(2)
        paras = re.findall(r"<w:p\b([^>]*)>(.*?)</w:p>", body, re.S)
        text = "\n".join("".join(_unescape(t) for t in _TEXT.findall(b)) for _, b in paras).strip()
        last = _attr(paras[-1][0], "w14:paraId") if paras else ""
        cid = _attr(attrs, "w:id")
        para_to_id[last] = cid
        out.append({"id": cid, "author": _attr(attrs, "w:author"), "date": _attr(attrs, "w:date")[:10],
                    "text": text, "resolved": "oui" if done.get(last) else "non", "_para": last})
    for c in out:
        c["reply_to"] = para_to_id.get(parent.get(c.pop("_para"), ""), "")
    return out


def read(path: Path) -> str:
    """A report of the fiche: its text as it is now, the user's comments with what each points at, and the
    tracked changes."""
    with zipfile.ZipFile(path) as src:
        parts = {n: src.read(n) for n in src.namelist() if n.startswith("word/") and n.endswith(".xml")}
    lines, anchors, changes = _document_lines(parts["word/document.xml"].decode("utf-8", "replace"))
    comments = _comments(parts)

    def where(cid: str) -> str:
        index = anchors.get(cid, (len(lines), ""))[0]
        heading = next((l.lstrip("# ") for l in reversed(lines[:index + 1]) if l.startswith("#")), "")
        line = lines[index] if index < len(lines) else ""
        return f"{heading} › {line}" if line and not line.startswith("#") else heading

    out = [f"Fichier : {path}", "", "## Texte actuel du document", "", *lines, "",
           f"## Commentaires ({len(comments)})", ""]
    if not comments:
        out.append("Aucun commentaire.")
    for c in comments:
        anchor = anchors.get(c["id"], (0, ""))[1]
        out += [f"### Commentaire {c['id']}" + (f" (réponse au commentaire {c['reply_to']})" if c["reply_to"] else ""),
                f"- Auteur : {c['author'] or '?'} ({c['date'] or 'date inconnue'})",
                f"- Endroit : {where(c['id'])}",
                f"- Texte visé : « {anchor} »" if anchor else "- Texte visé : (aucun)",
                f"- Résolu : {c['resolved']}",
                f"- Commentaire : {c['text']}", ""]
    out += [f"## Modifications suivies ({len(changes)})", "", *(f"- {c}" for c in changes)]
    if not changes:
        out.append("Aucune.")
    return "\n".join(out)

if __name__ == "__main__":
    print(build_template())
