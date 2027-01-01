"""Generate the phase diagrams of docs/diagrams/hermes command workflow: every step of a phase has its own vertical
band (its tasks, its kanban card, its audio file and what it adds to the phase's SourceBook notebook), on a column
grid, so no task is cut by a band and no file edge crosses a card.

Usage: python scripts/phase-diagrams.py [phase ...]      (no phase: all of them, 1 to 6)
The phases are described in DIAGRAMS at the end; each one is written over its .drawio file."""
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

OUT_DIR = Path(__file__).resolve().parent.parent / "docs" / "diagrams" / "hermes command workflow"

LT, GT = "&lt;", "&gt;"

# --- styles (taken from the existing diagrams) -------------------------------------------------------
S_POOL = "swimlane;html=1;horizontal=0;startSize=30;fontStyle=1;"
S_LANE = "swimlane;html=1;horizontal=0;startSize=30;fontStyle=1;"
S_FOLDER = "swimlane;html=1;horizontal=0;startSize=30;fontStyle=1;whiteSpace=wrap;fontSize=11;fillColor=#f5f5f5;"
S_SB = "swimlane;html=1;horizontal=0;startSize=30;fontStyle=1;whiteSpace=wrap;fontSize=11;fillColor=#d5e8d4;"
S_STORE = ("shape=datastore;html=1;whiteSpace=wrap;labelWidth={w};verticalLabelPosition=top;verticalAlign=bottom;"
           "align=center;labelBackgroundColor=#ffffff;fontSize=10;fillColor=#ffffff;strokeColor=#82b366;")
S_ASSOC_UP = "html=1;endArrow=open;endFill=0;dashed=1;dashPattern=4 3;exitX=0.5;exitY=0;entryX=0.5;entryY=1;"
S_KB = "swimlane;html=1;horizontal=0;startSize=30;fontStyle=1;whiteSpace=wrap;fontSize=11;fillColor=#dae8fc;"
S_TASK = "shape=mxgraph.bpmn.task;whiteSpace=wrap;html=1;rectStyle=rounded;size=10;fontSize=11;taskMarker={m};"
S_GATE = ("shape=mxgraph.bpmn.gateway2;html=1;perimeter=rhombusPerimeter;outlineConnect=0;outline=none;symbol=none;"
          "gwType=exclusive;labelBackgroundColor=#ffffff;fontSize=11;verticalLabelPosition=top;verticalAlign=bottom;"
          "labelPosition=center;align=center;whiteSpace=wrap;")
S_EVENT = ("shape=mxgraph.bpmn.event;html=1;labelBackgroundColor=#ffffff;perimeter=ellipsePerimeter;outlineConnect=0;"
           "aspect=fixed;whiteSpace=wrap;fontSize=11;outline={o};symbol={s};verticalLabelPosition=bottom;verticalAlign=top;align=center;")
S_DATA = ("shape=mxgraph.bpmn.data;html=1;whiteSpace=wrap;labelWidth={w};verticalLabelPosition=bottom;verticalAlign=top;"
          "align=center;labelBackgroundColor=#ffffff;fontSize=10;fillColor=#ffffff;")
S_CARD = ("rounded=1;whiteSpace=wrap;html=1;fontSize=10;arcSize=12;fillColor=#ffffff;strokeColor=#6c8ebf;align=center;"
          "verticalAlign=middle;")
S_NOTE = "shape=note;whiteSpace=wrap;html=1;size=14;fontSize=11;align=left;verticalAlign=top;spacing=6;fillColor=#fff2cc;strokeColor=#d6b656;"
S_FLOW = "edgeStyle=orthogonalEdgeStyle;rounded=0;html=1;labelBackgroundColor=#ffffff;endArrow=block;endFill=1;fontSize=11;"
S_ASSOC = "html=1;endArrow=open;endFill=0;dashed=1;dashPattern=4 3;exitX={x};exitY=1;entryX=0.5;entryY=0;"
S_CHAIN = "edgeStyle=orthogonalEdgeStyle;html=1;endArrow=block;endFill=1;strokeColor=#6c8ebf;"
S_ZONE = ("rounded=0;whiteSpace=wrap;html=1;fillColor={f};fillOpacity=40;strokeColor={s};strokeOpacity=80;dashed=1;"
          "dashPattern=6 4;verticalAlign=top;align=center;fontSize=11;fontStyle=1;fontColor=#1f3a60;spacingTop=4;locked=1;")
S_TITLE = "text;html=1;fontSize=28;fontStyle=1;align=left;verticalAlign=top;"
S_DESC = "text;html=1;whiteSpace=wrap;fontSize=13;align=left;verticalAlign=top;"
S_FRAME = "rounded=0;whiteSpace=wrap;html=1;fillColor=none;strokeColor=#666666;strokeWidth=2;locked=1;movable=0;resizable=0;"
ZONE_COLOURS = (("#dae8fc", "#6c8ebf"), ("#fff2cc", "#d6b656"))
S_VIDEO = "fillColor=#ffe6cc;strokeColor=#d79b00;"
VIDEO_LINK = "../system/7.%20Presentation%20video%20of%20each%20phase.drawio"
ZONE_GREY = ("#f5f5f5", "#999999")

# --- grid ----------------------------------------------------------------------------------------------
COL = 200          # column width
X0 = 60            # first column (pool title 30 + lane title 30)
HEADER = 44        # band titles, above the pool
def lanes(folder, inputs=True, notebooks=False):
    """The lanes of a phase diagram (id, title, height, style), from top to bottom."""
    out = [("user", "Usager", 230, S_LANE), ("sys", "Agent Hermès « uqac »", 250, S_LANE),
           ("root", "./ (racine du projet)", 130, S_FOLDER), ("fi", f"{folder}/", 130, S_FOLDER)]
    if inputs:
        out.append(("inp", f"{folder}/userfileinput/", 130, S_FOLDER))
    out.append(("ref", f"{folder}/userreference/", 130, S_FOLDER))
    if notebooks:
        out.append(("nb", "SourceBook · notebooks du projet et des solutions", 130, S_SB))
    out += [("sb", "SourceBook · notebook de la phase", 110, S_SB), ("kb", "Tableau kanban", 80, S_KB),
            ("audio", f"{folder}/audio/", 120, S_FOLDER)]
    return out


LANES = lanes("1-fiche-initiative")  # set by build_page for each diagram
ROWS = {"top": 0.22, "mid": 0.5, "bottom": 0.78, "under": 0.83}  # element centre, as a share of the lane height
SIZES = {"task": (160, 80), "gate": (50, 50), "event": (40, 40)}


# --- the Phase 1 prototype ------------------------------------------------------------------------------
def T(id, lane, text, marker="abstract", row="mid"):
    return {"id": id, "lane": lane, "kind": "task", "text": text, "marker": marker, "row": row}


def G(id, lane, text, row="mid"):
    return {"id": id, "lane": lane, "kind": "gate", "text": text, "row": row}


def E(id, lane, text, outline="standard", symbol="general", row="mid"):
    return {"id": id, "lane": lane, "kind": "event", "text": text, "outline": outline, "symbol": symbol, "row": row}


def GATE(n, pause="Pause (page 3)"):
    """The step gate at the end of a band, two columns: the agent writes and records the step's summaries
    (step_summary, id gate<n>); the user says, in one question, whether they are right and gives the go (go<n>)."""
    return [[T(f"gate{n}", "sys", "Résumé écrit et résumé audio de l'étape (step_summary), montrés à l'usager", "service")],
            [{"id": f"go{n}", "lane": "user", "kind": "gate", "text": "Résumés justes, on continue ?", "row": "top",
              "below": True, "dx": -30},
             {**E(f"pz{n}", "user", pause, "throwing", "link", row="bottom"), "dx": 55}]]


def GATE_FLOWS(n, back, nxt, above=12):
    return [(f"gate{n}", f"go{n}", ""), (f"go{n}", nxt, "Accepter"),
            (f"go{n}", f"gate{n}", "Corriger le résumé", {"below": 16, "lane": "sys"}),
            (f"go{n}", back, "Revenir sur cette étape", {"above": above, "drop": 16}),
            (f"go{n}", f"pz{n}", "Pause", {"corner": True})]


def FACTS():
    """The facts the phase needs, asked once at its start (uqac_project « facts »)."""
    return [[T("a_facts", "sys", "Les faits nécessaires au document (facts) : noter ceux qu'on sait déjà, demander les "
               "autres une seule fois", "send")],
            [T("u_facts", "user", "Pour chaque fait : sa valeur · Je l'ai · Je ne sais pas · Demander à quelqu'un", "user")]]


def FACTS_DATA(code):
    return ("u_facts", "ref", "d_facts", f"AAAAMMJJ_{code}_Faits.md : un fait inconnu reste « À préciser », jamais redemandé")


def NOTE(id, lane, text):
    return {"id": id, "lane": lane, "kind": "note", "text": text, "row": "mid"}


def REVIEW_STEP(k, what):
    """The independent review of a deliverable, between its writing and the step's gate (id ri<k>)."""
    return [T(f"ri{k}", "sys", f"Relecture indépendante (independent_review) : un sous-agent relit {what} sans le modifier ; "
              "l'agent vérifie, corrige, note le reste", "service")]


def REVIEW_DATA(k):
    return (f"ri{k}", "ref", f"d_ri{k}", "…_Relecture-independante.md : constats et décisions")


def SUMMARY(n):
    """The end of a phase: its written and spoken summary (a_sum), without which the next phase is refused."""
    refused = " ; sans ce résumé, la suite est refusée" if n < 6 else ""
    return T("a_sum", "sys", f"Résumer la phase entière, à l'écrit et à voix haute (phase_summary){refused}", "service",
             row="bottom")


