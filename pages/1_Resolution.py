import numpy as np
import pandas as pd
import time

import matplotlib.pyplot as plt
import streamlit as st

from Core.branch_and_bound import branch_and_bound
from database.db import enregistrer_probleme, obtenir_probleme
from i18n import LANGUES, tr, duree, nombre
from importation import MAX_TAILLE, lire_fichier, modele_excel, MODELE_TEXTE
from rapport.pdf import generer_rapport_pdf
from visualisation.arbre import dessiner_arbre, MAX_DESSIN

SYMBOLES = {"<=": "≤", ">=": "≥", "=": "=", "≤": "≤", "≥": "≥"}
etat = st.session_state


def tableau_vide(m, n):
    df = pd.DataFrame(0.0, index=[f"C{i+1}" for i in range(m)],
                      columns=[f"x{j+1}" for j in range(n)])
    df["signe"] = "≤"
    df["rhs"] = 0.0
    obj = pd.DataFrame(0.0, index=["Z"], columns=[f"x{j+1}" for j in range(n)])
    return df, obj


def charger(c, A, b, signes):
    df, obj = tableau_vide(len(b), len(c))
    df.iloc[:, :len(c)] = np.array(A, dtype=float)
    df["signe"] = [SYMBOLES[str(s).strip()] for s in signes]
    df["rhs"] = np.array(b, dtype=float)
    obj.iloc[0] = np.array(c, dtype=float)
    etat.donnees = (df, obj)
    etat.nb_n, etat.nb_m = len(c), len(b)
    etat.version = etat.get("version", 0) + 1
    etat.pop("resultat", None)


if "donnees" not in etat:
    charger([3, 2], [[1, 1], [1, 0]], [4, 2], ["≤", "≤"])
# Conserver les tailles quand on change de page
etat.nb_n = etat.get("nb_n", etat.donnees[1].shape[1])
etat.nb_m = etat.get("nb_m", len(etat.donnees[0]))

identifiant = etat.pop("a_recharger", None)
if identifiant is not None:
    p = obtenir_probleme(identifiant)
    if p:
        charger(p["c"], p["A"], p["b"], p["signes"])
        etat.sens = p["sens"]
        etat.type_var, etat.choisies = p["type_var"], p["choisies"]

st.title(tr("resolution"))

# ---------------- Import d'un fichier d'exercice ----------------
fichier = st.file_uploader(tr("importer"), type=["xlsx", "csv", "txt"])
with st.expander(tr("format_aide")):
    st.markdown(tr("format_texte"))
    st.code(MODELE_TEXTE, language=None)
    m1, m2 = st.columns(2)
    m1.download_button(tr("modele_excel"), modele_excel(), "modele_optibranch.xlsx", width="stretch")
    m2.download_button(tr("modele_txt"), MODELE_TEXTE, "modele_optibranch.txt", width="stretch")

if fichier is not None and etat.get("fichier_lu") != fichier.file_id:
    try:
        c, A, b, signes, sens_lu = lire_fichier(fichier.name, fichier.getvalue(), etat.langue)
        charger(c, A, b, signes)
        if sens_lu:
            etat.sens = sens_lu
        etat.fichier_lu = fichier.file_id
        etat.message_import = (len(c), len(b))
        st.rerun()
    except ValueError as erreur:
        st.error(f"{tr('erreur')} : {erreur}")
if "message_import" in etat:
    n_lu, m_lu = etat.pop("message_import")
    st.success(tr("import_ok").format(n=n_lu, m=m_lu))

# ---------------- Taille ----------------
st.header(tr("dimensions"))
col_n, col_m = st.columns(2)
n = int(col_n.number_input(tr("nb_variables"), 1, MAX_TAILLE, key="nb_n"))
m = int(col_m.number_input(tr("nb_contraintes"), 1, MAX_TAILLE, key="nb_m"))


def exemple():
    rng = np.random.default_rng()
    n, m = etat.nb_n, etat.nb_m
    charger(rng.integers(1, 20, n), rng.integers(1, 10, (m, n)),
            rng.integers(50, 500, m), ["≤"] * m)


st.button(tr("aleatoire"), key="aleatoire", on_click=exemple)

df, obj = etat.donnees
if df.shape != (m, n + 2):
    nouveau, nouvel_obj = tableau_vide(m, n)
    k, l = min(m, len(df)), min(n, obj.shape[1])
    nouveau.iloc[:k, :l] = df.iloc[:k, :l].to_numpy()
    nouveau.iloc[:k, n:] = df.iloc[:k, -2:].to_numpy()
    nouvel_obj.iloc[0, :l] = obj.iloc[0, :l].to_numpy()
    etat.donnees = df, obj = nouveau, nouvel_obj
    etat.version += 1
    etat.pop("resultat", None)

