"""FRONTEND : application Streamlit CliniqueFlow, avec 4 interfaces (E7).
Lancement : python -m streamlit run app.py
"""
import streamlit as st
from pymongo.errors import OperationFailure, PyMongoError, WriteError

import ui
from services import Clinique, ErreurMetier
from vues import admin, login, medecin, patient, secretaire, patient_pages

st.set_page_config(page_title="CliniqueFlow", page_icon=":material/ecg_heart:", layout="wide",
                   initial_sidebar_state="collapsed")

# role : {page du menu : fonction qui l'affiche}
MENUS = {
    "Patient": {"Accueil": patient_pages.accueil, "Spécialités": patient_pages.specialites,
                "Mes rendez-vous": patient.mes_rendez_vous, "Mon historique": patient.historique,
                "Profil": patient_pages.profil},
  "Secrétaire": {
    "Dashboard": secretaire.dashboard,
    "Demandes": secretaire.demandes,
    "Planning": secretaire.planning,
    "Nouveau rendez-vous": secretaire.nouveau_rdv,
    "Patients": secretaire.patients
},
    "Médecin": {"Tableau de bord": medecin.tableau_de_bord, "Mon agenda": medecin.agenda,
                "Comptes rendus": medecin.comptes_rendus, "Dossiers patients": medecin.dossiers,
                "Profil": medecin.profil},
    "Admin": {"Dashboard": admin.dashboard, "Médecins": admin.medecins, "Rapports": admin.rapports,
              "Base de données": admin.base_de_donnees},
}
PAGES_CACHEES = {"Patient": {"Médecins": patient.medecins, "Réservation": patient.reservation, "Confirmation": patient.confirmation}}


@st.cache_resource
def clinique():
    return Clinique()


def navigation(role):
    with st.container(key="nav", horizontal=True, vertical_alignment="center", horizontal_alignment="distribute"):
        st.html(f'<div class="cf-logo">{ui.LOGO}<span>Clinique<b>Flow</b></span></div>', width="content")
        if role:
            with st.container(horizontal=True, width="content", gap="small"):
                for nom in MENUS[role]:
                    actif = st.session_state.page == nom
                    if st.button(nom, key=f"menu_{nom}", type="primary" if actif else "secondary"):
                        ui.aller(nom)
            if st.button("Se déconnecter", key="sortir"):
                login.deconnecter()


st.html(ui.CSS)
role = st.session_state.get("role")
st.session_state.setdefault("page", "")
st.session_state.setdefault("patient_id", "P00001")
navigation(role)
if "message" in st.session_state:
    st.toast(st.session_state.pop("message"), icon=":material/check_circle:")

try:
    c = clinique()
    if c.base.medecins.estimated_document_count() == 0:
        st.warning("La base est vide. Lancez d'abord : python generation.py")
    elif not role:
        login.page(c)
    else:
        if role == "Patient":
            st.session_state.patient_id = st.session_state.compte_id
        pages = {**MENUS[role], **PAGES_CACHEES.get(role, {})}
        pages.get(st.session_state.page, next(iter(pages.values())))(c)
except ErreurMetier as err:
    st.error(str(err))
except (WriteError, OperationFailure) as err:
    st.error(f"MongoDB a refusé l'opération : {err.details.get('errmsg', err) if err.details else err}")
except PyMongoError:
    st.error("Connexion à MongoDB impossible. Lancez demarrer_serveurs.bat, attendez 15 secondes, puis rechargez la page.")
