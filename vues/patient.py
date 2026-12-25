"""Interface PATIENT : trouver un medecin, reserver (A1, A2), consulter son historique (A4)."""
from datetime import date
from html import escape as e

import streamlit as st

import ui
from donnees_reference import SPECIALITES
from vues.commun import afficher_historique, choisir_creneau


def _identite(c):
    """Le patient connecte ne voit que ses propres donnees."""
    p = c.patient(st.session_state.patient_id)
    st.html(ui.personne(p["nom"], f"Patient {p['_id']} · {p['ville']}"))


def _cartes_medecins(c, liste, cle):
    for debut in range(0, len(liste), 3):
        for col, m in zip(st.columns(3), liste[debut:debut + 3]):
            with col, st.container(key=f"carte_{cle}_{m['_id']}"):
                st.html(ui.personne(m["nom"], m["specialite"], 58)
                        + f'<div style="color:#56617a;margin-top:.7rem">{m["experience"]} ans d\'expérience</div>')
                if st.button("Prendre rendez-vous", key=f"res_{cle}_{m['_id']}", type="primary",
                             icon=":material/calendar_add_on:", width="stretch"):
                    ui.aller("Réservation", medecin_id=m["_id"])


def accueil(c):
    ui.hero("Réservez votre rendez-vous médical <em>en quelques clics</em>",
            "Trouvez un médecin, choisissez un créneau disponible et réservez facilement.", "accueil", grand=True)
    with st.container(key="carte_recherche"):
        a, b = st.columns([3, 1], vertical_alignment="bottom")
        choix = a.selectbox("Spécialité", list(SPECIALITES))
        if b.button("Rechercher", type="primary", icon=":material/search:", width="stretch"):
            ui.aller("Médecins", filtre_specialite=choix)
    ui.titre("Nos médecins")
    _cartes_medecins(c, c.medecins()[:3], "acc")


def medecins(c):
    ui.hero("Nos médecins", "Choisissez le médecin qui vous convient.", "medecins")
    options = ["Toutes"] + list(SPECIALITES)
    st.session_state.setdefault("filtre_specialite", "Toutes")
    # On recopie la valeur : Streamlit oublie l'etat d'un champ quand on change de page
    st.session_state.filtre_specialite = st.session_state.filtre_specialite
    choix = st.selectbox("Spécialité", options, key="filtre_specialite")
    liste = c.medecins(None if choix == "Toutes" else choix)
    st.caption(f"{len(liste)} médecin(s)")
    _cartes_medecins(c, liste, "med")


def specialites(c):
    ui.hero("Nos spécialités", "Découvrez nos domaines de soins pour une prise en charge complète.", "specialites")
    noms = list(SPECIALITES)
    for debut in range(0, len(noms), 5):
        for i, (col, nom) in enumerate(zip(st.columns(5), noms[debut:debut + 5]), debut):
            with col, st.container(key=f"carte_spe_{i}", horizontal_alignment="center"):
                st.html(f'<div style="text-align:center">{ui.icone("coeur" if nom == "Cardiologie" else "medecins", 44)}'
                        f'<div style="font-weight:700;margin-top:.4rem">{nom}</div>'
                        f'<div style="color:#56617a;font-size:.9rem;min-height:2.6em">{SPECIALITES[nom][0]}</div></div>')
                if st.button("Voir", key=f"spe_{i}", width="stretch"):
                    ui.aller("Médecins", filtre_specialite=nom)


def reservation(c):
    m = c.medecin(st.session_state.get("medecin_id", "M01"))
    ui.hero("Réservation d'un rendez-vous", "Finalisez votre réservation en quelques étapes.", "reservation")
    zone_etapes = st.empty()
    gauche, droite = st.columns([1.6, 1], gap="medium")
    with gauche, st.container(key="carte_reservation"):
        d, heure = choisir_creneau(c, m["_id"], "patient")
        motif = st.text_area("3. Motif de la consultation", max_chars=200, placeholder="Ex. : contrôle, douleur...")
        priorite = st.radio("4. Priorité", ["NORMALE", "URGENTE"], format_func=str.capitalize, horizontal=True)
    zone_etapes.html('<div class="cf-e"><span class="ok"><i>1</i>Choix du médecin</span><hr>'
                     f'<span class="{"ok" if heure else ""}"><i>2</i>Date et créneau</span><hr><span><i>3</i>Confirmation</span></div>')
    with droite, st.container(key="carte_resume"):
        ui.titre("Détails du rendez-vous")
        st.html(ui.personne(m["nom"], m["specialite"], 58))
        ui.details([("Patient", c.patient(st.session_state.patient_id)["nom"]), ("Date", ui.date_fr(d)),
                    ("Heure", heure or "À choisir")])
        if st.button("Confirmer la réservation", type="primary", icon=":material/check:", width="stretch", disabled=not heure):
            rdv = c.prendre_rdv(st.session_state.patient_id, m["_id"], d, heure, motif, statut="EN_ATTENTE", priorite=priorite)
            ui.aller("Confirmation", dernier_rdv=rdv)
        if st.button("Retour", icon=":material/arrow_back:", width="stretch"):
            ui.aller("Médecins")


