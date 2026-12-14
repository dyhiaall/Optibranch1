from datetime import datetime
from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape

import matplotlib
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Image, LongTable, Paragraph, SimpleDocTemplate, Spacer, TableStyle

from i18n import tr, duree, nombre

COULEUR = colors.HexColor("#24566A")
CLAIR = colors.HexColor("#EEF4F6")
LARGEUR = A4[0] - 3 * cm

# Police DejaVu fournie avec Matplotlib : accents et symboles mathématiques
dossier = Path(matplotlib.get_data_path()) / "fonts" / "ttf"
pdfmetrics.registerFont(TTFont("DejaVu", str(dossier / "DejaVuSans.ttf")))


def generer_rapport_pdf(d, langue, figure=None):
    r, c, A, b, signes = d["r"], d["c"], d["A"], d["b"], d["signes"]
    police = "DejaVu"
    normal = ParagraphStyle("n", fontName=police, fontSize=9, leading=14)
    titre = ParagraphStyle("t", parent=normal, fontSize=18, leading=26, textColor=COULEUR)
    section = ParagraphStyle("s", parent=normal, fontSize=13, leading=18, textColor=COULEUR,
                             spaceBefore=12, spaceAfter=6, keepWithNext=1)
    t = lambda cle: tr(cle, langue)
    P = lambda texte, style=normal: Paragraph(escape(texte), style)

    def champ(cle, valeur):
        return P(f"{t(cle)} : {valeur}")

    def table(lignes, taille=8):
        objet = LongTable(lignes, colWidths=[LARGEUR / len(lignes[0])] * len(lignes[0]),
                          repeatRows=1)
        objet.setStyle(TableStyle([
            ("FONTNAME", (0, 0), (-1, -1), police), ("FONTSIZE", (0, 0), (-1, -1), taille),
            ("BACKGROUND", (0, 0), (-1, 0), COULEUR), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, CLAIR]),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#C5D5DC")),
            ("ALIGN", (0, 0), (-1, -1), "CENTER")]))
        return objet

    def expression(v):
        termes = [f"{nombre(k)} x{j+1}" for j, k in enumerate(v) if abs(k) > 1e-12]
        return " + ".join(termes).replace("+ -", "- ") or "0"

    sens = t("max" if d["sens"] == "Maximisation" else "min")
    e = [P("OptiBranch - " + t("titre_pdf"), titre),
         champ("date", f"{datetime.now():%d/%m/%Y %H:%M}"),
         champ("sens", sens),
         champ("nb_variables", len(c)),
         champ("nb_contraintes", len(b)),
         champ("type_variables", t(d["type_var"])),
         P(t("resultats"), section),
         champ("statut", t(r["statut"])),
         P(t("resolu_en").format(k=r["noeuds"], n=r["iterations"], t=duree(r["temps"]))),
         Spacer(1, 6),
         table([[t("noeuds"), t("iterations"), t("temps"), t("valeur_z")],
                [r["noeuds"], r["iterations"], duree(r["temps"]),
                 "-" if r["objectif"] is None else nombre(r["objectif"])]]),
         champ("relaxation", "-" if r["relaxation"] is None else nombre(r["relaxation"])),
         champ("ecart", "-" if r["ecart"] is None else f"{r['ecart']:.2f} %")]
    if d["type_var"] == "mixte":
        e.append(champ("choisir_entieres", ", ".join(f"x{j+1}" for j in d["choisies"]) or "-"))

    e += [P(t("objectif"), section), P(f"Z = {expression(c)}"), P(t("contraintes"), section)]
    if len(c) * len(b) > 10000:
        e.append(P(t("volumineux")))
    else:
        for i, (ligne, s, v) in enumerate(zip(A, signes, b)):
            e.append(P(f"C{i+1} : {expression(ligne)} {s} {nombre(v)}"))

    if r["solution"] is not None:
        grand = len(c) > 40
        e.append(P(t("valeur"), section))
        if grand:
            e.append(P(t("autres_nulles")))
        valeurs = [[f"x{j+1}", nombre(v)] for j, v in enumerate(r["solution"])
                   if not grand or abs(v) > 1e-9]
        e.append(table([[t("variable"), t("valeur")]] + valeurs))
        e.append(P(t("analyse"), section))
        e.append(table([[t("contrainte"), t("utilise"), t("second_membre"), t("marge")]]
                       + [[f"C{i+1}", nombre(u), nombre(v), nombre(abs(v - u))]
                          for i, (u, v) in enumerate(zip(r["utilisation"], b))]))

    e.append(P(t("arbre"), section))
    if r["noeuds"] > len(r["arbre"]):
        e.append(P(t("arbre_limite")))
    if r["noeuds"] > 31:
        e.append(P(t("arbre_coupe").format(n=31)))
    if figure is not None:
        image = BytesIO()
        figure.savefig(image, format="png", dpi=160, bbox_inches="tight")
        image.seek(0)
        e.append(Image(image, width=LARGEUR, height=16 * cm, kind="proportional"))
    e.append(table([[t("noeud"), t("parent"), t("branche"), "Z", t("etat")]]
                   + [[x["id"], "-" if x["parent"] is None else x["parent"], x["branche"] or "-",
                       "-" if x["z"] is None else nombre(x["z"]), t("e_" + x["etat"])]
                      for x in r["arbre"]]))

    def pied(canvas, doc):
        canvas.setFont("Helvetica", 8)
        canvas.drawString(1.5 * cm, 0.8 * cm, "OptiBranch")
        canvas.drawRightString(A4[0] - 1.5 * cm, 0.8 * cm, str(doc.page))

    tampon = BytesIO()
    SimpleDocTemplate(tampon, pagesize=A4, leftMargin=1.5 * cm, rightMargin=1.5 * cm,
                      title="OptiBranch").build(e, onFirstPage=pied, onLaterPages=pied)
    return tampon.getvalue()