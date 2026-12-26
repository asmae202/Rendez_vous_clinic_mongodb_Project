"""FRONTEND : application Streamlit CliniqueFlow, avec 4 interfaces (E7).
Lancement : python -m streamlit run app.py
"""
import streamlit as st
from pymongo.errors import OperationFailure, PyMongoError, WriteError

import audit
import permissions
import ui
from services import Clinique, ErreurMetier
from vues import (admin, login, medecin, notifications, parametres, patient, patient_pages, secretaire,
                  securite, specialites)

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
    "Admin": {"Dashboard": admin.dashboard, "Patients": admin.patients, "Médecins": admin.medecins,
              "Rendez-vous": admin.rendez_vous, "Consultations": admin.consultations,
              "Utilisateurs": admin.utilisateurs, "Rapports": admin.rapports},
}
PAGES_CACHEES = {"Patient": {"Médecins": patient.medecins, "Réservation": patient.reservation, "Confirmation": patient.confirmation},
                 "Admin": {"Base de données": admin.base_de_donnees, "Activités": admin.activites,
                           "Notifications": notifications.page, "Paramètres": parametres.page, "Spécialités": specialites.page}}


@st.cache_resource
def clinique():
    c = Clinique()
    permissions.initialiser(c.base)
    audit.initialiser(c.base)
    return c


# page du menu -> (module, action) exige ; une page absente d'ici est libre
ACCES = {
    "Patient": {"Mes rendez-vous": ("rendez_vous", "view"), "Mon historique": ("consultations", "view"),
                "Réservation": ("rendez_vous", "create"), "Confirmation": ("rendez_vous", "create")},
    "Secrétaire": {"Dashboard": ("rendez_vous", "view"), "Planning": ("rendez_vous", "view"),
                   "Nouveau rendez-vous": ("rendez_vous", "create"), "Patients": ("patients", "view")},
    "Médecin": {"Tableau de bord": ("rendez_vous", "view"), "Mon agenda": ("rendez_vous", "view"),
                "Comptes rendus": ("consultations", "view"), "Dossiers patients": ("consultations", "view")},
}


def pages_modules(base, role):
    """Pages de gestion ajoutees selon les permissions (jamais pour un patient)."""
    natifs = {module for module, _ in ACCES.get(role, {}).values()}
    resultat = {}
    for module, nom, fonction in (
            ("patients", "Patients", admin.patients), ("medecins", "Médecins", admin.medecins),
            ("medecins", "Spécialités", specialites.page), ("rendez_vous", "Rendez-vous", admin.rendez_vous),
            ("consultations", "Consultations", admin.consultations), ("rapports", "Rapports", admin.rapports),
            ("parametres", "Paramètres", parametres.page)):
        # un role systeme ne recoit une page de gestion que s'il peut aussi creer ou modifier
        actions = ("view",) if role not in MENUS or module in ("rapports", "parametres") else ("create", "edit")
        if module not in natifs and permissions.peut(base, role, module) \
                and any(permissions.peut(base, role, module, a) for a in actions):
            resultat[nom] = fonction
    return resultat


def autorisees(base, role, pages):
    regles = ACCES.get(role, {})
    return {nom: f for nom, f in pages.items() if nom not in regles or permissions.peut(base, role, *regles[nom])}


def menus_role(base, role):
    if role == "Admin":
        return MENUS[role]
    pages = autorisees(base, role, MENUS.get(role, {}))
    if role != "Patient":
        pages.update(pages_modules(base, role))
    return pages


def navigation(role):
    with st.container(key="nav", horizontal=True, vertical_alignment="center", horizontal_alignment="distribute"):
        st.html(f'<div class="cf-logo">{ui.LOGO}<span>Clinique<b>Flow</b></span></div>', width="content")
        if role:
            with st.container(horizontal=True, width="content", gap="small"):
                try:
                    visibles = menus_role(clinique().base, role)
                except PyMongoError:
                    visibles = {}
                for nom in visibles:
                    actif = st.session_state.page == nom
                    if st.button(nom, key=f"menu_{role}_{nom}", type="primary" if actif else "secondary"):
                        ui.aller(nom)
            if st.button("Se déconnecter", key="sortir"):
                login.deconnecter()


st.html(ui.CSS)
role = st.session_state.get("role")
if role:     # role et activation relus dans MongoDB a chaque requete
    try:
        compte = clinique().base.comptes.find_one({"_id": st.session_state.compte_id})
    except PyMongoError:
        pass                        # l'erreur de connexion est affichee plus bas
    else:
        if not compte or not compte.get("actif", True):
            login.deconnecter()
        role = st.session_state.role = compte.get("role", "Patient")
st.session_state.setdefault("page", "")
if st.session_state.page not in ("Dossiers patients", "Mon historique"):
    st.session_state.pop("audit_dossier", None)
st.session_state.setdefault("patient_id", "P00001")
if role != "Admin":                 # l'admin a sa propre barre (avec notifications)
    navigation(role)
if role in ("Patient", "Médecin", "Secrétaire"):
    try:
        notifications.cloche_compte(clinique())
    except PyMongoError:
        pass                        # l'erreur de connexion est affichee plus bas
if "message" in st.session_state:
    st.toast(st.session_state.pop("message"), icon=":material/check_circle:")

try:
    c = clinique()
    securite.suivre(c.base)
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
        pages = {**menus_role(c.base, role), **autorisees(c.base, role, PAGES_CACHEES.get(role, {}))}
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

