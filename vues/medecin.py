"""Interface MEDECIN : agenda du jour (A3) et de la semaine, consultation, dossier du patient (A4)."""
from datetime import date, datetime, timedelta
from html import escape as e

import streamlit as st

import ui
from donnees_reference import SPECIALITES
from vues.commun import afficher_historique, age


def _saisie(specialite, cle, ancienne=None):
    """Champs d'une consultation, avec une duree par medicament. Sert a creer et a corriger."""
    _, diagnostics, medicaments = SPECIALITES[specialite]
    ancienne = ancienne or {"diagnostic": None, "medicaments": [], "notes": ""}
    durees = {m["nom"]: m["duree_jours"] for m in ancienne["medicaments"]}
    d = ancienne["diagnostic"]
    options = list(diagnostics) + ([d] if d and d not in diagnostics else [])
    diagnostic = st.selectbox("Diagnostic *", options, index=options.index(d) if d else None,
                              accept_new_options=True, placeholder="Choisir ou écrire", key=f"diag_{cle}")
    choisis = st.multiselect("Médicaments", list(dict.fromkeys([*medicaments, *durees])), default=list(durees),
                             accept_new_options=True, placeholder="Choisir ou écrire", key=f"meds_{cle}")
    traitement = [{"nom": m, "duree_jours": int(st.number_input(
        f"Durée de {m} (jours)", 1, 365, int(durees.get(m, 7)), key=f"duree_{cle}_{m}"))} for m in choisis]
    notes = st.text_area("Notes", ancienne["notes"], max_chars=500, key=f"notes_{cle}")
    return diagnostic or "", traitement, notes


def _formulaire(c, r):
    """Terminer la consultation : statut TERMINE + nouvelle consultation, dans une transaction."""
    medecin_id = st.session_state.compte_id
    saisie = _saisie(r["medecin"]["specialite"], r["_id"])
    if st.button("Terminer la consultation", key=f"fin_{r['_id']}", type="primary",
                 icon=":material/check:", width="stretch"):
        c.terminer_consultation(r["_id"], medecin_id, *saisie)
        ui.message("Consultation enregistrée")
        st.rerun()
    with st.popover("Patient absent", width="stretch", icon=":material/person_off:"):
        st.write(f"Marquer {r['patient']['nom']} absent au rendez-vous de {r['heure']} ? "
                 "Cette action est définitive.")
        if st.button("Oui, marquer absent", key=f"abs_{r['_id']}", type="primary"):
            c.marquer_absent(r["_id"], medecin_id)
            ui.message("Patient marqué absent")
            st.rerun()


def _commence(r):
    return datetime.combine(r["date"].date(), datetime.strptime(r["heure"], "%H:%M").time()) <= datetime.now()


def _jour(c, medecin_id, d):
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
        commences = [r for r in ouverts if _commence(r)]
        if not ouverts:
            st.info("Aucun patient à voir.")
        elif not commences:
            st.info(f"La consultation pourra être remplie à partir du {ui.date_fr(d, court=True)} "
                    f"à {ouverts[0]['heure']}.")
        else:
            par_id = {r["_id"]: r for r in commences}
            choix = st.selectbox("Patient", list(par_id),
                                 format_func=lambda i: f"{par_id[i]['heure']} · {par_id[i]['patient']['nom']}")
            _formulaire(c, par_id[choix])


def _semaine(c, medecin_id, d):
    lundi = d - timedelta(days=d.weekday())
    liste = c.rdv_semaine(medecin_id, lundi, ["EN_ATTENTE", "CONFIRME", "TERMINE", "ABSENT"])
    with st.container(key="carte_semaine"):
        ui.titre(f"Semaine du {ui.date_fr(lundi)} : {len(liste)} rendez-vous")
        par_jour = {}
        for r in liste:
            par_jour.setdefault(r["date"].date(), []).append(r)
        for i in range(7):
            j = lundi + timedelta(days=i)
            if j not in par_jour:
                continue
            st.markdown(f"**{ui.date_fr(j)}** ({len(par_jour[j])})")
            ui.tableau(["Heure", "Patient", "Motif", "Statut"], [[
                f"<b>{r['heure']}</b>", e(r["patient"]["nom"]), e(r.get("motif", "")), ui.badge(r["statut"])]
                for r in par_jour[j]])
        if not liste:
            st.info("Aucun rendez-vous cette semaine.")


def agenda(c):
    ui.hero("Mon agenda", "Vos rendez-vous du jour ou de la semaine.", "medecins")
    medecin_id = st.session_state.compte_id
    moi = c.medecin(medecin_id)
    a, b, x = st.columns([2, 1, 1], vertical_alignment="bottom")
    a.html(ui.personne(moi["nom"], moi["specialite"]))
    vue = b.segmented_control("Vue", ["Jour", "Semaine"], default="Jour", key="vue_agenda") or "Jour"
    d = x.date_input("Date", date.today(), format="DD/MM/YYYY")
    (_jour if vue == "Jour" else _semaine)(c, medecin_id, d)


def _corriger(c, patient_id, medecin_id):
    miennes = {str(x["_id"]): x for x in c.historique_patient(patient_id, medecin_id=medecin_id)}
    if not miennes:
        return
    with st.container(key="carte_correction"):
        ui.titre("Corriger une consultation")
        choix = st.selectbox("Consultation", list(miennes), index=None, placeholder="Choisir une consultation",
                             format_func=lambda i: f"{ui.date_fr(miennes[i]['date'], court=True)} · {miennes[i]['diagnostic']}",
                             key=f"corr_{patient_id}")
        if not choix:
            return
        x = miennes[choix]
        modifications = x.get("modifications", [])
        if modifications:
            st.caption(f"Corrigée {len(modifications)} fois, la dernière le "
                       f"{ui.date_fr(modifications[-1]['le'], court=True)}.")
        saisie = _saisie(x["specialite"], f"{choix}_{len(modifications)}", x)
        if st.button("Enregistrer la correction", key=f"ok_{choix}", type="primary", icon=":material/save:"):
            c.modifier_consultation(x, medecin_id, *saisie)
            ui.message("Consultation corrigée, ancienne version conservée")
            st.rerun()


def dossier(c):
    ui.hero("Dossier patient", "Informations et historique de vos consultations.", "profil")
    medecin_id = st.session_state.compte_id
    with st.container(key="carte_choix"):
        noms = {p["_id"]: f"{p['nom']} · {p['_id']}" for p in c.mes_patients(medecin_id)}
        patient_id = st.selectbox("Mes patients", list(noms), format_func=noms.get)
    if patient_id:
        p = c.patient(patient_id)
        gauche, droite = st.columns([1, 2.6], gap="medium")
        with gauche, st.container(key="carte_fiche"):
            st.html(ui.personne(p["nom"], p["_id"], 58))
            ui.details([("Âge", f"{age(p)} ans"), ("Sexe", "Femme" if p["sexe"] == "F" else "Homme"),
                        ("Téléphone", p["telephone"]), ("Ville", p["ville"])])
            st.html("<b>Allergies</b><br>" + ui.etiquettes(p["allergies"], "rouge"))
        with droite:
            with st.container(key="carte_dossier"):
                afficher_historique(c, patient_id, medecin_id)
            _corriger(c, patient_id, medecin_id)