def VIDEO(n):
    """The presentation video of the phase (a_vid), optional; the box opens its own diagram."""
    return {**T("a_vid", "user", f"<b>▶ Vidéo de présentation de la phase {n}</b> (facultative) : vous approuvez le texte, le "
                "plugin la crée en arrière-plan dans video/. La suite ne l'attend pas.", "user"),
            "size": (220, 90), "dx": 30, "style": S_VIDEO, "link": VIDEO_LINK}


SUMMARY_DATA = ("a_sum", "audio", "d_sum", "00-phase-resume.md, 00-phase.mp3 + .txt")
VIDEO_FLOW = ("a_sum", "a_vid", "si vous la voulez", {"video": True})
REVIEW_DESC = (" Avant la décision, un sous-agent relit le document sans le modifier (independent_review) ; une nouvelle version "
               "avec des changements de fond est relue aussi.")
END_DESC = (" À la fin de la phase : son résumé écrit et audio (phase_summary), obligatoire, puis sa vidéo de présentation, "
            "facultative (voir System · 7. Presentation video of each phase).")
COMPARED = " et sa copie de comparaison (changements suivis depuis la version précédente)"


BOARD = (f"Le couloir « Tableau kanban » est le tableau {LT}projet{GT}-1-fiche-initiative : une carte par étape, dans l'ordre. "
         "Une étape finie : sa carte passe à Terminée et la suivante devient l'étape courante ; une question en attente : "
         "« En attente de vous » ; à la reprise, une carte peut être rouverte. Chaque bande verticale est une étape : ses "
         f"tâches, sa carte et, dans le couloir audio, son résumé vocal en français {LT}NN{GT}-{LT}étape{GT}.mp3 et son texte .txt, "
         "écrits avant la porte de l'étape, et écoutés sous chaque étape du « Avancement de la phase » de la page UQAC Projets "
         "(voir System · 6. Spoken summary of each step). " f"À la fin de chaque étape, deux colonnes : l'agent écrit le résumé écrit de l'étape et l'enregistre à voix haute "
         "(step_summary : audio/&lt;NN&gt;-&lt;étape&gt;-resume.md, .mp3 et .txt) et montre le résumé écrit ; l'usager répond à "
         "une seule question : Accepter et continuer · Corriger le résumé · Revenir sur cette étape · Pause. Sa réponse est "
         "enregistrée dans "
         "userreference/…_Questions-Reponses_Passages-etapes.md. " "Une étape d'approbation n'a pas "
         "d'autre porte : la décision de l'usager en tient lieu. Les couloirs gris sont les dossiers du projet "
         "(pointillés : la tâche qui écrit le fichier). Le couloir vert est le notebook SourceBook de la phase, « UQAC · "
         f"{LT}projet{GT} · 1 · Fiche d'initiative » : créé quand la première étape est acceptée, il reçoit après chaque étape "
         "acceptée les documents de la phase (userfileinput/, userreference/ et la dernière fiche Word) ; un fichier déjà lu "
         "et inchangé n'est pas relu. Chaque page web trouvée ou lue est inscrite tout de suite (web_refs, page 3).")

