import streamlit as st
from database.db import initialiser_base
from i18n import LANGUES, tr

st.set_page_config(page_title="OptiBranch", layout="wide")
initialiser_base()

# =====================================================
# STYLE BLEU PÉTROLE
# =====================================================
st.markdown("""
<style>
h1, h2, h3 {color: #24566A !important;}
[data-testid="stApp"] {background-color: #F7FAFB;}
[data-testid="stSidebar"] {background-color: #E8F0F3;}
.stButton button, .stDownloadButton button, .stFormSubmitButton button {
    background-color: #24566A !important;
    border: 1px solid #24566A !important;
    border-radius: 8px !important;
}
.stButton button *, .stDownloadButton button *, .stFormSubmitButton button * {
    color: white !important;
}
.stButton button:hover, .stDownloadButton button:hover,
.stFormSubmitButton button:hover {background-color: #193F50 !important;}
[data-testid="stMetric"] {
    background: white; border: 1px solid #CFDEE4; border-left: 5px solid #24566A;
    border-radius: 10px; padding: 12px;
}
</style>
""", unsafe_allow_html=True)


def ecran_langue():
    st.title("OptiBranch")
    st.divider()
    st.header("Choose your language / Choisissez votre langue")
    petite, _ = st.columns([1, 2])
    with petite:
        choix = st.selectbox("Langue / Language", list(LANGUES), format_func=LANGUES.get)
        if st.button("Continuer / Continue", width="stretch"):
            st.session_state.langue = choix
            st.rerun()
    st.divider()
    st.caption("OptiBranch | Branch and Bound")


if "langue" not in st.session_state:
    st.navigation([st.Page(ecran_langue, title="OptiBranch")], position="hidden").run()
    st.stop()

st.session_state.langue = st.sidebar.selectbox(
    tr("langue"), list(LANGUES), format_func=LANGUES.get,
    index=list(LANGUES).index(st.session_state.langue))

st.navigation([
    st.Page("pages/Accueil.py", title=tr("accueil"), default=True),
    st.Page("pages/1_Resolution.py", title=tr("resolution")),
    st.Page("pages/Exercices.py", title=tr("entrainement")),
    st.Page("pages/Historique.py", title=tr("historique")),
]).run()