# ---------------- Saisie ----------------
etat.sens = etat.get("sens", "Maximisation")
sens = st.radio(tr("sens"), ["Maximisation", "Minimisation"], horizontal=True, key="sens",
                format_func=lambda s, l=etat.langue: tr("max" if s == "Maximisation" else "min", l))
types = ["entieres", "binaires", "mixte"]
etat.type_var = etat.get("type_var", "entieres")
type_var = st.radio(tr("type_variables"), types, horizontal=True, key="type_var",
                    format_func=lambda v, l=etat.langue: tr(v, l))
choisies = []
if type_var == "mixte":
    etat.choisies = [j for j in etat.get("choisies", []) if j < n]
    choisies = st.multiselect(tr("choisir_entieres"), list(range(n)), key="choisies",
                              format_func=lambda j: f"x{j+1}")
with st.expander(tr("parametres")):
    etat.strategie = etat.get("strategie", "meilleur")
    strategie = st.radio(tr("strategie"), ["meilleur", "profondeur"], key="strategie",
                         format_func=lambda v, l=etat.langue: tr(v, l))
    etat.regle = etat.get("regle", "auto")
    regle = st.radio(tr("regle"), ["auto", "cours", "fractionnaire"], key="regle",
                     format_func=lambda v, l=etat.langue: tr({"auto": "regle_auto", "cours": "cours",
                                                              "fractionnaire": "fractionnaire_regle"}[v], l))
    st.caption(tr("regle_aide"))
    p1, p2 = st.columns(2)
    max_noeuds = p1.number_input(tr("max_noeuds"), 3, 1000000, 10000, step=1000)
    temps_max = p2.number_input(tr("temps_max"), 1, 3600, 60)
st.header(tr("saisie"))
st.caption(tr("aide_saisie"))

# Le formulaire évite de recharger la page à chaque cellule modifiée
with st.form(f"saisie_{etat.version}"):
    st.subheader(tr("objectif"))
    obj_saisi = st.data_editor(obj, key=f"obj_{etat.version}", width="stretch")
    st.subheader(tr("contraintes"))
    df_saisi = st.data_editor(
        df, key=f"df_{etat.version}", width="stretch",
        column_config={
            "signe": st.column_config.SelectboxColumn(tr("signe"), options=["≤", "≥", "="], required=True),
            "rhs": st.column_config.NumberColumn(tr("second_membre"), required=True)})
    lancer = st.form_submit_button(tr("resoudre"), type="primary", width="stretch")

if lancer:
    # Mémoriser la saisie (conservée si on change de page ou de langue)
    etat.donnees = (df_saisi, obj_saisi)
    etat.version += 1
    if df_saisi.isna().any().any() or obj_saisi.isna().any().any():
        etat.pop("resultat", None)
        st.error(tr("erreur"))
    else:
        c = obj_saisi.iloc[0].astype(float).tolist()
        A = df_saisi.iloc[:, :n].astype(float).values.tolist()
        b = df_saisi["rhs"].astype(float).tolist()
        signes = df_saisi["signe"].tolist()
        entieres = choisies if type_var == "mixte" else None
        binaires = list(range(n)) if type_var == "binaires" else []
        with st.spinner(tr("calcul")):
            r = branch_and_bound(c, A, b, signes, sens, entieres, binaires,
                                 strategie, int(max_noeuds), float(temps_max),
                                 ("cours" if n <= 8 else "fractionnaire") if regle == "auto" else regle)
        etat.resultat = dict(r=r, c=c, A=A, b=b, signes=signes, sens=sens,
                             type_var=type_var, choisies=choisies)
        etat.pop("pdf", None)
        if r["solution"] is not None:
            enregistrer_probleme(etat.resultat)
        st.rerun()

df, obj = etat.donnees
export = df.copy()
export.loc["Z"] = list(obj.iloc[0]) + ["=", 0.0]
st.download_button(tr("modele"), export.to_csv(index=False), "optibranch.csv", "text/csv")

# ---------------- Résultats ----------------
if "resultat" not in etat:
    st.stop()
d = etat.resultat
r, c, b, signes = d["r"], d["c"], d["b"], d["signes"]
st.divider()
st.header(tr("resultats"))
affichage = {"optimal": st.success, "limite": st.warning, "limite_sans_solution": st.warning}
affichage.get(r["statut"], st.error)(tr(r["statut"]))
st.info(tr("resolu_en").format(k=r["noeuds"], n=r["iterations"], t=duree(r["temps"])))

