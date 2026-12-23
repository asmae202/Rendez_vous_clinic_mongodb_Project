"""FRONTEND : application Streamlit CliniqueFlow, avec 4 interfaces (E7).
Lancement : python -m streamlit run app.py
"""
import streamlit as st
from pymongo.errors import OperationFailure, PyMongoError, WriteError

import ui
from services import Clinique, ErreurMetier
from vues import admin, login, medecin, patient, secretaire

st.set_page_config(page_title="CliniqueFlow", page_icon=":material/ecg_heart:", layout="wide",
                   initial_sidebar_state="collapsed")

# role : {page du menu : fonction qui l'affiche}
MENUS = {
    "Patient": {"Accueil": patient.accueil, "Médecins": patient.medecins, "Spécialités": patient.specialites,
                "Mes rendez-vous": patient.mes_rendez_vous, "Mon historique": patient.historique},
    "Secrétaire": {"Planning": secretaire.planning, "Nouveau rendez-vous": secretaire.nouveau_rdv,
                   "Patients": secretaire.patients},
    "Médecin": {"Agenda du jour": medecin.agenda, "Dossier patient": medecin.dossier},
    "Admin": {"Dashboard": admin.dashboard, "Médecins": admin.medecins, "Rapports": admin.rapports,
              "Base de données": admin.base_de_donnees},
}
PAGES_CACHEES = {"Patient": {"Réservation": patient.reservation, "Confirmation": patient.confirmation}}


@st.cache_resource
def clinique():
    return Clinique()


def changer_role():
    st.session_state.page = next(iter(MENUS[st.session_state.role]))


def navigation():
    connecte = "patient_connecte" in st.session_state
    a_connecter = st.session_state.role == "Patient" and not connecte
    menu = {} if a_connecter else MENUS[st.session_state.role]
    with st.container(key="nav", horizontal=True, vertical_alignment="center", horizontal_alignment="distribute"):
        st.html(f'<div class="cf-logo">{ui.LOGO}<span>Clinique<b>Flow</b></span></div>', width="content")
        with st.container(horizontal=True, width="content", gap="small"):
            for nom in menu:
                actif = st.session_state.page == nom
                if st.button(nom, key=f"menu_{nom}", type="primary" if actif else "secondary"):
                    ui.aller(nom)
        if st.session_state.role == "Patient" and connecte:
            if st.button("Se déconnecter", key="sortir"):
                login.deconnecter()
        else:
            st.selectbox("Espace", list(MENUS), key="role", on_change=changer_role, width=150,
                         label_visibility="collapsed", help="Démonstration : choisissez l'interface à afficher")


st.html(ui.CSS)
st.session_state.setdefault("role", "Patient")
st.session_state.setdefault("page", "Accueil")
st.session_state.setdefault("patient_id", "P00001")
navigation()
if "message" in st.session_state:
    st.toast(st.session_state.pop("message"), icon=":material/check_circle:")

role = st.session_state.role
pages = {**MENUS[role], **PAGES_CACHEES.get(role, {})}
try:
    c = clinique()
    if c.base.medecins.estimated_document_count() == 0:
        st.warning("La base est vide. Lancez d'abord : python generation.py")
    elif role == "Patient" and "patient_connecte" not in st.session_state:
        login.page(c)
    else:
        if role == "Patient":
            st.session_state.patient_id = st.session_state.patient_connecte
        pages.get(st.session_state.page, next(iter(pages.values())))(c)
except ErreurMetier as err:
    st.error(str(err))
except (WriteError, OperationFailure) as err:
    st.error(f"MongoDB a refusé l'opération : {err.details.get('errmsg', err) if err.details else err}")
except PyMongoError:
    st.error("Connexion à MongoDB impossible. Lancez demarrer_serveurs.bat, attendez 15 secondes, puis rechargez la page.")
