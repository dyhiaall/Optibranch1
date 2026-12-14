import streamlit as st
from Core.branch_and_bound import branch_and_bound
from i18n import tr, nombre

# (niveau, sens, objectif, A, signe, b) : la correction est calculée par le solveur
EXERCICES = [
    ("facile", "max", [5, 4], [[6, 4], [1, 2]], "≤", [24, 6]),
    ("facile", "max", [3, 2], [[2, 1], [2, 3]], "≤", [7, 12]),
    ("facile", "min", [3, 4], [[2, 1], [1, 3]], "≥", [7, 8]),
    ("moyen", "max", [7, 9], [[-1, 3], [7, 1]], "≤", [6, 35]),
    ("moyen", "max", [5, 8], [[1, 1], [5, 9]], "≤", [6, 45]),
    ("moyen", "min", [5, 4], [[3, 2], [2, 3]], "≥", [11, 9]),
    ("difficile", "max", [8, 11, 6], [[5, 7, 4], [2, 1, 3]], "≤", [19, 10]),
    ("difficile", "max", [4, 3, 5], [[2, 3, 4], [3, 1, 2]], "≤", [15, 11]),
    ("difficile", "min", [4, 5, 6], [[2, 1, 3], [1, 3, 1]], "≥", [11, 10]),
]


def expression(v):
    return " + ".join(f"{'' if k == 1 else k}x_{j+1}" for j, k in enumerate(v) if k)


notes = st.session_state.setdefault("notes", {})
st.title(tr("entrainement"))
st.progress(len(notes) / len(EXERCICES), text=f"{tr('progression')} : {len(notes)}/{len(EXERCICES)}")

niveau = st.radio(tr("niveau"), ["facile", "moyen", "difficile"], horizontal=True,
                  format_func=lambda v, l=st.session_state.langue: tr(v, l))

for k, (niv, sens, c, A, s, b) in enumerate(EXERCICES, 1):
    if niv != niveau:
        continue
    r = branch_and_bound(c, A, b, [s] * len(b), sens)
    with st.container(border=True):
        st.subheader(f"{tr('exercice')} {k}")
        st.latex(rf"\{sens}\ Z = {expression(c)}")
        symbole = r"\leq" if s == "≤" else r"\geq"
        lignes = [f"{expression(l)} {symbole} {v}" for l, v in zip(A, b)]
        lignes.append(",".join(f"x_{j+1}" for j in range(len(c))) + r"\in \mathbb{N}")
        st.latex(r"\begin{cases}" + r"\\".join(lignes) + r"\end{cases}")
        with st.form(f"ex_{k}"):
            colonnes = st.columns(len(c) + 1)
            reponses = [colonnes[j].number_input(f"x{j+1}", value=0.0, key=f"r{k}_{j}", format="%.4f")
                        for j in range(len(c))]
            z = colonnes[-1].number_input("Z", value=0.0, key=f"z{k}", format="%.4f")
            envoyer = st.form_submit_button(tr("verifier"), type="primary")
        if envoyer:
            # Une réponse différente mais réalisable et optimale est aussi acceptée
            membres = [sum(a * x for a, x in zip(l, reponses)) for l in A]
            realisable = all(v >= -0.01 and abs(v - round(v)) < 0.01 for v in reponses) and all(
                (v <= bi + 0.01) if s == "≤" else (v >= bi - 0.01) for v, bi in zip(membres, b))
            optimale = realisable and abs(sum(a * x for a, x in zip(c, reponses)) - r["objectif"]) < 0.05
            justes = [optimale or abs(x - y) < 0.01 for x, y in zip(reponses, r["solution"])]
            justes.append(abs(z - r["objectif"]) < 0.01)
            notes[k] = round(20 * sum(justes) / len(justes), 2)
            st.rerun()
        if k in notes:
            st.metric(tr("note"), f"{notes[k]}/20")
            with st.expander(tr("correction")):
                st.write(", ".join(f"x{j+1} = {nombre(v)}" for j, v in enumerate(r["solution"]))
                         + f", Z = {nombre(r['objectif'])}")
                st.write(f"{tr('noeuds')} : {r['noeuds']}")