PHASE1_PAGES = [
    {
        "id": "phase1a", "name": "1/4 · Projet, documents et départ",
        "title": "1 · Fiche d'initiative — /uqac newProject (1/4 · Projet, documents et départ)",
        "desc": ("Étape 1, l'initialisation du projet : le projet est créé (nom, dossier, tableau kanban) et ses documents de "
                 "référence copiés ; ils sont revus en entier avant toute question, puis vient le point de départ : une fiche existante, des documents qui décrivent le projet, ou l'idée de l'usager. " + BOARD),
        "zones": [
            {"step": "k1", "head": "Étape 1 · Initialisation du projet", "card": "1. Initialisation du projet",
             "audio": "01-initialisation",
             "sb": "Notebook de la phase créé (son id dans AGENTS.md) ; documents de l'étape ajoutés", "cols": [
                [E("start", "user", "/uqac newProject")],
                [T("a_name", "sys", "Demander le nom du projet, puis le dossier : Parcourir… · Taper le chemin", "send")],
                [T("u_name", "user", "Donner le nom ; choisir le dossier (boîte de dialogue) ou taper son chemin", "user")],
                [T("a_create", "sys", "Créer le dossier (un dossier par phase), l'inscrire dans les projets de Hermes, "
                   "commencer le journal, créer le tableau kanban : 8 cartes enchaînées", "service")],
                [T("a_docs", "sys", "Demander les documents de référence : Parcourir… (fichier), Parcourir… (dossier), "
                   "Coller du texte, Aucun document", "send")],
                [T("u_docs", "user", "Choisir un fichier, un dossier ou coller du texte ; « C'est tout » quand il n'y en a plus", "user")],
                *GATE(1)]},
            {"step": "k3", "head": "Étape 2 · Revue des documents", "card": "2. Revue des documents",
             "audio": "02-revue", "cols": [
                [T("a_review", "sys", "Revoir chaque document en entier (list_references), avant toute question. "
                   "Aucun document : pas de revue", "script")],
                *GATE(2)]},
            {"step": "k4", "head": "Étape 3 · Idée ou fiche de départ", "card": "3. Idée ou fiche de départ",
             "audio": "03-depart", "cols": [
                [G("g_in", "sys", "Les documents ?")],
                [T("u_in", "user", "Décrire son idée en texte libre (ses mots sont gardés)", "user")],
                [T("a_in", "sys", "Reporter la fiche dans le gabarit (numéro et historique gardés), lister ce qui manque. "
                   "Plusieurs fiches : demander laquelle ; fiche approuvée : d'abord l'objet de la nouvelle version")],
                *FACTS(),
                *GATE(3),
                [E("l1_out", "sys", "Suite : page 2, rondes", "throwing", "link")]]},
        ],
        "data": [
            ("a_create", "root", "d_agents", "AGENTS.md (Type : UQAC, phase courante)"),
            ("a_create", "ref", "q1", "AAAAMMJJ_FI_Questions-Reponses_1-Projet.md : nom, dossier, documents, idée ou fiche"),
            ("u_docs", "inp", "d_inputs", f"Documents de référence (copies), {LT}date{GT}_FI_Texte-colle-{LT}n{GT}.md"),
            ("a_review", "ref", "d_revue", "AAAAMMJJ_FI_Revue-documents.md : « Documents revus : n sur n »"),
            FACTS_DATA("FI"),
            ("go1", "ref", "d_gates", "AAAAMMJJ_FI_Questions-Reponses_Passages-etapes.md : chaque passage d'étape, accepté ou non"),
        ],
        "flows": [
            ("start", "a_name", ""), ("a_name", "u_name", ""), ("u_name", "a_create", ""),
            ("a_create", "a_name", "✗ dossier introuvable ou projet déjà là : reposer la question", {"below": 22}),
            ("a_create", "a_docs", ""), ("a_docs", "u_docs", ""),
            ("u_docs", "a_docs", "Encore un document", {"below": 22, "lane": "sys"}),
            ("u_docs", "gate1", "C'est tout · Aucun document"), *GATE_FLOWS(1, "a_docs", "a_review"),
            ("a_review", "gate2", ""), *GATE_FLOWS(2, "a_review", "g_in"),
            ("g_in", "u_in", "Rien sur le projet, ou aucun document"), ("g_in", "a_in", "Une fiche existante"),
            ("g_in", "a_facts", "Des documents qui décrivent le projet", {"below": 22}),
            ("u_in", "a_facts", ""), ("a_in", "a_facts", ""),
            ("a_facts", "u_facts", ""), ("u_facts", "gate3", ""), *GATE_FLOWS(3, "g_in", "l1_out"),
        ],
    },
    {
        "id": "phase1b", "name": "2/4 · Rondes par thème",
        "title": "1 · Fiche d'initiative — /uqac newProject (2/4 · Rondes de découverte, thème par thème)",
        "desc": ("Les rondes de découverte (skill grill-me), un thème par étape : un formulaire clarify par thème, au plus 5 "
                 "questions, la recommandation de l'agent en premier choix ; jamais de question de confirmation ; « vas-y » : "
                 "l'agent adopte ses recommandations. Les rondes s'enchaînent sans demander s'il en faut une autre ; une ronde "
                 "peut toucher plusieurs thèmes. Un thème 2-Personnes ou 4-Qualification que la fiche existante règle déjà n'a "
                 "pas de question : sa carte est terminée « repris de la fiche ». Le thème 3-Besoin a toujours au moins deux "
                 "rondes. " + BOARD),
        "zones": [
            {"step": "k5", "head": "Étape 4 · Personnes", "card": "4. Personnes", "audio": "04-personnes", "cols": [
                [E("l2_in", "sys", "Depuis la page 1", "catching", "link")],
                [G("g5", "sys", "Déjà dans la fiche ?")],
                [T("r5", "sys", "Ronde du thème 2-Personnes : promotrice, mandataire, initiatrice", "send")],
                [T("u5", "user", "Répondre aux questions de la ronde", "user")],
                [G("c5", "sys", "Personnes établies ?")],
                *GATE(4)]},
            {"step": "k6", "head": "Étape 5 · Besoin", "card": "5. Besoin", "audio": "05-besoin", "cols": [
                [T("r6", "sys", "Ronde du thème 3-Besoin : situations, difficultés, bénéfices, parties prenantes, ampleur "
                   "(au moins 2 rondes)", "send")],
                [T("u6", "user", "Répondre aux questions de la ronde", "user")],
                [G("c6", "sys", "Besoin bien compris ?")],
                *GATE(5)]},
            {"step": "k7", "head": "Étape 6 · Qualification", "card": "6. Qualification", "audio": "06-qualification", "cols": [
                [G("g7", "sys", "Déjà dans la fiche ?")],
                [T("r7", "sys", "Ronde du thème 4-Qualification : cartographie, actif informationnel, obligation légale", "send")],
                [T("u7", "user", "Répondre aux questions de la ronde", "user")],
                [G("c7", "sys", "Qualification établie ?")],
                *GATE(6),
                [E("l2_out", "sys", "Suite : page 3, rédaction", "throwing", "link")]]},
        ],
        "data": [
            ("u5", "ref", "q2", "…_FI_Questions-Reponses_2-Personnes.md : promotrice, mandataire, initiatrice"),
            ("u6", "ref", "q3", "…_FI_Questions-Reponses_3-Besoin.md : situations, difficultés, bénéfices, parties prenantes"),
            ("u7", "ref", "q4", "…_FI_Questions-Reponses_4-Qualification.md : cartographie, actif, obligation légale"),
        ],
        "flows": [
            ("l2_in", "g5", ""), ("g5", "r5", "Non"), ("g5", "gate4", "Oui : repris de la fiche", {"below": 12}),
            ("r5", "u5", ""), ("u5", "c5", ""), ("c5", "r5", "Non : ronde suivante", {"below": 40}),
            ("c5", "gate4", "Oui"), *GATE_FLOWS(4, "r5", "r6"),
            ("r6", "u6", ""), ("u6", "c6", ""), ("c6", "r6", "Non : ronde suivante", {"below": 40}),
            ("c6", "gate5", "Oui"), *GATE_FLOWS(5, "r6", "g7"),
            ("g7", "r7", "Non"), ("g7", "gate6", "Oui : repris de la fiche", {"below": 12}),
            ("r7", "u7", ""), ("u7", "c7", ""), ("c7", "r7", "Non : ronde suivante", {"below": 40}),
            ("c7", "gate6", "Oui"), *GATE_FLOWS(6, "r7", "l2_out"),
        ],
    },
    {
        "id": "phase1c", "name": "3/4 · Rédaction, pause et reprise",
        "title": "1 · Fiche d'initiative — /uqac newProject (3/4 · Rédaction, pause et reprise)",
        "desc": ("La fiche en <b>Word</b>, à partir des documents revus et des réponses. À droite, en gris : la pause, la "
                 "reprise, les demandes faites dans la page UQAC Projets et l'inscription des pages web, possibles à tout moment de la phase (pas une étape : pas de carte ni de résumé vocal), et où mène "
                 "« Pause » à chaque porte d'étape. " + BOARD + REVIEW_DESC),
        "zones": [
            {"step": "k8", "head": "Étape 7 · Rédaction V1 (Word)", "card": "7. Rédaction V1 (Word)", "audio": "07-redaction",
             "cols": [
                [E("l3_in", "sys", "Depuis la page 2", "catching", "link")],
                [T("s3", "sys", f"Rédiger la fiche en Word (write_fiche) : gabarit FO-STI-001, nouvelle version V{LT}n{GT}, "
                   "historique avec sa colonne Version", "script")],
                REVIEW_STEP(7, "la fiche"),
                *GATE(7),
                [E("l3_out", "sys", "Suite : page 4, relecture", "throwing", "link")]]},
            {"step": None, "head": "À tout moment : pause, reprise et demandes de la page", "cols": [
                [E("p_ev", "user", "Pause"),
                 T("p_save", "sys", "Enregistrer où on en est (save_state) : « ## Reprise » d'AGENTS.md, carte courante en "
                   "attente. Aussi après chaque ronde", "service")],
                [E("r_ev", "user", "/uqac resume"),
                 T("r_res", "sys", "Lister les projets, lire l'état ; proposer « Reprendre à l'étape courante » ou une étape "
                   "précédente (carte rouverte, les suivantes repassent à faire)", "service")],
                [T("u_req", "user", "Page UQAC Projets : envoyer des valeurs « À préciser », des corrections ou "
                   "l'approbation d'un document", "user")],
                [T("r_req", "sys", "À la reprise, faire d'abord ces demandes, dans l'ordre ; clore chacune "
                   "(page_request_done). Document changé depuis : redemander l'approbation", "service")],
                [T("w_ref", "sys", "Une page web trouvée ou lue : l'inscrire tout de suite (web_refs) ; "
                   "une adresse déjà inscrite est sautée", "service")],
                [NOTE("p_note", "sys", "« pause » tapé, ou formulaire fermé puis « Pause : on continue plus tard ». La reprise "
                      "continue à l'étape choisie, sans reposer une question déjà répondue.")]]},
        ],
        "data": [
            ("s3", "fi", "d_fiche", f"FI_AAAAMMJJ_Titre_V{LT}n{GT}.docx (Word)"),
            REVIEW_DATA(7),
            ("u_req", "ref", "d_req", f"AAAAMMJJ_FI_Demande-page_{LT}n{GT}.md : la demande et la version du document lue"),
            ("w_ref", "ref", "d_web", "AAAAMMJJ_FI_References-web.md : - [titre](url) — note"),
            ("w_ref", "sb", "sb_web", "La page web, ajoutée au notebook de la phase"),
            ("p_save", "root", "d_reprise", "AGENTS.md : « ## Reprise » (où on en est, questions en attente, prochaine action)"),
        ],
        "flows": [("l3_in", "s3", ""), ("s3", "ri7", ""), ("ri7", "gate7", ""), *GATE_FLOWS(7, "s3", "l3_out"), ("p_ev", "p_save", ""), ("r_ev", "r_res", ""), ("u_req", "r_req", "/uqac resume")],
    },
    {
        "id": "phase1d", "name": "4/4 · Relecture et décision",
        "title": "1 · Fiche d'initiative — /uqac newProject (4/4 · Relecture et décision)",
        "desc": ("La relecture de la fiche et la décision de l'usager. <b>Approuver</b> passe à la phase 2, <b>Modifier selon "
                 "mes commentaires dans Word</b> fait valider chaque commentaire puis écrit la version suivante (deux cartes "
                 f"ajoutées : Révision et Relecture V{LT}n+1{GT}, chacune avec son résumé vocal), <b>Rejeter</b> met le projet "
                 "en pause. " + BOARD + END_DESC),
        "zones": [
            {"step": "k9", "head": "Étape 8 · Relecture et approbation V1", "card": "8. Relecture et approbation V1",
             "audio": "08-approbation", "cols": [
                [E("l4_in", "sys", "Depuis la page 3", "catching", "link")],
                [T("a_show", "sys", "Montrer le lien et le dossier de la fiche, puis demander la décision", "send")],
                [T("s4", "user", "Relire et décider : Approuver · Modifier selon mes commentaires dans Word · Rejeter · "
                   "Ouvrir la fiche dans Word", "user", row="top"),
                 T("u_word", "user", "Ajouter ses commentaires dans Word, enregistrer", "user", row="bottom")],
                [G("g_dec", "user", "Décision ?", row="top"),
                 T("a_open", "sys", "Ouvrir la fiche dans Word et afficher le guide : commenter avec Révision → Nouveau "
                   "commentaire", "service")],
                [T("a_read", "sys", "Lire les commentaires (read_fiche) et valider chacun : Intégrer · Intégrer avec ajustement "
                   "· À clarifier · Ne pas intégrer ; les montrer dans un tableau", "script")],
                [T("u_clar", "user", "Décider chaque commentaire qui n'est pas « Intégrer » : la proposition · tel que demandé "
                   "· ne pas intégrer · à préciser", "user")]]},
            {"step": "k10", "head": f"Révision V{LT}n+1{GT} (carte ajoutée)", "card": f"Révision V{LT}n+1{GT} (ajoutée)",
             "audio": f"{LT}NN{GT}-revision-v{LT}n+1{GT}", "cols": [
                [T("a_rev", "sys", f"Ajouter les cartes « Révision V{LT}n+1{GT} » et « Relecture V{LT}n+1{GT} », écrire la "
                   f"version V{LT}n+1{GT}", "script")],
                *GATE(9)]},
            {"step": "k11", "head": f"Relecture V{LT}n+1{GT} (carte ajoutée)", "card": f"Relecture V{LT}n+1{GT} (ajoutée)",
             "audio": f"{LT}NN{GT}-approbation-v{LT}n+1{GT}", "cols": [
                [T("a_rel", "sys", f"Montrer la version V{LT}n+1{GT}{COMPARED} et redemander la décision, comme à l'étape 8", "send")]]},
            {"step": None, "head": "Fin de la phase", "cols": [
                [T("a_rej", "sys", "Proposer d'enregistrer la décision et sa raison dans Memory Wiki", "send", row="top"),
                 SUMMARY(1)],
                [E("stop", "sys", "Projet en pause", "end", "terminate", row="top"), VIDEO(1),
                 T("a_next", "sys", "Passer à la phase 2 : AGENTS.md, tableau kanban et notebook SourceBook de la phase 2", "service", row="bottom")],
                [T("a_suite", "sys", "Proposer la suite : Lancer le dossier d'opportunité · Pas maintenant ; en option : "
                   "Memory Wiki", "send", row="bottom")],
                [E("ok", "sys", "Vers : Dossier d'opportunité", "end", "general", row="bottom")]]},
        ],
        "data": [
            ("a_read", "ref", "q5", "…_FI_Questions-Reponses_5-Approbation.md : décisions, commentaires Word et leur validation"),
            ("a_rev", "fi", "d_fiche2", f"FI_AAAAMMJJ_Titre_V{LT}n+1{GT}.docx ; la version commentée reste telle quelle"),
            ("a_next", "root", "d_phase", "AGENTS.md : phase courante → 2 · Dossier d'opportunité ; Notebook SourceBook phase 2"),
            SUMMARY_DATA,
        ],
        "flows": [
            ("l4_in", "a_show", ""), ("a_show", "s4", ""), ("s4", "g_dec", ""),
            ("g_dec", "a_open", "Ouvrir dans Word"), ("a_open", "u_word", ""), ("u_word", "s4", ""),
            ("g_dec", "a_read", "Modifier"),
            ("a_read", "u_clar", "Un verdict autre que « Intégrer »"), ("a_read", "a_rev", "Tous « Intégrer »"),
            ("u_clar", "a_rev", ""), ("a_rev", "gate9", ""), *GATE_FLOWS(9, "a_rev", "a_rel", above=22),
            ("a_rel", "a_show", "Nouvelle relecture", {"below": 14}),
            ("g_dec", "a_rej", "Rejeter", {"above": 14, "drop": 34}), ("a_rej", "stop", ""),
            ("g_dec", "a_sum", "Approuver", {"above": 6, "drop": 18}), VIDEO_FLOW, ("a_sum", "a_next", ""), ("a_next", "a_suite", ""), ("a_suite", "ok", ""),
        ],
    },
]


