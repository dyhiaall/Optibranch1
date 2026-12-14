import streamlit as st
from database.db import obtenir_historique, supprimer_probleme, compter
from i18n import tr, nombre, duree

PAR_PAGE = 10
st.title(tr("historique"))
total = compter()
if not total:
    st.info(tr("vide"))
    st.stop()
page = 1
if total > PAR_PAGE:
    page = st.number_input("Page", 1, (total - 1) // PAR_PAGE + 1)

for p in obtenir_historique(PAR_PAGE, (page - 1) * PAR_PAGE):
    i, r = p["id"], p["r"]
    with st.expander(f"#{i} | {p['date']} | {len(p['c'])} × {len(p['b'])}"):
        st.write(f"**{tr('statut')} :** {tr(r['statut'])}")
        st.write(f"**{tr('sens')} :** {tr('max' if p['sens'] == 'Maximisation' else 'min')}")
        st.write(f"**{tr('type_variables')} :** {tr(p['type_var'])}")
        st.write(f"**{tr('valeur_z')} :** {nombre(r['objectif'])}")
        st.write(f"**{tr('noeuds')} :** {r['noeuds']} | **{tr('temps')} :** {duree(r['temps'])}")
        col1, col2 = st.columns(2)
        if col1.button(tr("recharger"), key=f"voir_{i}", width="stretch"):
            st.session_state.a_recharger = i
            st.switch_page("pages/1_Resolution.py")
        with col2.popover(tr("supprimer"), width="stretch"):
            if st.button(tr("confirmer"), key=f"supprimer_{i}"):
                supprimer_probleme(i)
                st.rerun()