k1, k2, k3 = st.columns(3)
k1.metric(tr("noeuds"), r["noeuds"])
k2.metric(tr("iterations"), r["iterations"])
k3.metric(tr("temps"), duree(r["temps"]))
k4, k5, k6 = st.columns(3)
k4.metric(tr("valeur_z"), "—" if r["objectif"] is None else nombre(r["objectif"]))
k5.metric(tr("relaxation"), "—" if r["relaxation"] is None else nombre(r["relaxation"]))
k6.metric(tr("ecart"), "—" if r["ecart"] is None else f"{r['ecart']:.2f} %")

if r["solution"] is not None:
    sol = pd.DataFrame({tr("variable"): [f"x{j+1}" for j in range(len(c))],
                        tr("valeur"): r["solution"]})
    if st.checkbox(tr("non_nulles"), value=len(c) > 20):
        sol = sol[sol[tr("valeur")].abs() > 1e-9]
    st.dataframe(sol, hide_index=True, width="stretch")
    st.subheader(tr("analyse"))
    st.dataframe(pd.DataFrame({
        tr("contrainte"): [f"C{i+1}" for i in range(len(b))],
        tr("utilise"): r["utilisation"], tr("signe"): signes, tr("second_membre"): b,
        tr("marge"): [abs(x - y) for x, y in zip(b, r["utilisation"])]}),
        hide_index=True, width="stretch")

st.subheader(tr("arbre"))
if r["noeuds"] > len(r["arbre"]):
    st.caption(tr("arbre_limite"))
noeuds_dessin = r["arbre"][:MAX_DESSIN]
if r["noeuds"] > len(noeuds_dessin):
    st.caption(tr("arbre_coupe").format(n=len(noeuds_dessin)))
if noeuds_dessin:
    # Animation : le curseur choisit l'étape, le bouton lance la lecture automatique
    dernier = noeuds_dessin[-1]["id"]
    a1, a2 = st.columns([3, 2])
    if dernier > 0:
        etape = a1.slider(tr("etape"), 0, dernier, dernier, key=f"etape_{id(r)}")
        pause = a2.select_slider(tr("pause"), [0.3, 0.6, 1.0, 1.5, 2.0], value=1.0)
        lecture = st.button(tr("lecture"), key="lecture")
    else:
        etape, lecture, pause = 0, False, 0
    image = st.empty()

    def montrer(k):
        f = dessiner_arbre(noeuds_dessin, etat.langue, r, d["sens"], k)
        image.pyplot(f)
        plt.close(f)

    if lecture:
        for k in range(dernier + 1):
            montrer(k)
            time.sleep(pause)
    montrer(etape)
    courant = noeuds_dessin[etape]
    st.caption(f"{tr('noeud_k').format(k=courant['id'])} : {courant['branche'] or tr('racine')}"
               f" | Z = {'—' if courant['z'] is None else nombre(courant['z'])} | {tr('e_' + courant['etat'])}")
st.dataframe(pd.DataFrame([{
    tr("noeud"): x["id"], tr("parent"): "—" if x["parent"] is None else str(x["parent"]),
    tr("branche"): x["branche"] or "—", "Z": "—" if x["z"] is None else nombre(x["z"]),
    tr("solution_lp"): "—" if x["x"] is None else ", ".join(f"x{j+1}={nombre(v)}" for j, v in enumerate(x["x"][:6])) + (" …" if len(x["x"]) > 6 else ""),
    tr("etat"): tr("e_" + x["etat"])} for x in r["arbre"]]), hide_index=True, width="stretch")

# ---------------- PDF ----------------
st.divider()
st.header(tr("rapport"))
langue_pdf = st.selectbox(tr("langue_pdf"), list(LANGUES), format_func=LANGUES.get,
                          index=list(LANGUES).index(etat.langue))
if st.button(tr("preparer"), key="preparer"):
    f = dessiner_arbre(r["arbre"][:MAX_DESSIN], langue_pdf, r, d["sens"]) if r["arbre"] else None
    etat.pdf = (langue_pdf, generer_rapport_pdf(d, langue_pdf, f))
    if f is not None:
        plt.close(f)
if "pdf" in etat and etat.pdf[0] == langue_pdf:
    st.download_button(tr("telecharger"), etat.pdf[1], f"OptiBranch_{langue_pdf}.pdf",
                       "application/pdf")