# --- builder ------------------------------------------------------------------------------------------
def cell(root, **attrs):
    geom = attrs.pop("geom", None)
    points = attrs.pop("points", None)
    c = ET.SubElement(root, "mxCell", {k: str(v) for k, v in attrs.items()})
    if geom is not None:
        g = ET.SubElement(c, "mxGeometry", {**{k: str(int(v)) for k, v in geom.items()}, "as": "geometry"})
    else:
        g = ET.SubElement(c, "mxGeometry", {"relative": "1", "as": "geometry"})
    if points:
        arr = ET.SubElement(g, "Array", {"as": "points"})
        for x, y in points:
            ET.SubElement(arr, "mxPoint", {"x": str(int(x)), "y": str(int(y))})
    return c


def build_page(spec, page_lanes, pool_title):
    global LANES
    LANES = page_lanes
    lane_y, y = {}, 0
    for lid, _t, hgt, _s in LANES:
        lane_y[lid] = (y, hgt)
        y += hgt
    pool_h = y
    ncols = sum(len(z["cols"]) for z in spec["zones"])
    width = X0 + ncols * COL + 20
    diagram = ET.Element("diagram", {"id": spec["id"], "name": spec["name"]})
    model = ET.SubElement(diagram, "mxGraphModel", {"dx": "1600", "dy": "900", "grid": "1", "gridSize": "10", "guides": "1",
                                                    "tooltips": "1", "connect": "1", "arrows": "1", "fold": "1", "page": "0",
                                                    "pageScale": "1", "pageWidth": "1700", "pageHeight": "1100", "math": "0",
                                                    "shadow": "0"})
    root = ET.SubElement(model, "root")
    ET.SubElement(root, "mxCell", {"id": "0"})
    ET.SubElement(root, "mxCell", {"id": "1", "parent": "0"})
    top = -HEADER - 160
    cell(root, id="page_frame", value="", style=S_FRAME, vertex=1, parent=1,
         geom={"x": -40, "y": top - 30, "width": width + 80, "height": pool_h - top + 70})
    cell(root, id="title", value=spec["title"], style=S_TITLE, vertex=1, parent=1, geom={"x": 0, "y": top, "width": 1800, "height": 46})
    cell(root, id="desc", value=spec["desc"], style=S_DESC, vertex=1, parent=1,
         geom={"x": 0, "y": top + 50, "width": max(1600, width - 40), "height": 100})

    # bands (behind everything), then the pool and its lanes
    pos, col = {}, 0
    zone_cells = []
    for zi, z in enumerate(spec["zones"]):
        x0 = X0 + col * COL
        w = len(z["cols"]) * COL
        fill, stroke = ZONE_GREY if z["step"] is None else ZONE_COLOURS[zi % 2]
        zone_cells.append(dict(id=f"zone_{z['step'] or zi}", value=z["head"], style=S_ZONE.format(f=fill, s=stroke),
                               vertex=1, parent=1, geom={"x": x0, "y": -HEADER, "width": w, "height": pool_h + HEADER}))
        for ci, column in enumerate(z["cols"]):
            for el in column:
                pos[el["id"]] = (col + ci, el)
        z["_x"], z["_w"] = x0, w
        col += len(z["cols"])
    for zc in zone_cells:
        cell(root, **zc)
    cell(root, id="pool", value=pool_title, style=S_POOL, vertex=1, parent=1,
         geom={"x": 0, "y": 0, "width": width, "height": pool_h})
    for lid, title, hgt, style in LANES:
        cell(root, id=f"lane_{lid}", value=title, style=style, vertex=1, parent="pool",
             geom={"x": 30, "y": lane_y[lid][0], "width": width - 30, "height": hgt})

    box = {}  # absolute boxes, for edges
    for eid, (c, el) in pos.items():
        ly, lh = lane_y[el["lane"]]
        if el["kind"] == "note":
            w, h = el.get("size", (COL - 20, 120))
        else:
            w, h = el.get("size", SIZES[el["kind"]])
        cx = X0 + c * COL + COL / 2 + el.get("dx", 0)
        cy = ly + lh * ROWS[el["row"]]
        x, y = cx - w / 2, cy - h / 2
        if el["kind"] == "task" and el["row"] != "mid":
            h = 70
            y = cy - h / 2
        box[eid] = (x, y, w, h)
        style = {"task": lambda: S_TASK.format(m=el["marker"]),
                 "gate": lambda: S_GATE.replace("verticalLabelPosition=top;verticalAlign=bottom;",
                                                "verticalLabelPosition=bottom;verticalAlign=top;") if el.get("below") else S_GATE,
                 "event": lambda: S_EVENT.format(o=el["outline"], s=el["symbol"]), "note": lambda: S_NOTE}[el["kind"]]()
        geom = {"x": x - 30, "y": y - ly, "width": w, "height": h}
        if "link" in el:  # a box that opens another diagram: draw.io keeps its id and text on the UserObject
            linked = ET.SubElement(root, "UserObject", {"id": eid, "label": el["text"], "link": el["link"]})
            cell(linked, style=style + el.get("style", ""), vertex=1, parent=f"lane_{el['lane']}", geom=geom)
        else:
            cell(root, id=eid, value=el["text"], style=style, vertex=1, parent=f"lane_{el['lane']}", geom=geom)

    # files: under the task that writes them; two files of one task get two slots
    per_task = {}
    for src, lane, did, text in spec["data"]:
        per_task.setdefault(src, []).append((lane, did, text))
    for src, files in per_task.items():
        x, y, w, h = box[src]
        files.sort(key=lambda f: [l[0] for l in LANES].index(f[0]))
        n = len(files)
        for i, (lane, did, text) in enumerate(files):
            slot = (i + 1) / (n + 1)
            cx = x + w * slot
            ly, lh = lane_y[lane]
            cell(root, id=did, value=text, style=S_DATA.format(w=150 if n == 1 else 100), vertex=1, parent=f"lane_{lane}",
                 geom={"x": cx - 18 - 30, "y": 12, "width": 36, "height": 46})
            cell(root, id=f"da_{src}_{did}", value="", style=S_ASSOC.format(x=round(slot, 3)), edge=1, parent=1,
                 source=src, target=did)

    # cards and their audio files
    prev = None
    for z in spec["zones"]:
        if z["step"] is None:
            continue
        ky, kh = lane_y["kb"]
        cw = min(z["_w"] - 30, 170)
        cx = z["_x"] + z["_w"] / 2
        cell(root, id=z["step"], value=z["card"], style=S_CARD, vertex=1, parent="lane_kb",
             geom={"x": cx - cw / 2 - 30, "y": (kh - 40) / 2, "width": cw, "height": 40})
        ay, ah = lane_y["audio"]
        cell(root, id=f"au_{z['step']}", value=f"{z['audio']}.mp3<br>+ .txt", style=S_DATA.format(w=z["_w"] - 30),
             vertex=1, parent="lane_audio", geom={"x": cx - 18 - 30, "y": 12, "width": 36, "height": 46})
        cell(root, id=f"da_{z['step']}_au", value="", style=S_ASSOC.format(x=0.5), edge=1, parent=1,
             source=z["step"], target=f"au_{z['step']}")
        sy, sh = lane_y["sb"]
        cell(root, id=f"sb_{z['step']}", value=z.get("sb", "Documents de l'étape ajoutés au notebook"),
             style=S_STORE.format(w=z["_w"] - 30), vertex=1, parent="lane_sb",
             geom={"x": cx - 20 - 30, "y": sh - 40 - 8, "width": 40, "height": 40})
        cell(root, id=f"da_{z['step']}_sb", value="", style=S_ASSOC_UP, edge=1, parent=1,
             source=z["step"], target=f"sb_{z['step']}")
        if prev:
            cell(root, id=f"c_{prev}_{z['step']}", value="", style=S_CHAIN, edge=1, parent=1, source=prev, target=z["step"])
        prev = z["step"]

    # sequence flows
    for i, f in enumerate(spec["flows"]):
        src, dst, label = f[:3]
        opt = f[3] if len(f) > 3 else {}
        sx, sy, sw, sh = box[src]
        tx, ty, tw, th = box[dst]
        style, points = S_FLOW, None
        if "below" in opt:  # along the bottom of a lane, under everything in it
            lane = opt.get("lane") or max((pos[src][1]["lane"], pos[dst][1]["lane"]), key=lambda l: lane_y[l][0])
            ly, lh = lane_y[lane]
            yb = ly + lh - opt["below"]
            points = [(sx + sw / 2, yb), (tx + tw / 2, yb)]
            style += "exitX=0.5;exitY=1;entryX=0.5;entryY=1;"
        elif "corner" in opt:  # from the gateway's lower right side, down, then into the left of the target
            points = [(sx + sw * 0.75, ty + th / 2)]
            style += "exitX=0.75;exitY=0.75;exitPerimeter=0;entryX=0;entryY=0.5;"
        elif "above" in opt:  # along the top of the user lane, then down beside the target
            ly, _ = lane_y["user"]
            ya = ly + opt["above"]
            xd = tx - opt["drop"]
            points = [(sx + sw / 2, ya), (xd, ya), (xd, ty + th / 2)]
            style += "exitX=0.5;exitY=0;entryX=0;entryY=0.5;"
        elif "video" in opt:  # optional: up between two columns, its label clear of the other arrows
            xv = tx - 15
            points = [(xv, sy + sh / 4), (xv, ty + th / 2)]
            style += "dashed=1;strokeColor=#d79b00;exitX=1;exitY=0.25;entryX=0;entryY=0.5;"
        edge = cell(root, id=f"f{i}_{src}_{dst}", value=label, style=style, edge=1, parent=1, source=src, target=dst, points=points)
        if "video" in opt:
            edge.find("mxGeometry").set("x", "0.45")
    return diagram




