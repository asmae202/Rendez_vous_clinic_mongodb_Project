"""Interface SECRETAIRE : planning, prise de rendez-vous (A1, A2), patients."""
from datetime import date, timedelta
from html import escape as e

import streamlit as st

import ui
from donnees_reference import ALLERGIES, SPECIALITES, VILLES
from schema import APRES_MIDI, MATIN
from vues.commun import age, choisir_creneau, choisir_patient


def _grille(rdvs, lundi):
    """Planning de la semaine, du lundi au samedi."""
    par_case = {}
    for r in rdvs:
        par_case.setdefault((r["date"].weekday(), r["heure"]), []).append(r)
    h = '<div class="cf-scroll"><div class="cf-w"><div class="h"></div>'
    for j in range(6):
        d = lundi + timedelta(days=j)
        h += f'<div class="j{" on" if d == date.today() else ""}">{ui.JOURS[j][:3].capitalize()}<br>{d.day:02d}/{d.month:02d}</div>'
    for heure in MATIN + APRES_MIDI:
        h += f'<div class="h">{heure}</div>'
        for j in range(6):
            fermee = " class='f'" if j == 5 and heure in APRES_MIDI else ""
            h += f"<div{fermee}>" + "".join(
                f'<div class="cf-ev {ui.STATUTS[r["statut"]][1]}" title="{e(r["patient"]["nom"])} : {ui.STATUTS[r["statut"]][0]}">'
                f'{e(r["patient"]["nom"])}</div>' for r in par_case.get((j, heure), [])) + "</div>"
    return h + "</div></div>"


def planning(c):
    ui.hero("Rendez-vous", "Gérez et planifiez les rendez-vous de la clinique.", "reservation")
    gauche, droite = st.columns([1, 3.4], gap="medium")
    with gauche, st.container(key="carte_filtres"):
        ui.titre("Filtres")
        noms = {m["_id"]: f"{m['nom']} · {m['specialite']}" for m in c.medecins()}
        medecin_id = st.selectbox("Médecin", list(noms), format_func=noms.get)
        d = st.date_input("Semaine du", date.today(), format="DD/MM/YYYY")
        statuts = st.multiselect("Statuts", list(ui.STATUTS), default=[s for s in ui.STATUTS if s != "ANNULE"],
                                 format_func=lambda s: ui.STATUTS[s][0])
        st.html("".join(ui.badge(s) for s in ui.STATUTS))
    lundi = d - timedelta(days=d.weekday())
    with droite, st.container(key="carte_planning"):
        fin = lundi + timedelta(days=5)
        ui.titre(f"Du {lundi.day} {ui.MOIS[lundi.month - 1]} au {fin.day} {ui.MOIS[fin.month - 1]} {fin.year}")
        st.html(_grille(c.rdv_semaine(medecin_id, lundi, statuts), lundi))
    with st.container(key="carte_attente"):
        ui.titre(f"Demandes à confirmer ({c.nb_en_attente()})")
        attente = c.rdv_en_attente()
        if not attente:
            st.info("Aucune demande en attente.")
        for r in attente:
            x, y, z, a, b = st.columns([2, 2.2, 1.9, 1.1, 1.1], vertical_alignment="center")
            x.html(ui.personne(r["patient"]["nom"], r["patient"]["_id"], 38))
            y.html(f"<b>{e(r['medecin']['nom'])}</b><br>{e(r['medecin']['specialite'])}")
            z.html(f"{ui.date_fr(r['date'])}<br><b>{r['heure']}</b>")
            if a.button("Confirmer", key=f"ok_{r['_id']}", type="primary", width="stretch"):
                c.confirmer_rdv(r["_id"])
                ui.message("Rendez-vous confirmé")
                st.rerun()
            if b.button("Refuser", key=f"non_{r['_id']}", width="stretch"):
                c.annuler_rdv(r["_id"])
                ui.message("Demande refusée, créneau libéré")
                st.rerun()


