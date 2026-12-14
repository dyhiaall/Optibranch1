import streamlit as st
from i18n import tr

st.title("OptiBranch")
st.subheader(tr("slogan"))
st.divider()

modules = [("resolution", "desc_resolution", "pages/1_Resolution.py"),
           ("entrainement", "desc_entrainement", "pages/Exercices.py"),
           ("historique", "desc_historique", "pages/Historique.py")]

for colonne, (titre, description, page) in zip(st.columns(3, gap="large"), modules):
    with colonne.container(border=True):
        st.subheader(tr(titre))
        st.write(tr(description))
        if st.button(tr("ouvrir"), key=titre, type="primary", width="stretch"):
            st.switch_page(page)