# --- phases 2 to 6 ----------------------------------------------------------------------------------------
PAGE = ("L'usager peut aussi compléter, corriger et approuver le document dans la page UQAC Projets : l'agent fait d'abord "
        "ces demandes à la reprise. ")
P2 = "Pause : note de reprise (save_state) ; /uqac resume"


def board(n, name, folder, code, approval):
    return (f"Le couloir « Tableau kanban » est le tableau {LT}projet{GT}-{folder} : une carte par étape, dans l'ordre. "
            "Une étape finie : sa carte passe à Terminée et la suivante devient l'étape courante ; une question en attente : "
            "« En attente de vous ». Chaque bande verticale est une étape : ses tâches, sa carte et, dans le couloir audio, son "
            f"résumé vocal en français {LT}NN{GT}-{LT}étape{GT}.mp3 et son texte .txt, écrits avant la porte de l'étape, et "
            "écoutés sous chaque étape du « Avancement de la phase » de la page UQAC Projets (voir System · 6. Spoken summary of "
            "each step). " f"À la fin de chaque étape, deux colonnes : l'agent écrit le résumé écrit de l'étape et l'enregistre à voix haute "
         "(step_summary : audio/&lt;NN&gt;-&lt;étape&gt;-resume.md, .mp3 et .txt) et montre le résumé écrit ; l'usager répond à "
         "une seule question : Accepter et continuer · Corriger le résumé · Revenir sur cette étape · Pause. Sa réponse est "
         "enregistrée dans "
         "userreference/…_Questions-Reponses_Passages-etapes.md. " "La pause se reprend avec /uqac resume. " + approval + " Les couloirs gris sont "
            "les dossiers du projet (pointillés : la tâche qui écrit le fichier). Le couloir vert « notebook de la phase » est "
            f"le notebook SourceBook « UQAC · {LT}projet{GT} · {n} · {name} » : créé au départ de la phase (start_phase), il "
            "reçoit après chaque étape acceptée les documents de la phase (userfileinput/, userreference/ et la dernière "
            "version du livrable) ; un fichier déjà lu et inchangé n'est pas relu. Chaque page web trouvée ou lue est "
            f"inscrite tout de suite (web_refs) dans userreference/AAAAMMJJ_{code}_References-web.md et ajoutée à ce notebook.")


APPROVAL_NOTE = "L'étape d'approbation n'a pas d'autre porte : la décision de l'usager en tient lieu."


def START(n, came_from):
    """The first columns of a phase: where it comes from, then start_phase."""
    return [[E("start", "sys", f"Depuis : {came_from}", "catching", "link")],
            [T("s0", "sys", f"Démarrer la phase (start_phase {n}) : AGENTS.md, tableau kanban, notebook de la phase",
               "service")]]


def START_DATA(n, phase_name):
    return [("s0", "root", "d_start", f"AGENTS.md : Phase courante : {n} · {phase_name} ; Notebook SourceBook phase {n}")]


def ROUNDS(n, k, theme, check, code, files):
    """A step of question rounds: the agent asks, the user answers, again until the theme is settled, then the gate."""
    cols = [[T(f"r{k}", "sys", f"Ronde : {theme}", "send")], [T(f"u{k}", "user", "Répondre aux questions de la ronde", "user")],
            [G(f"c{k}", "sys", check)], *GATE(n, P2)]
    flows = [(f"r{k}", f"u{k}", ""), (f"u{k}", f"c{k}", ""), (f"c{k}", f"r{k}", "Non : ronde suivante", {"below": 40}),
             (f"c{k}", f"gate{n}", "Oui")]
    data = [(f"u{k}", "ref", f"q{k}", f"…_{code}_Questions-Reponses_{files}.md")]
    return cols, flows, data


def APPROVAL(doc, read, write, code, theme, nxt):
    """The approval step of a Word deliverable (phases 2 and 3), the two steps a revision adds, and the end of the
    phase. The decision is the approval's gate; the revision has the gate of every step."""
    new = f"V{LT}n+1{GT}"
    cols = [
        [T("a_show", "sys", f"Montrer le lien et le dossier du {doc}, puis demander la décision", "send")],
        [T("s_dec", "user", f"Relire et décider : Approuver · Modifier selon mes commentaires dans Word · Rejeter · "
           "Ouvrir le dossier dans Word", "user", row="top"),
         T("u_word", "user", "Ajouter ses commentaires dans Word, enregistrer", "user", row="bottom")],
        [G("g_dec", "user", "Décision ?", row="top"),
         T("a_open", "sys", "Ouvrir le document dans Word (open_file) et afficher le guide des commentaires", "service")],
        [T("a_read", "sys", f"Lire les commentaires ({read}) et valider chacun : Intégrer · Intégrer avec ajustement · "
           "À clarifier · Ne pas intégrer", "script")],
        [T("u_clar", "user", "Décider chaque commentaire qui n'est pas « Intégrer »", "user")]]
    revision = [
        zone("krev", f"Révision {new} (carte ajoutée)", f"Révision {new} (ajoutée)", f"{LT}NN{GT}-revision-v{LT}n+1{GT}", [
            [T("a_rev", "sys", f"Ajouter les cartes « Révision {new} » et « Relecture {new} », écrire la version {new} "
               f"({write})", "script")],
            *GATE(9, P2)]),
        zone("krel", f"Relecture {new} (carte ajoutée)", f"Relecture {new} (ajoutée)",
             f"{LT}NN{GT}-approbation-v{LT}n+1{GT}", [
            [T("a_rel", "sys", f"Montrer la version {new}{COMPARED} et redemander la décision", "send")]])]
    end = [
        [T("a_rej", "sys", "Proposer d'enregistrer la décision et sa raison dans Memory Wiki", "send", row="top"),
         SUMMARY(nxt[0] - 1)],
        [E("stop", "sys", "Projet en pause", "end", "terminate", row="top"), VIDEO(nxt[0] - 1),
         T("a_next", "sys", f"Le {doc} approuvé rejoint le notebook du projet (create_sourcebook) ; passer à la phase "
           f"{nxt[0]} (start_phase {nxt[0]})", "service", row="bottom")],
        [T("a_suite", "sys", f"Proposer la suite : {nxt[2]} · Pas maintenant ; en option : Memory Wiki", "send", row="bottom")],
        [E("ok", "sys", f"Vers : {nxt[1]}", "end", "general", row="bottom")]]
    flows = [("a_show", "s_dec", ""), ("s_dec", "g_dec", ""),
             ("g_dec", "a_open", "Ouvrir dans Word"), ("a_open", "u_word", ""), ("u_word", "s_dec", ""),
             ("g_dec", "a_read", "Modifier"),
             ("a_read", "u_clar", "Un verdict autre que « Intégrer »"), ("a_read", "a_rev", "Tous « Intégrer »"),
             ("u_clar", "a_rev", ""), ("a_rev", "gate9", ""), *GATE_FLOWS(9, "a_rev", "a_rel", above=22),
             ("a_rel", "a_show", "Nouvelle relecture", {"below": 14}),
             ("g_dec", "a_rej", "Rejeter", {"above": 14, "drop": 34}), ("a_rej", "stop", ""),
             ("g_dec", "a_sum", "Approuver", {"above": 6, "drop": 18}), VIDEO_FLOW, ("a_sum", "a_next", ""), ("a_next", "a_suite", ""), ("a_suite", "ok", "")]
    data = [("a_read", "ref", "q_app", f"…_{code}_Questions-Reponses_{theme}.md : décision, commentaires Word et leur validation"),
            ("a_rev", "fi", "d_rev", f"{code}_AAAAMMJJ_Titre_V{LT}n+1{GT}.docx ; la version commentée reste telle quelle"),
            ("a_next", "root", "d_next", f"AGENTS.md : phase courante → {nxt[0]} · {nxt[1]}"),
            SUMMARY_DATA]
    return cols, end, flows, data, revision


def SIMPLE_APPROVAL(phase, task, redo, nxt_task, nxt_end, nxt_data):
    """The approval step of phases 4 and 6: Approuver, Modifier (back to the writing) or Rejeter."""
    cols = [[T("s_dec", "user", task, "user", row="top")], [G("g_dec", "user", "Décision ?", row="top")]]
    end = [[T("a_rej", "sys", "Proposer d'enregistrer la décision et sa raison dans Memory Wiki", "send", row="top"),
            SUMMARY(phase)],
           [E("stop", "sys", "Projet en pause", "end", "terminate", row="top"), VIDEO(phase), nxt_task], [nxt_end]]
    flows = [("s_dec", "g_dec", ""), ("g_dec", redo, "Modifier : retour à la rédaction", {"below": 16, "lane": "sys"}),
             ("g_dec", "a_rej", "Rejeter", {"above": 14, "drop": 34}), ("a_rej", "stop", ""),
             ("g_dec", "a_sum", "Approuver", {"above": 6, "drop": 18}), VIDEO_FLOW,
             ("a_sum", nxt_task["id"], ""), (nxt_task["id"], nxt_end["id"], "")]
    return cols, end, flows, [nxt_data, SUMMARY_DATA]