def confirmation(c):
    rdv = st.session_state.get("dernier_rdv")
    if not rdv:
        ui.aller("Accueil")
    _, centre, _ = st.columns([1, 2, 1])
    with centre, st.container(key="carte_confirmation"):
        st.html('<div style="text-align:center"><div style="width:70px;height:70px;border-radius:50%;background:#12a150;margin:0 auto .8rem;'
                'display:flex;align-items:center;justify-content:center">' + ui.COCHE + '</div>'
                '<div style="font-size:1.8rem;font-weight:800">Demande enregistrée</div>'
                '<div style="color:#56617a">Votre créneau est réservé. Le secrétariat doit encore confirmer le rendez-vous.</div></div>')
        st.html(ui.personne(rdv["medecin"]["nom"], rdv["medecin"]["specialite"], 52))
        ui.details([("Numéro", rdv["_id"]), ("Date", ui.date_fr(rdv["date"])), ("Heure", rdv["heure"]),
                    ("Motif", rdv["motif"] or "Non précisé"), ("Priorité", rdv.get("priorite", "NORMALE").capitalize())])
        if st.button("Voir mes rendez-vous", type="primary", width="stretch", icon=":material/calendar_month:"):
            ui.aller("Mes rendez-vous")


def _badge_priorite(r):
    if r.get("priorite") == "URGENTE":
        return (
            '<span style="display:inline-block;margin-left:6px;padding:3px 10px;'
            'border-radius:999px;background:#fee2e2;color:#b91c1c;'
            'font-size:0.78rem;font-weight:700;">Urgente</span>'
        )
    return ""


def _statut_et_motif(r):
    contenu = ui.badge(r["statut"]) + _badge_priorite(r)
    if r["statut"] == "REJETE":
        motif = e(str(r.get("motif_rejet") or "Non précisé"))
        contenu += (
            '<div style="color:#56617a;font-size:.85rem;line-height:1.4;'
            'margin-top:4px;white-space:normal;overflow-wrap:anywhere;">'
            f'<b>Motif du rejet :</b> {motif}</div>'
        )
    return contenu


def mes_rendez_vous(c):
    ui.hero("Mes rendez-vous", "Retrouvez et gérez vos rendez-vous.", "reservation")
    _identite(c)
    filtre_statut = st.selectbox(
        "Filtrer par statut",
        ["Tous", "EN_ATTENTE", "CONFIRME", "TERMINE", "ABSENT", "ANNULE", "REJETE"],
        key="filtre_statut_patient",
        format_func=lambda s: ui.STATUTS.get(s, (s, ""))[0],
    )
    statut = None if filtre_statut == "Tous" else filtre_statut

    with st.container(key="carte_avenir"):
        a_venir = c.rdv_du_patient(st.session_state.patient_id, statut=statut)
        ui.titre(f"À venir ({len(a_venir)})")
        if not a_venir:
            st.info("Aucun rendez-vous à venir.")
        for r in a_venir:
            x, y, z, w = st.columns([2.2, 2, 1.3, 1], vertical_alignment="center")
            x.html(ui.personne(r["medecin"]["nom"], r["medecin"]["specialite"]))
            y.html(f"<b>{ui.date_fr(r['date'])}</b><br>à {r['heure']}")
            z.html(ui.badge(r["statut"]) + _badge_priorite(r))
            with w.popover("Annuler", width="stretch"):
                st.write("Annuler ce rendez-vous ? Le créneau sera libéré.")
                if st.button("Oui, annuler", key=f"ann_{r['_id']}", type="primary"):
                    c.annuler_rdv(r["_id"])
                    ui.message("Rendez-vous annulé, créneau libéré")
                    st.rerun()
    with st.container(key="carte_passes"):
        passes = c.rdv_du_patient(st.session_state.patient_id, a_venir=False, limite=10, statut=statut)
        ui.titre(f"Passés et traités ({len(passes)})")
        if passes:
            ui.tableau(["Médecin", "Date", "Heure", "Statut"], [[
                ui.personne(r["medecin"]["nom"], r["medecin"]["specialite"], 36),
                ui.date_fr(r["date"], True), r["heure"], _statut_et_motif(r)
            ] for r in passes])
        else:
            st.info("Aucun rendez-vous passé ou traité.")


def historique(c):
    ui.hero("Mon historique", "Vos consultations, diagnostics et traitements.", "profil")
    _identite(c)
    with st.container(key="carte_historique"):
        afficher_historique(c, st.session_state.patient_id)
