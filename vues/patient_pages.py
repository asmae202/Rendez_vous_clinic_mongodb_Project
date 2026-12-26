"""Pages patient : accueil, specialites et profil."""
import hmac
from datetime import date, datetime
from html import escape as e

import streamlit as st

import ui
from donnees_reference import SPECIALITES
from services import ErreurMetier
from vues.login import hacher

ICONES = {
    "Cardiologie": '<path d="M12 20C5 15 3 12 3 8.5a4.7 4.7 0 0 1 9-2 4.7 4.7 0 0 1 9 2c0 3.500-2 6.500-9 11.500Z"/><path d="M4 12h4l2-3 3 6 2-3h4"/>',
    "Dermatologie": '<path d="M3 15h18M3 19h18M8 15c0-5 1-9 5-11M14 15c0-3 1-5 3-6"/>',
    "Gynécologie": '<circle cx="12" cy="7" r="3.5"/><path d="M5 21c0-5 3-8 7-8s7 3 7 8"/><circle cx="12" cy="18" r="2"/>',
    "Orthopédie": '<path d="M8 16l8-8M8 16a2.5 2.5 0 1 1-3-1 2.500 2.500 0 1 1 3-2M16 8a2.500 2.500 0 1 1 3 1 2.500 2.500 0 1 1-3 2"/>',
    "Ophtalmologie": '<path d="M2 12s4-6 10-6 10 6 10 6-4 6-10 6S2 12 2 12Z"/><circle cx="12" cy="12" r="3"/>',
    "ORL": '<path d="M7 9a5.500 5.500 0 0 1 11 0c0 4-4 4-4 8a3.500 3.500 0 0 1-6 2M10 10a2.500 2.500 0 0 1 5 0c0 2-2 2-2 4"/>',
    "Gastro-entérologie": '<path d="M9 3v5c0 3 6 1 6 5s-3 7-7 6-4-5-1-5 3 2 6 0"/>',
    "Neurologie": '<path d="M12 5a3 3 0 0 0-6 1 3 3 0 0 0-2 5 3.500 3.500 0 0 0 3 6 3 3 0 0 0 5 1Zm0 0a3 3 0 0 1 6 1 3 3 0 0 1 2 5 3.500 3.500 0 0 1-3 6 3 3 0 0 1-5 1"/>',
}
STETHO = '<path d="M6 3H4v6a5 5 0 0 0 10 0V3h-2M9 14v2a5 5 0 0 0 10 0v-2"/><circle cx="19" cy="11.5" r="2.2"/>'
GROUPES = ["Non renseigné", "A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-"]


def accueil(c):
    pid = st.session_state.patient_id
    p = c.patient(pid)
    ui.hero(f"Bonjour, {e(p['nom']).replace('$', '&#36;')}",
            f"{ui.date_fr(date.today())}<br><span class='cf-b gris'>Patient {pid} · {e(p['ville'])}</span>", "accueil")
    rdv = c.rdv_du_patient(pid, limite=100)
    for col, args in zip(st.columns(3), [
            ("a", "calendrier", len(rdv), "RDV à venir"),
            ("b", "patients", sum(r["statut"] == "EN_ATTENTE" for r in rdv), "En attente"),
            ("c", "coeur", len(c.historique_patient(pid)), "Consultations passées")]):
        with col:
            ui.chiffre(*args)
    with st.container(key="carte_prochains"):
        ui.titre(f"Mes prochains rendez-vous ({len(rdv)})")
        if not rdv:
            st.info("Aucun rendez-vous à venir.")
        for r in rdv[:5]:
            a, b, s, p_, t, d = st.columns([1.5, 2, 1.6, 1, 1.1, 1], vertical_alignment="center")
            a.write(f"{ui.date_fr(r['date'], True)} · {r['heure']}")
            b.html(ui.personne(r["medecin"]["nom"], "", 36))
            s.write(r["medecin"]["specialite"])
            p_.html('<span class="cf-b rouge">Urgente</span>' if r.get("priorite") == "URGENTE" else "-")
            t.html(ui.badge(r["statut"]))
            with d.popover("Détail"):
                ui.details([("Numéro", r["_id"]), ("Motif", r.get("motif") or "Non précisé")])
        if st.button("Prendre un rendez-vous", type="primary"):
            ui.aller("Spécialités")


