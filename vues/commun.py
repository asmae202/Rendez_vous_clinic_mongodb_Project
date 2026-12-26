"""Elements partages par plusieurs interfaces."""
from datetime import date, timedelta
from html import escape as e

import streamlit as st

import ui


def choisir_creneau(c, medecin_id, cle):
    """Choix de la date puis d'un creneau libre (acces A1). Renvoie (date, heure ou None)."""
    d = st.date_input("1. Choisissez une date", date.today() + timedelta(days=1), min_value=date.today(),
                      max_value=date.today() + timedelta(days=60), format="DD/MM/YYYY", key=f"date_{cle}")
    libres = c.creneaux_libres(medecin_id, d)
    if not libres:
        st.info("Aucun créneau libre ce jour-là. Essayez une autre date (la clinique est fermée le dimanche).")
        return d, None
    heure = st.pills(f"2. Choisissez un créneau ({len(libres)} libres)", libres, key=f"heure_{cle}_{medecin_id}_{d}")
    return d, heure


def choisir_patient(c, cle):
    """Recherche d'un patient par nom ou numero. Renvoie son _id ou None."""
    texte = st.text_input("Rechercher un patient", placeholder="Nom ou numéro (ex. Salma Benali, P00001)", key=f"rech_{cle}")
    trouves, total = c.chercher_patients(texte, taille=30)
    if not trouves:
        st.info("Aucun patient trouvé.")
        return None
    noms = {p["_id"]: f"{p['nom']} · {p['_id']} · {p['telephone']}" for p in trouves}
    return st.selectbox(f"Patient ({ui.nombre(total)} trouvés)", list(noms), format_func=noms.get, key=f"pat_{cle}")


def age(p):
    n, j = p["date_naissance"], date.today()
    return j.year - n.year - ((j.month, j.day) < (n.month, n.day))


def afficher_historique(c, patient_id, medecin_id=None):
    """A4 : historique des consultations (d'un seul medecin si medecin_id est donne)."""
    liste = c.historique_patient(patient_id, medecin_id=medecin_id)
    ui.titre(f"Historique des consultations ({len(liste)})")
    if not liste:
        st.info("Aucune consultation pour le moment.")
        return
    ui.tableau(["Date", "Médecin", "Diagnostic", "Médicaments", "Notes"], [[
        ui.date_fr(x["date"], court=True), ui.personne(x["medecin"]["nom"], x["specialite"], 36), f"<b>{e(x['diagnostic'])}</b>",
        ui.etiquettes([f"{m['nom']} · {m['duree_jours']} j" for m in x["medicaments"]], "bleu", "Aucun"), e(x["notes"])] for x in liste])
