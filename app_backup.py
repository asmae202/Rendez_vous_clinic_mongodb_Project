"""FRONTEND : application Streamlit CliniqueFlow, avec 4 interfaces (E7).
Lancement : python -m streamlit run app.py
"""
import streamlit as st
from pymongo.errors import OperationFailure, PyMongoError, WriteError

import ui
from services import Clinique, ErreurMetier
from vues import admin, login, medecin, notifications, parametres, patient, secretaire, specialites

st.set_page_config(page_title="CliniqueFlow", page_icon=":material/ecg_heart:", layout="wide",
                   initial_sidebar_state="collapsed")

# role : {page du menu : fonction qui l'affiche}
MENUS = {
    "Patient": {"Accueil": patient.accueil, "Médecins": patient.medecins, "Spécialités": patient.specialites,
                "Mes rendez-vous": patient.mes_rendez_vous, "Mon historique": patient.historique},
   "Secrétaire": {
    "Dashboard": secretaire.dashboard,
    "Planning": secretaire.planning,
    "Nouveau rendez-vous": secretaire.nouveau_rdv,
    "Patients": secretaire.patients
},
    "Médecin": {"Agenda du jour": medecin.agenda, "Dossier patient": medecin.dossier},
    "Admin": {"Dashboard": admin.dashboard, "Patients": admin.patients, "Médecins": admin.medecins,
              "Rendez-vous": admin.rendez_vous, "Consultations": admin.consultations,
              "Utilisateurs": admin.utilisateurs, "Rapports": admin.rapports},
}
PAGES_CACHEES = {"Patient": {"Réservation": patient.reservation, "Confirmation": patient.confirmation},
                 "Admin": {"Base de données": admin.base_de_donnees, "Activités": admin.activites,
                           "Notifications": notifications.page, "Paramètres": parametres.page, "Spécialités": specialites.page}}


@st.cache_resource
def clinique():
    return Clinique()


def pages_personnalisees(base, role):
    """Construit les pages accessibles à un rôle personnalisé."""
    from vues import admin_utilisateurs
    mapping = {
        "Patients": admin.patients,
        "Médecins": admin.medecins,
        "Spécialités": specialites.page,
        "Rendez-vous": admin.rendez_vous,
        "Consultations": admin.consultations,
        "Rapports": admin.rapports,
        "Paramètres": parametres.page,
    }
    selection = parametres._lire(base, "permissions").get(role,
        parametres.roles_personnalises(base).get(role, {}).get("modules", []))
    return {nom: mapping[nom] for nom in selection if nom in mapping}


def menus_role(base, role):
    if role in MENUS:
        return parametres.menu_autorise(base, role, MENUS[role])
    return parametres.menu_autorise(base, role, pages_personnalisees(base, role))


def navigation(role):
    with st.container(key="nav", horizontal=True, vertical_alignment="center", horizontal_alignment="distribute"):
        st.html(f'<div class="cf-logo">{ui.LOGO}<span>Clinique<b>Flow</b></span></div>', width="content")
        if role:
            with st.container(horizontal=True, width="content", gap="small"):
                try:
                    visibles = menus_role(clinique().base, role)
                except PyMongoError:
                    visibles = MENUS.get(role, {})
                for nom in visibles:
                    actif = st.session_state.page == nom
                    if st.button(nom, key=f"menu_{role}_{nom}", type="primary" if actif else "secondary"):
                        ui.aller(nom)
            if st.button("Se déconnecter", key="sortir"):
                login.deconnecter()


st.html(ui.CSS)
role = st.session_state.get("role")
st.session_state.setdefault("page", "")
st.session_state.setdefault("patient_id", "P00001")
if role != "Admin":                 # l'admin a sa propre barre (avec notifications)
    navigation(role)
if role in ("Patient", "Médecin"):
    try:
        notifications.cloche_compte(clinique())
    except PyMongoError:
        pass                        # l'erreur de connexion est affichee plus bas
if "message" in st.session_state:
    st.toast(st.session_state.pop("message"), icon=":material/check_circle:")

try:
    c = clinique()
    specialites.synchroniser(c.base)
    if c.base.medecins.estimated_document_count() == 0:
        st.warning("La base est vide. Lancez d'abord : python generation.py")
    elif not role:
        login.page(c)
    else:
        if role == "Patient":
            st.session_state.patient_id = st.session_state.compte_id
        if role == "Admin":
            admin.barre(c, list(MENUS[role]))
        pages = ({**menus_role(c.base, role), **PAGES_CACHEES.get(role, {})}
                 if role in MENUS else menus_role(c.base, role))
        if not pages:
            st.info("Aucun module n'est autorisé pour votre rôle. Contactez l'administrateur.")
        else:
            pages.get(st.session_state.page, next(iter(pages.values())))(c)
except ErreurMetier as err:
    st.error(str(err))
except (WriteError, OperationFailure) as err:
    st.error(f"MongoDB a refusé l'opération : {err.details.get('errmsg', err) if err.details else err}")
except PyMongoError:
    st.error("Connexion à MongoDB impossible. Lancez demarrer_serveurs.bat, attendez 15 secondes, puis rechargez la page.")