def specialites(c):
    ui.hero("Nos spécialités", "Découvrez nos domaines de soins et réservez rapidement.", "specialites")
    noms = list(SPECIALITES)
    for debut in range(0, len(noms), 4):
        for i, (col, nom) in enumerate(zip(st.columns(4), noms[debut:debut + 4]), debut):
            dessin = ('<circle cx="12" cy="12" r="20" fill="#e2f6ed"/><g fill="none" stroke="#0b8a5c" '
                      f'stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">{ICONES.get(nom, STETHO)}</g>')
            with col, st.container(key=f"carte_spec_{i}"):
                st.html(f'<div style="text-align:center">{ui.image_svg(dessin, "-8 -8 40 40", 64, 64)}'
                        f'<div style="font-weight:750;margin-top:.5rem">{nom}</div>'
                        f'<div style="color:#56617a;font-size:.9rem;min-height:2.6em">{SPECIALITES[nom][0]}</div></div>')
                if st.button("Voir médecins", key=f"voir_{i}", width="stretch"):
                    ui.aller("Médecins", filtre_specialite=nom)


def profil(c):
    pid = st.session_state.patient_id
    p = c.patient(pid)
    ui.titre("Mon profil")
    with st.container(key="carte_entete"):
        st.html(ui.personne(p["nom"], f"Patient {pid} · {p['ville']}", 80))
    infos, sante, securite = st.tabs(["Informations personnelles", "Fiche santé & Urgence", "Sécurité & Mot de passe"])
    with infos, st.container(key="carte_infos"), st.form("infos"):
        st.text_input("Nom complet", p["nom"], disabled=True)
        st.text_input("Numéro de patient", pid, disabled=True)
        tel = st.text_input("Téléphone", p.get("telephone", ""))
        email = st.text_input("Email", p.get("email", ""))
        ville = st.text_input("Ville", p.get("ville", ""))
        adresse = st.text_input("Adresse", p.get("adresse", ""))
        if st.form_submit_button("Enregistrer les modifications", type="primary"):
            naissance = p.get("date_naissance") or datetime(2000, 1, 1)
            c.modifier_patient(pid, nom=p["nom"], telephone=tel, ville=ville, email=email, naissance=naissance)
            c.base.patients.update_one({"_id": pid}, {"$set": {"adresse": adresse.strip()}})
            ui.message("Profil enregistré")
            st.rerun()
    with sante, st.container(key="carte_sante"):
        st.html("<b>Allergies</b><br>" + ui.etiquettes(p.get("allergies", []), "rouge", "Aucune allergie déclarée"))
        urgence = p.get("contact_urgence", {})
        with st.form("sante"):
            groupe = st.selectbox("Groupe sanguin", GROUPES, index=GROUPES.index(p.get("groupe_sanguin", GROUPES[0])))
            nom = st.text_input("Contact en cas d'urgence (nom et lien)", urgence.get("nom", ""))
            numero = st.text_input("Téléphone du contact", urgence.get("telephone", ""))
            if st.form_submit_button("Enregistrer", type="primary"):
                c.base.patients.update_one({"_id": pid}, {"$set": {
                    "groupe_sanguin": groupe, "contact_urgence": {"nom": nom.strip(), "telephone": numero.strip()}}})
                ui.message("Fiche santé enregistrée")
                st.rerun()
    with securite, st.container(key="carte_securite"), st.form("mdp", clear_on_submit=True):
        ancien = st.text_input("Mot de passe actuel", type="password")
        nouveau = st.text_input("Nouveau mot de passe (8 caractères minimum)", type="password")
        encore = st.text_input("Confirmer le nouveau mot de passe", type="password")
        if st.form_submit_button("Changer le mot de passe", type="primary"):
            compte = c.base.comptes.find_one({"_id": pid})
            if not compte or not hmac.compare_digest(hacher(ancien, compte["sel"]), compte["hash"]):
                raise ErreurMetier("Le mot de passe actuel est incorrect.")
            if nouveau != encore:
                raise ErreurMetier("Les deux mots de passe ne sont pas identiques.")
            c.changer_mot_de_passe(pid, nouveau)
            st.success("Mot de passe modifié.")