def nouveau_rdv(c):
    ui.hero("Nouveau rendez-vous", "Le créneau et le rendez-vous sont enregistrés ensemble, dans une transaction.", "reservation")
    gauche, droite = st.columns([1, 1], gap="medium")
    with gauche, st.container(key="carte_qui"):
        ui.titre("Patient et médecin")
        patient_id = choisir_patient(c, "sec")
        specialite = st.selectbox("Spécialité", list(SPECIALITES))
        noms = {m["_id"]: m["nom"] for m in c.medecins(specialite)}
        medecin_id = st.selectbox("Médecin", list(noms), format_func=noms.get, placeholder="Aucun médecin actif")
        motif = st.text_input("Motif", max_chars=200)
    with droite, st.container(key="carte_quand"):
        ui.titre("Date et créneau")
        d, heure = choisir_creneau(c, medecin_id, "sec") if medecin_id else (None, None)
        if st.button("Enregistrer le rendez-vous", type="primary", icon=":material/check:", width="stretch",
                     disabled=not (patient_id and heure)):
            rdv = c.prendre_rdv(patient_id, medecin_id, d, heure, motif)
            ui.message(f"Rendez-vous {rdv['_id']} enregistré : {rdv['patient']['nom']}, {ui.date_fr(d, True)} à {heure}")
            st.rerun()


def patients(c):
    ui.hero("Patients", "Gestion des patients de la clinique.", "patients")
    a, b, d = st.columns([2.4, 1.5, 1.2], vertical_alignment="bottom")
    texte = a.text_input("Rechercher un patient", placeholder="Nom ou numéro")
    sexe = b.segmented_control("Afficher", ["Tous", "Femmes", "Hommes"], default="Tous")
    with d.popover("Nouveau patient", icon=":material/add:", type="primary", width="stretch"), st.form("form_patient", clear_on_submit=True):
        nom = st.text_input("Nom complet *")
        genre = st.radio("Sexe", ["F", "M"], horizontal=True)
        naissance = st.date_input("Date de naissance", date(1995, 1, 1), min_value=date(1915, 1, 1), max_value=date.today(), format="DD/MM/YYYY")
        tel = st.text_input("Téléphone *", placeholder="+212 6 ...")
        ville = st.selectbox("Ville", VILLES)
        allergies = st.multiselect("Allergies", ALLERGIES)
        if st.form_submit_button("Enregistrer", type="primary", width="stretch"):
            id_ = c.ajouter_patient(nom, genre, naissance, tel, ville, allergies)
            ui.message(f"Patient {id_} ajouté")
            st.rerun()
    recherche = (texte, sexe)
    if st.session_state.get("recherche_patients") != recherche:      # nouvelle recherche : retour page 1
        st.session_state.update(recherche_patients=recherche, page_patients=0)
    page = st.session_state.page_patients
    liste, total = c.chercher_patients(texte, {"Femmes": "F", "Hommes": "M"}.get(sexe), page)
    with st.container(key="carte_patients"):
        if liste:
            ui.tableau(["Patient", "Âge", "Téléphone", "Ville", "Allergies"], [[
                ui.personne(p["nom"], p["_id"], 38), f"{age(p)} ans", e(p["telephone"]), e(p["ville"]),
                ui.etiquettes(p["allergies"], "rouge")] for p in liste])
        else:
            st.info("Aucun patient trouvé.")
        x, y, z = st.columns([4, 1, 1], vertical_alignment="center")
        x.caption(f"{ui.nombre(total)} patients · page {page + 1} sur {max(1, -(-total // 8))}")
        if y.button("Précédent", disabled=page == 0, width="stretch"):
            st.session_state.page_patients -= 1
            st.rerun()
        if z.button("Suivant", disabled=(page + 1) * 8 >= total, width="stretch"):
            st.session_state.page_patients += 1
            st.rerun()