def zone(step, head, card, audio, cols, sb=None):
    z = {"step": step, "head": head, "card": card, "audio": audio, "cols": cols}
    if sb:
        z["sb"] = sb
    return z


SB_WEB = "Notebook de la phase : documents de l'étape et pages web ajoutés"

# Phase 2 · Dossier d'opportunité
_r3 = ROUNDS(3, 3, "thèmes 1-Contexte, 2-Besoins, 3-Portee : ce qui manque à l'analyse", "Analyse complète ?", "DO",
             "1-Contexte, 2-Besoins, 3-Portee")
_r5 = ROUNDS(5, 5, "thèmes 4-Options, 5-Echeancier-Budget, 6-Planification : scénarios retenus, durées et coûts, "
             "bénéfices, jalons, efforts, budget de la planification", "Options évaluées ?", "DO",
             "4-Options, 5-Echeancier-Budget, 6-Planification")
_a2 = APPROVAL("dossier d'opportunité", "read_dossier", "write_dossier", "DO", "7-Approbation",
               (3, "Dossier d'affaires", "Lancer le dossier d'affaires"))
B2 = board(2, "Dossier d'opportunité", "2-dossier-opportunite", "DO", APPROVAL_NOTE)
PHASE2_PAGES = [
    {"id": "phase2a", "name": "1/2 · SourceBook, analyse et options",
     "title": "2 · Dossier d'opportunité (1/2 · SourceBook du projet, analyse et options)",
     "desc": ("La phase commence par le <b>notebook SourceBook du projet</b> : les documents du projet et une recherche "
              "approfondie des meilleures solutions actuelles ; il reste la référence du projet jusqu'à la clôture. Puis "
              "l'analyse de faisabilité, sa validation et les options de solution, chacune avec son propre notebook "
              "(couloir « notebooks du projet et des solutions »). Skill dossier-opportunite. " + B2),
     "zones": [
         zone("k1", "Étape 1 · SourceBook du projet", "1. SourceBook du projet", "01-sourcebook", [
             *START(2, "Fiche d'initiative"),
             *FACTS(),
             [T("ssb", "sys", "Constituer le SourceBook du projet (create_sourcebook) : la fiche, les questions et "
                "réponses, les documents fournis", "service")],
             [T("srch", "sys", "Tirer l'objectif de la fiche, en déduire 4 à 8 sujets ; recherche approfondie de chacun "
                "(sourcebook_deep_research) ; chaque page web inscrite (web_refs)", "script")],
             [T("sart", "sys", "Écrire l'état de l'art avec ses sources ; l'ajouter au notebook du projet", "script")],
             *GATE(1, P2)], SB_WEB),
         zone("k2", "Étape 2 · Faisabilité et alignement", "2. Faisabilité et alignement", "02-faisabilite", [
             [T("s1a", "sys", "Relire toute la phase 1 (fiche, revue, questions et réponses) ; demander les nouveaux "
                "documents", "send")],
             [T("u1", "user", "Fournir les nouveaux documents (soumissions, devis, études) ou « Aucun »", "user")],
             [T("s1", "sys", "Analyser la faisabilité et l'alignement : ce qui est établi, critères d'autorisation, "
                "ce qui manque ; les nouveaux documents rejoignent le notebook du projet", "script")],
             *GATE(2, P2)]),
         zone("k3", "Étape 3 · Valider l'analyse", "3. Valider l'analyse", "03-valider-analyse", _r3[0]),
         zone("k4", "Étape 4 · Options de solution", "4. Options de solution", "04-options", [
             [T("s3", "sys", "Initiatives comparables (avec source, ou « [non vérifié] ») et tous les scénarios, dont "
                "le statu quo", "script")],
             [T("s3nb", "sys", "Pour chaque solution proposée : son notebook (create_sourcebook « solution ») et sa "
                "recherche approfondie ; chaque page web inscrite (web_refs)", "service")],
             *GATE(4, P2),
             [E("l1_out", "sys", "Suite : page 2, évaluation", "throwing", "link")]], SB_WEB),
     ],
     "data": [
         *START_DATA(2, "Dossier d'opportunité"),
         FACTS_DATA("DO"),
         ("ssb", "root", "d_nb", "AGENTS.md : Notebook SourceBook : nb_…"),
         ("ssb", "nb", "nb_proj", f"Notebook « UQAC · {LT}projet{GT} » : documents du projet"),
         ("srch", "ref", "d_web", "AAAAMMJJ_DO_References-web.md : chaque page web lue"),
         ("srch", "nb", "nb_web", "Sources du web des recherches approfondies"),
         ("sart", "ref", "d_art", "AAAAMMJJ_DO_Etat-de-l-art.md"),
         ("sart", "nb", "nb_art", "Note « État de l'art »"),
         ("u1", "inp", "d_in", "Nouveaux documents (copies)"),
         ("s1", "ref", "d_ana", "AAAAMMJJ_DO_Analyse.md"),
         *_r3[2],
         ("s3", "ref", "d_opt", "AAAAMMJJ_DO_Options.md : initiatives comparables, scénarios, fiche de chaque solution"),
         ("s3nb", "root", "d_nbsol", "AGENTS.md : Notebook SourceBook solution « … » : nb_…"),
         ("s3nb", "nb", "nb_sol", f"Un notebook « UQAC · {LT}projet{GT} · {LT}solution{GT} » par solution"),
     ],
     "flows": [
         ("start", "s0", ""), ("s0", "a_facts", ""), ("a_facts", "u_facts", ""), ("u_facts", "ssb", ""), ("ssb", "srch", ""), ("srch", "sart", ""), ("sart", "gate1", ""),
         *GATE_FLOWS(1, "ssb", "s1a"),
         ("s1a", "u1", ""), ("u1", "s1", ""), ("s1", "gate2", ""), *GATE_FLOWS(2, "s1a", "r3"),
         *_r3[1], *GATE_FLOWS(3, "r3", "s3"),
         ("s3", "s3nb", ""), ("s3nb", "gate4", ""), *GATE_FLOWS(4, "s3", "l1_out"),
     ]},
    {"id": "phase2b", "name": "2/2 · Évaluation, rédaction et décision",
     "title": "2 · Dossier d'opportunité (2/2 · Évaluation, rédaction et décision)",
     "desc": ("L'évaluation des options avec l'usager, le dossier en <b>Word</b> (gabarit « Dossier d'opportunité allégé » "
              "du SCT) et la décision : <b>Approuver</b> passe au dossier d'affaires, <b>Modifier selon mes commentaires dans "
              "Word</b> fait valider chaque commentaire puis écrit la version suivante (deux cartes ajoutées : Révision et Relecture), "
              "<b>Rejeter</b> met le projet en pause. " + PAGE +
              "Le dossier retient des scénarios à analyser ; il ne choisit pas la solution. " + B2 + REVIEW_DESC + END_DESC),
     "zones": [
         zone("k5", "Étape 5 · Évaluer les options", "5. Évaluer les options", "05-evaluer-options",
              [[E("l2_in", "sys", "Depuis la page 1", "catching", "link")], *_r5[0]]),
         zone("k6", "Étape 6 · Rédiger le DO (Word)", "6. Rédiger le DO (Word)", "06-redaction", [
             [T("s5", "sys", f"Rédiger le DO en Word (write_dossier) : gabarit du SCT, nouvelle version V{LT}n{GT} ; "
                "l'outil calcule les totaux", "script")],
             [{**NOTE("n0", "sys", "write_dossier signale ce qui ne suit pas le guide du SCT (« ⚠ À revoir ») : à corriger, "
                   "ou à dire à l'usager. Renseignements personnels touchés (1.1) : une EFVP sera à prévoir."), "row": "under", "size": (340, 70)}],
             REVIEW_STEP("0", "le dossier"),
             *GATE(6, P2)]),
         zone("k7", "Étape 7 · Recommandation de poursuite", "7. Recommandation de poursuite", "07-approbation", _a2[0]),
         *_a2[4],
         {"step": None, "head": "Fin de la phase", "cols": _a2[1]},
     ],
     "data": [*_r5[2], ("s5", "fi", "d_do", f"DO_AAAAMMJJ_Titre_V{LT}n{GT}.docx (Word)"), REVIEW_DATA("0"), *_a2[3]],
     "flows": [("l2_in", "r5", ""), *_r5[1], *GATE_FLOWS(5, "r5", "s5"), ("s5", "ri0", ""), ("ri0", "gate6", ""),
               *GATE_FLOWS(6, "s5", "a_show", above=22), *_a2[2]]},
]

# Phase 3 · Dossier d'affaires
_r32 = ROUNDS(2, 2, "thèmes 1-Besoins, 2-Portee, 3-Parties-prenantes : besoins, exclusions, durées, 4 à 8 jalons, rôles",
              "Besoins et portée établis ?", "DA", "1-Besoins, 2-Portee, 3-Parties-prenantes")
_r35 = ROUNDS(5, 5, "thèmes 5-Resultats-Benefices, 6-Gouvernance-Risques : objectifs, bénéfices mesurables, "
              "gouvernance, risques", "Bénéfices et risques établis ?", "DA", "5-Resultats-Benefices, 6-Gouvernance-Risques")
