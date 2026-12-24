"""Interface MEDECIN : agenda du jour (A3), consultation, dossier du patient (A4)."""
from datetime import date
from html import escape as e

import streamlit as st

import ui
from donnees_reference import SPECIALITES
from vues.commun import afficher_historique, age


def _formulaire(c, r):
    """Terminer la consultation : statut TERMINE + nouvelle consultation, dans une transaction."""
    _, diagnostics, medicaments = SPECIALITES[r["medecin"]["specialite"]]
    with st.form(f"consult_{r['_id']}"):
        diagnostic = st.selectbox("Diagnostic *", diagnostics, index=None, accept_new_options=True, placeholder="Choisir ou écrire")
        choisis = st.multiselect("Médicaments", medicaments, accept_new_options=True, placeholder="Choisir ou écrire")
        duree = st.number_input("Durée du traitement (jours)", 1, 365, 7)
        notes = st.text_area("Notes", max_chars=500)
        if st.form_submit_button("Terminer la consultation", type="primary", icon=":material/check:", width="stretch"):
            c.terminer_consultation(r["_id"], diagnostic or "", [{"nom": m, "duree_jours": int(duree)} for m in choisis], notes)
            ui.message("Consultation enregistrée")
            st.rerun()
    if st.button("Patient absent", key=f"abs_{r['_id']}", width="stretch", icon=":material/person_off:"):
        c.marquer_absent(r["_id"])
        ui.message("Patient marqué absent")
        st.rerun()


def agenda(c):
    ui.hero("Agenda du jour", "Vos rendez-vous, avec les allergies de chaque patient.", "medecins")
    a, b = st.columns([2, 1])
    medecin_id = st.session_state.compte_id
    moi = c.medecin(medecin_id)
    a.html(ui.personne(moi["nom"], moi["specialite"]))
    d = b.date_input("Jour", date.today(), format="DD/MM/YYYY")
    liste = c.agenda_du_jour(medecin_id, d)
    ouverts = [r for r in liste if r["statut"] in ("CONFIRME", "EN_ATTENTE")]
    k1, k2, k3 = st.columns(3)
    with k1:
        ui.chiffre("m1", "calendrier", len(liste), "Rendez-vous")
    with k2:
        ui.chiffre("m2", "patients", len(ouverts), "À voir")
    with k3:
        ui.chiffre("m3", "coeur", sum(r["statut"] == "TERMINE" for r in liste), "Consultations terminées")
    gauche, droite = st.columns([1.9, 1], gap="medium")
    with gauche, st.container(key="carte_agenda"):
        ui.titre(ui.date_fr(d))
        if liste:
            ui.tableau(["Heure", "Patient", "Motif", "Allergies", "Statut"], [[
                f"<b>{r['heure']}</b>", ui.personne(r["patient"]["nom"], r["telephone"], 38), e(r.get("motif", "")),
                ui.etiquettes(r["allergies"], "rouge"), ui.badge(r["statut"])] for r in liste])
        else:
            st.info("Aucun rendez-vous ce jour-là.")
    with droite, st.container(key="carte_consultation"):
        ui.titre("Consultation")
        if d > date.today():
            st.info("La consultation se remplit le jour du rendez-vous.")
        elif not ouverts:
            st.info("Aucun patient à voir.")
        else:
            par_id = {r["_id"]: r for r in ouverts}
            choix = st.selectbox("Patient", list(par_id), format_func=lambda i: f"{par_id[i]['heure']} · {par_id[i]['patient']['nom']}")
            _formulaire(c, par_id[choix])


def _mes_patients(c):
    """Un medecin ne choisit que parmi les patients qui ont un rendez-vous avec lui."""
    liste = c.base.rendez_vous.aggregate([
        {"$match": {"medecin._id": st.session_state.compte_id}},
        {"$group": {"_id": "$patient._id", "nom": {"$first": "$patient.nom"}}},
        {"$sort": {"nom": 1}}])
    noms = {p["_id"]: f"{p['nom']} · {p['_id']}" for p in liste}
    return st.selectbox("Mes patients", list(noms), format_func=noms.get)


def dossier(c):
    ui.hero("Dossier patient", "Informations et historique des consultations.", "profil")
    with st.container(key="carte_choix"):
        patient_id = _mes_patients(c)
    if patient_id:
        p = c.patient(patient_id)
        gauche, droite = st.columns([1, 2.6], gap="medium")
        with gauche, st.container(key="carte_fiche"):
            st.html(ui.personne(p["nom"], p["_id"], 58))
            ui.details([("Âge", f"{age(p)} ans"), ("Sexe", "Femme" if p["sexe"] == "F" else "Homme"),
                        ("Téléphone", p["telephone"]), ("Ville", p["ville"])])
            st.html("<b>Allergies</b><br>" + ui.etiquettes(p["allergies"], "rouge"))
        with droite, st.container(key="carte_dossier"):
            afficher_historique(c, patient_id)