_r36 = ROUNDS(6, 6, "thème 7-Efforts-Couts : jours-personnes, coûts et réserves, répartition annuelle, montage financier",
              "Efforts et coûts établis ?", "DA", "7-Efforts-Couts")
_a3 = APPROVAL("dossier d'affaires", "read_affaires", "write_affaires", "DA", "8-Approbation",
               (4, "Planification", "Passer à la planification"))
B3 = board(3, "Dossier d'affaires", "3-dossier-affaires", "DA", APPROVAL_NOTE)
PHASE3_PAGES = [
    {"id": "phase3a", "name": "1/2 · Relecture, besoins et choix",
     "title": "3 · Dossier d'affaires (1/2 · Relecture, besoins, comparaison et choix de la solution)",
     "desc": ("L'agent relit le dossier d'opportunité et les notebooks du projet et des solutions, précise les besoins avec "
              "l'usager, compare les solutions (recherche ciblée dans le notebook de chacune) et recommande ; l'usager "
              "choisit. Skill dossier-affaires. " + B3),
     "zones": [
         zone("k1", "Étape 1 · Relire le DO et les SourceBook", "1. Relire le DO et les SourceBook", "01-relecture", [
             *START(3, "Dossier d'opportunité"),
             [T("s1", "sys", "Relire le DO approuvé (read_dossier), la phase 2 et les notebooks du projet et des "
                "solutions ; demander les nouveaux documents", "send")],
             [T("u1", "user", "Fournir les nouveaux documents (soumissions, avis d'intérêt, estimations, EFVP) ou "
                "« Aucun »", "user")],
             [T("s1b", "sys", "Lire chaque document en entier, l'ajouter au notebook du projet ; écrire le point de "
                "départ", "script")],
             *FACTS(),
             *GATE(1, P2)]),
         zone("k2", "Étape 2 · Besoins, portée, parties prenantes", "2. Besoins, portée, parties prenantes",
              "02-besoins-portee", _r32[0]),
         zone("k3", "Étape 3 · Comparer les solutions", "3. Comparer les solutions", "03-comparer", [
             [T("s3", "sys", "Recherche ciblée dans le notebook de chaque solution quand il manque des faits (coûts, "
                "hébergement, sécurité) ; chaque page web inscrite (web_refs)", "service")],
             [T("s3b", "sys", "Comparer le statu quo et les scénarios selon des critères justifiés ; services communs, "
                "SODNG ; recommandation", "script")],
             *GATE(3, P2)], SB_WEB),
         zone("k4", "Étape 4 · Choisir la solution", "4. Choisir la solution", "04-choisir", [
             [T("r4", "sys", "Ronde du thème 4-Solution : la recommandation de l'agent en premier choix", "send")],
             [T("u4", "user", "Choisir la solution recommandée (une seule)", "user")],
             *GATE(4, P2),
             [E("l1_out", "sys", "Suite : page 2, bénéfices et coûts", "throwing", "link")]]),
     ],
     "data": [
         *START_DATA(3, "Dossier d'affaires"),
         ("u1", "inp", "d_in", "Nouveaux documents (copies)"),
         FACTS_DATA("DA"),
         ("s1b", "ref", "d_dep", "AAAAMMJJ_DA_Point-de-depart.md"),
         ("s1b", "nb", "nb_proj", "Nouveaux documents → notebook du projet"),
         *_r32[2],
         ("s3", "ref", "d_web", "AAAAMMJJ_DA_References-web.md : chaque page web lue"),
         ("s3", "nb", "nb_sol", "Recherches ciblées → notebooks des solutions"),
         ("s3b", "ref", "d_cmp", "AAAAMMJJ_DA_Comparaison.md : critères, comparaison, recommandation"),
         ("u4", "ref", "q4", "…_DA_Questions-Reponses_4-Solution.md"),
     ],
     "flows": [
         ("start", "s0", ""), ("s0", "s1", ""), ("s1", "u1", ""), ("u1", "s1b", ""), ("s1b", "a_facts", ""),
         ("a_facts", "u_facts", ""), ("u_facts", "gate1", ""),
         *GATE_FLOWS(1, "s1", "r2"), *_r32[1], *GATE_FLOWS(2, "r2", "s3"),
         ("s3", "s3b", ""), ("s3b", "gate3", ""), *GATE_FLOWS(3, "s3", "r4"),
         ("r4", "u4", ""), ("u4", "gate4", ""), *GATE_FLOWS(4, "r4", "l1_out"),
     ]},
    {"id": "phase3b", "name": "2/2 · Bénéfices, coûts, rédaction et décision",
     "title": "3 · Dossier d'affaires (2/2 · Bénéfices, coûts, rédaction et décision)",
     "desc": ("Les rondes sur les bénéfices, la gouvernance, les risques, les efforts et les coûts, le dossier en <b>Word</b> "
              "(gabarit « Dossier d'affaires allégé » du SCT) et la décision : <b>Approuver</b> autorise l'exécution et passe "
              "à la planification, <b>Modifier selon mes commentaires dans Word</b> fait valider chaque commentaire puis "
              "écrit la version suivante (deux cartes ajoutées : Révision et Relecture), <b>Rejeter</b> met le projet en pause. "
              + PAGE + B3 + REVIEW_DESC + END_DESC),
     "zones": [
         zone("k5", "Étape 5 · Bénéfices, gouvernance, risques", "5. Bénéfices, gouvernance, risques",
              "05-benefices-risques", [[E("l2_in", "sys", "Depuis la page 1", "catching", "link")], *_r35[0]]),
         zone("k6", "Étape 6 · Échéancier, efforts, coûts", "6. Échéancier, efforts, coûts", "06-efforts-couts", _r36[0]),
         zone("k7", "Étape 7 · Rédiger le DA (Word)", "7. Rédiger le DA (Word)", "07-redaction", [
             [T("s7", "sys", f"Rédiger le DA en Word (write_affaires) : gabarit du SCT, nouvelle version V{LT}n{GT}",
                "script")],
             [{**NOTE("n0", "sys", "write_affaires calcule les totaux, les pourcentages et la gravité des risques, et signale "
                   "ce qui ne suit pas le guide du SCT : 4 à 8 jalons, une seule solution recommandée, réserves de 15 % à "
                   "20 %…"), "row": "under", "size": (340, 70)}],
             REVIEW_STEP("0", "le dossier"),
             *GATE(7, P2)]),
         zone("k8", "Étape 8 · Faire approuver le DA", "8. Faire approuver le DA", "08-approbation", _a3[0]),
         *_a3[4],
         {"step": None, "head": "Fin de la phase", "cols": _a3[1]},
     ],
     "data": [*_r35[2], *_r36[2], ("s7", "fi", "d_da", f"DA_AAAAMMJJ_Titre_V{LT}n{GT}.docx (Word)"), REVIEW_DATA("0"), *_a3[3]],
     "flows": [("l2_in", "r5", ""), *_r35[1], *GATE_FLOWS(5, "r5", "r6"), *_r36[1], *GATE_FLOWS(6, "r6", "s7"),
               ("s7", "ri0", ""), ("ri0", "gate7", ""), *GATE_FLOWS(7, "s7", "a_show", above=22), *_a3[2]]},
]

# Phases 4 to 6
REVIEW = ("Avant chaque approbation, un sous-agent relit le document sans le modifier (independent_review) ; ses constats vont "
          "dans userreference/…_Relecture-independante.md. ")


def agent_step(n, k, text, marker="script", review=""):
    """A step the agent does; review: the deliverable it writes, read by an independent reviewer before the gate."""
    return [[T(f"s{k}", "sys", text, marker)], *([REVIEW_STEP(k, review)] if review else []), *GATE(n, P2)]


def user_step(n, k, text):
    return [[T(f"u{k}", "user", text, "user")], *GATE(n, P2)]


_a4 = SIMPLE_APPROVAL(4, "Donner l'accord pour démarrer : Approuver · Modifier · Rejeter", "s5",
                      T("a_next", "sys", "Passer à la phase 5 (start_phase 5)", "service", row="bottom"),
                      E("ok", "sys", "Vers : Réalisation", "end", "general", row="bottom"),
                      ("a_next", "root", "d_next", "AGENTS.md : phase courante → 5 · Réalisation"))
B4 = board(4, "Planification", "4-planification", "PLAN", APPROVAL_NOTE)
PHASE4_PAGES = [
    {"id": "phase4", "name": "4 · Planification", "title": "4 · Planification",
     "desc": REVIEW + "L'agent rédige la charte, l'architecture et le backlog ; l'usager valide chacun et donne l'accord de "
             "démarrer. " + B4 + END_DESC,
     "zones": [
         zone("k1", "Étape 1 · Charte et plans de gestion", "1. Charte et plans de gestion", "01-charte",
              [*START(4, "Dossier d'affaires"), *agent_step(1, 1, "Élaborer la charte de projet et les plans de gestion", review="la charte")]),
         zone("k2", "Étape 2 · Valider la charte et les plans", "2. Valider la charte", "02-valider-charte",
              user_step(2, 2, "Valider la charte et les plans")),
         zone("k3", "Étape 3 · Analyse détaillée et architecture", "3. Analyse et architecture", "03-architecture",
              agent_step(3, 3, "Préparer l'analyse détaillée et l'architecture", review="l'architecture")),
         zone("k4", "Étape 4 · Valider l'architecture", "4. Valider l'architecture", "04-valider-architecture",
              user_step(4, 4, "Valider l'analyse et l'architecture")),
         zone("k5", "Étape 5 · Backlog initial", "5. Backlog initial", "05-backlog",
              agent_step(5, 5, "Générer le backlog initial", review="le backlog")),
         zone("k6", "Étape 6 · Accord pour démarrer", "6. Accord pour démarrer", "06-approbation", _a4[0]),
         {"step": None, "head": "Fin de la phase", "cols": _a4[1]},
     ],
     "data": [*START_DATA(4, "Planification"),
              ("s1", "fi", "d1", f"CHARTE_AAAAMMJJ_{LT}titre{GT}_V{LT}n{GT}.docx"),
              ("u2", "ref", "q2", "Questions et réponses de la validation"),
              ("s3", "fi", "d3", f"ARCHITECTURE_AAAAMMJJ_{LT}titre{GT}_V{LT}n{GT}.docx"),
              ("u4", "ref", "q4", "Questions et réponses de la validation"),
              ("s5", "fi", "d5", f"BACKLOG_AAAAMMJJ_{LT}titre{GT}_V{LT}n{GT}.docx"), *(REVIEW_DATA(k) for k in (1, 3, 5)), *_a4[3]],
     "flows": [("start", "s0", ""), ("s0", "s1", ""), ("s1", "ri1", ""), ("ri1", "gate1", ""), *GATE_FLOWS(1, "s1", "u2"),
               ("u2", "gate2", ""), *GATE_FLOWS(2, "u2", "s3"), ("s3", "ri3", ""), ("ri3", "gate3", ""), *GATE_FLOWS(3, "s3", "u4"),
               ("u4", "gate4", ""), *GATE_FLOWS(4, "u4", "s5"), ("s5", "ri5", ""), ("ri5", "gate5", ""), *GATE_FLOWS(5, "s5", "s_dec"),
               *_a4[2]]},
]

B5 = board(5, "Réalisation", "5-realisation", "REAL",
           "L'approbation des livrables du jalon n'a pas d'autre porte : la décision de l'usager en tient lieu.")
PHASE5_PAGES = [
    {"id": "phase5", "name": "5 · Réalisation", "title": "5 · Réalisation",
     "desc": REVIEW + "Une boucle par jalon : l'agent guide les travaux et produit le rapport d'avancement ; l'usager le "
             "valide, tranche les enjeux, risques et demandes de changement, et approuve les livrables du jalon. Quand "
             "un jalon est approuvé, l'outil ajoute au tableau les étapes du suivant (travaux-2, rapport-2…). Les tâches du "
             f"backlog sont sur un tableau à part, {LT}projet{GT}-5-taches (task_board). " + B5 + END_DESC,
     "zones": [
         zone("k1", "Étape 1 · Guider les travaux", "1. Guider les travaux", "01-travaux",
              [*START(5, "Planification"), *agent_step(1, 1, "Guider les travaux de la phase", "service")]),
         zone("k2", "Étape 2 · Rapport d'avancement", "2. Rapport d'avancement", "02-rapport",
              agent_step(2, 2, "Produire le rapport d'avancement", review="le rapport")),
         zone("k3", "Étape 3 · Valider le rapport", "3. Valider le rapport", "03-valider-rapport",
              user_step(3, 3, "Valider le rapport d'avancement")),
         zone("k4", "Étape 4 · Enjeux, risques, changements", "4. Enjeux, risques, changements", "04-decisions", [
             [G("g1", "user", "Enjeu, risque ou changement ?", row="top")],
             [T("u4", "user", "Décider : enjeu, risque, demande de changement", "user")],
             *GATE(4, P2)]),
         zone("k5", "Étape 5 · Livrables du jalon", "5. Livrables du jalon", "05-approbation", [
             [T("u5", "user", "Approuver les livrables du jalon", "user", row="top")],
             [G("g2", "user", "Dernier jalon ?", row="top")]]),
         {"step": None, "head": "Fin de la phase", "cols": [
             [SUMMARY(5)],
             [VIDEO(5), T("a_next", "sys", "Passer à la phase 6 (start_phase 6)", "service", row="bottom")],
             [E("ok", "sys", "Vers : Clôture et bilan", "end", "general", row="bottom")]]},
     ],
     "data": [*START_DATA(5, "Réalisation"),
              ("s2", "fi", "d_rap", f"RAPPORT_AAAAMMJJ_{LT}titre{GT}_V{LT}n{GT}.docx"), REVIEW_DATA(2),
              ("u3", "ref", "q3", "Questions et réponses de la validation"),
              ("u4", "fi", "d_reg", f"REGISTRE-DECISIONS_AAAAMMJJ_{LT}titre{GT}_V{LT}n{GT}.docx : enjeux, risques, changements et chaque décision"),
              ("u5", "ref", "d_jal", "Questions et réponses : approbation du jalon et réserves"),
              ("a_next", "root", "d_next", "AGENTS.md : phase courante → 6 · Clôture et bilan"), SUMMARY_DATA],
     "flows": [("start", "s0", ""), ("s0", "s1", ""), ("s1", "gate1", ""), *GATE_FLOWS(1, "s1", "s2"),
               ("s2", "ri2", ""), ("ri2", "gate2", ""), *GATE_FLOWS(2, "s2", "u3"), ("u3", "gate3", ""), *GATE_FLOWS(3, "u3", "g1"),
               ("g1", "u4", "Oui"), ("g1", "gate4", "Non : rien à décider", {"below": 12}), ("u4", "gate4", ""),
               *GATE_FLOWS(4, "u4", "u5"), ("u5", "g2", ""),
               ("g2", "s1", "Non : jalon suivant", {"above": 6, "drop": 18}), ("g2", "a_sum", "Oui"), VIDEO_FLOW,
               ("a_sum", "a_next", ""),
               ("a_next", "ok", "")]},
]

_a6 = SIMPLE_APPROVAL(6, "Valider et clore officiellement le projet : Approuver · Modifier · Rejeter", "s2",
                      T("a_close", "sys", "Clore le projet : note de reprise « Projet clos » (save_state)",
                        "service", row="bottom"),
                      E("ok", "sys", "Projet clos", "end", "terminate", row="bottom"),
                      ("a_close", "root", "d_next", "AGENTS.md : note de reprise « Projet clos »"))
B6 = board(6, "Clôture et bilan", "6-cloture", "CLOT", APPROVAL_NOTE)
PHASE6_PAGES = [
    {"id": "phase6", "name": "6 · Clôture et bilan", "title": "6 · Clôture et bilan",
     "desc": REVIEW + "L'usager approuve les livrables finaux, l'agent rédige le rapport de fermeture et le bilan (modèle du "
             "SCT), l'usager clôt le projet. " + B6 + END_DESC.replace(", obligatoire", ""),
     "zones": [
         zone("k1", "Étape 1 · Livrables finaux", "1. Livrables finaux", "01-livrables",
              [*START(6, "Réalisation"), *user_step(1, 1, "Approuver les livrables finaux")]),
         zone("k2", "Étape 2 · Rapport de fermeture et bilan", "2. Rapport de fermeture", "02-redaction",
              agent_step(2, 2, "Rédiger le rapport de fermeture et le bilan (modèle du SCT)", review="le rapport")),
         zone("k3", "Étape 3 · Clore le projet", "3. Clore le projet", "03-approbation", _a6[0]),
         {"step": None, "head": "Fin du projet", "cols": _a6[1]},
     ],
     "data": [*START_DATA(6, "Clôture et bilan"),
              ("u1", "ref", "q1", "Questions et réponses : livrables finaux"),
              ("s2", "fi", "d2", f"FERMETURE_AAAAMMJJ_{LT}titre{GT}_V{LT}n{GT}.docx (rapport et bilan)"), REVIEW_DATA(2), *_a6[3]],
     "flows": [("start", "s0", ""), ("s0", "u1", ""), ("u1", "gate1", ""), *GATE_FLOWS(1, "u1", "s2"),
               ("s2", "ri2", ""), ("ri2", "gate2", ""), *GATE_FLOWS(2, "s2", "s_dec"), *_a6[2]]},
]

DIAGRAMS = {  # phase: (file, pool title, lanes, pages)
    1: ("2. Phase 1 · Fiche d'initiative.drawio", "1 · Fiche d'initiative", lanes("1-fiche-initiative"), PHASE1_PAGES),
    2: ("3. Phase 2 · Dossier d'opportunité.drawio", "2 · Dossier d'opportunité",
        lanes("2-dossier-opportunite", notebooks=True), PHASE2_PAGES),
    3: ("4. Phase 3 · Dossier d'affaires.drawio", "3 · Dossier d'affaires",
        lanes("3-dossier-affaires", notebooks=True), PHASE3_PAGES),
    4: ("5. Phase 4 · Planification.drawio", "4 · Planification", lanes("4-planification", inputs=False), PHASE4_PAGES),
    5: ("6. Phase 5 · Réalisation.drawio", "5 · Réalisation", lanes("5-realisation", inputs=False), PHASE5_PAGES),
    6: ("7. Phase 6 · Clôture et bilan.drawio", "6 · Clôture et bilan", lanes("6-cloture", inputs=False), PHASE6_PAGES),
}


def main(phases, out_dir=OUT_DIR):
    for n in phases:
        name, pool, page_lanes, pages = DIAGRAMS[n]
        mx = ET.Element("mxfile", {"host": "vscode", "type": "device"})
        for spec in pages:
            mx.append(build_page(spec, page_lanes, pool))
        out = Path(out_dir) / name
        ET.ElementTree(mx).write(out, encoding="utf-8", xml_declaration=False, short_empty_elements=True)
        print("written", out)


if __name__ == "__main__":
    args = sys.argv[1:]
    out_dir = OUT_DIR
    if args and not args[0].isdigit():  # first argument a folder: write there instead (to check a change)
        out_dir, args = args[0], args[1:]
    main([int(a) for a in args] or sorted(DIAGRAMS), out_dir)
