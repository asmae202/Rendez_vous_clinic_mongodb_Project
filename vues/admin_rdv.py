"""Admin : page Rendez-vous (planning semaine ou jour)."""
import csv
import io
from datetime import date, timedelta

import streamlit as st

import audit
import permissions

import ui
from connexion import jour
from donnees_reference import MOTIFS, SPECIALITES
from schema import APRES_MIDI, MATIN
from services import ErreurMetier
from vues.admin_patients import CSS as CSS_TITRE

MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"]
JOURS = ["LUN", "MAR", "MER", "JEU", "VEN", "SAM", "DIM"]
ACTIFS = ["CONFIRME", "EN_ATTENTE"]
# statut : (libellé, fond, bord)
COULEURS = {"CONFIRME": ("Confirmés", "#dcf7e5", "#0a9b3c"), "EN_ATTENTE": ("En attente", "#fdf2cc", "#e7a400"),
            "TERMINE": ("Terminés", "#dbe7fd", "#1769f0"), "ABSENT": ("Absents", "#e6e8f0", "#7b819c"),
            "ANNULE": ("Annulés", "#fde3e5", "#c62828")}
CSS = "<style>" + "".join(
    f'[class*="st-key-ev_{s}_"] button{{background:{f};border:none;border-left:4px solid {b};border-radius:7px;'
    'justify-content:flex-start;min-height:36px;padding:.2rem .6rem;font-size:.85rem}'
    for s, (_, f, b) in COULEURS.items()) + """
[class*="st-key-hr_"]{border-bottom:1px solid #e9edf3;padding-bottom:.25rem}
.cf-jr{text-align:center;font-weight:800;padding:.6rem;background:#f4f6fa;border-radius:8px;color:#0b1446}
.cf-jr.auj{background:#c8f7d8}
.cf-res{display:flex;justify-content:space-between;padding:.45rem .8rem;border-radius:10px;color:#0b1446}
.cf-res b{min-width:2.4rem;text-align:center;border-radius:10px}
</style>"""


def _executer(action, message):
    try:
        action()
    except ErreurMetier as err:
        st.error(str(err))
    else:
        ui.message(message)
        st.rerun()


def _creneau(c, medecin_id, cle, defaut):
    d = st.date_input("Date", defaut, min_value=date.today(), format="DD/MM/YYYY", key=f"{cle}_d")
    libres = c.creneaux_libres(medecin_id, d)
    return d, st.selectbox("Heure", libres, key=f"{cle}_h", placeholder="Aucun créneau libre")


@st.dialog("Nouveau rendez-vous")
def _nouveau(c):
    q = st.text_input("Rechercher le patient (nom ou numéro)")
    p = st.selectbox("Patient", c.chercher_patients(q, taille=15)[0], format_func=lambda x: f"{x['nom']} · {x['_id']}")
    m = st.selectbox("Médecin", c.medecins(), format_func=lambda x: f"{x['nom']} · {x['specialite']}")
    if p and m:
        d, heure = _creneau(c, m["_id"], "nv", date.today())
        motif = st.selectbox("Type", list(MOTIFS))
        if st.button("Enregistrer", type="primary", disabled=not heure, width="stretch"):
            _executer(lambda: c.prendre_rdv(p["_id"], m["_id"], d, heure, motif), "Rendez-vous créé.")


@st.dialog("Modifier le rendez-vous")
def _modifier(c, r):
    st.text_input("Patient", r["patient"]["nom"], disabled=True)
    st.text_input("Médecin", r["medecin"]["nom"], disabled=True)
    st.caption(f"Actuel : {ui.date_fr(r['date'])} à {r['heure']} · {ui.STATUTS[r['statut']][0]}")
    if r["statut"] not in ACTIFS:
        if r["statut"] in ("ANNULE", "ABSENT") and st.button("Supprimer définitivement"):
            _executer(lambda: c.supprimer_rdv(r["_id"]), "Rendez-vous supprimé.")
        return
    d, heure = _creneau(c, r["medecin"]["_id"], f"mv{r['_id']}", max(r["date"].date(), date.today()))
    types = list(MOTIFS)
    if r.get("motif") and r["motif"] not in types:
        types.append(r["motif"])
    motif = st.selectbox("Type", types, index=types.index(r["motif"]) if r.get("motif") else 0)
    deplacer = st.checkbox("Déplacer vers ce créneau", disabled=not heure)
    a, b = st.columns(2)
    if a.button("Annuler le rendez-vous", width="stretch"):
        _executer(lambda: c.annuler_rdv(r["_id"]), "Rendez-vous annulé.")
    if b.button("Enregistrer", type="primary", width="stretch"):
        def enregistrer():
            if deplacer:
                c.deplacer_rdv(r["_id"], d, heure)
            permissions.exiger(c.base, "rendez_vous", "edit")
            c.base.rendez_vous.update_one({"_id": r["_id"]}, {"$set": {"motif": motif}})
            if not deplacer and motif != r.get("motif", ""):
                audit.log_activity("MODIFICATION", "RENDEZ_VOUS", f"Modification du motif d’un rendez-vous (ID : {r['_id']}).",
                                   entity_id=r["_id"])
        _executer(enregistrer, "Rendez-vous modifié.")
    if r["statut"] == "EN_ATTENTE" and st.button("Confirmer", width="stretch"):
        _executer(lambda: c.confirmer_rdv(r["_id"]), "Rendez-vous confirmé.")


@st.dialog("Demandes en attente", width="large")
def _demandes(c):
    demandes = c.rdv_en_attente(limite=50)
    if not demandes:
        st.info("Aucune demande en attente.")
    for r in demandes:
        a, b, d = st.columns([4, 1.2, 1.2], vertical_alignment="center")
        a.write(f"**{r['patient']['nom']}** · {r['medecin']['nom']} · {ui.date_fr(r['date'], True)} à {r['heure']}")
        if b.button("Confirmer", key=f"ok_{r['_id']}", type="primary"):
            _executer(lambda: c.confirmer_rdv(r["_id"]), "Rendez-vous confirmé.")
        if d.button("Refuser", key=f"non_{r['_id']}"):
            _executer(lambda: c.annuler_rdv(r["_id"]), "Rendez-vous annulé.")


@st.dialog("Annulations de la période", width="large")
def _annulations(c, annules):
    if not annules:
        st.info("Aucune annulation sur cette période.")
    for r in annules:
        a, b = st.columns([5, 1.2], vertical_alignment="center")
        a.write(f"**{r['patient']['nom']}** · {r['medecin']['nom']} · {ui.date_fr(r['date'], True)} à {r['heure']}")
        if b.button("Supprimer", key=f"sup_{r['_id']}"):
            _executer(lambda: c.supprimer_rdv(r["_id"]), "Rendez-vous supprimé.")


def _decaler(sens, pas):
    st.session_state.r_jour += timedelta(days=sens * pas)


def _evenement(c, r, detail):
    texte = r["patient"]["nom"] + (f" · {r['medecin']['nom']}" if detail else "")
    if st.button(texte, key=f"ev_{r['statut']}_{r['_id']}", width="stretch"):
        _modifier(c, r)


def _csv(rdvs):
    sortie = io.StringIO()
    ecrire = csv.writer(sortie, delimiter=";").writerow
    ecrire(["Date", "Heure", "Patient", "Médecin", "Type", "Statut"])
    for r in rdvs:
        textes = [r["patient"]["nom"], r["medecin"]["nom"], r.get("motif", "")]
        ecrire([f"{r['date']:%d/%m/%Y}", r["heure"]]
               + ["'" + t if t[:1] in ("=", "+", "-", "@") else t for t in textes] + [r["statut"]])
    return sortie.getvalue().encode("utf-8-sig")


def page(c, entete, kpi, section, courbe):
    st.html(CSS_TITRE)
    st.html(CSS)
    st.session_state.setdefault("r_jour", date.today())
    a, b = st.columns([4, 1.2], vertical_alignment="center")
    a.html('<div class="pt-titre"><b>Gestion des rendez-vous</b>'
           '<span>Planifier, consulter et gérer tous les rendez-vous de la clinique</span></div>')
    if b.button("Nouveau rendez-vous", key="nv_haut", icon=":material/add:", type="primary", width="stretch"):
        _nouveau(c)

    f1, f2, f3, prec, titre, suiv = st.columns([1.6, 1.6, 1.4, .35, 1.9, .35], vertical_alignment="center")
    medecins = {m["_id"]: m["nom"] for m in c.medecins(actifs=False)}
    medecin = f1.selectbox("Médecin", [None] + list(medecins), label_visibility="collapsed",
                           format_func=lambda x: f"Médecin : {medecins.get(x, 'Tous')}")
    specialite = f2.selectbox("Spécialité", [None] + list(SPECIALITES), label_visibility="collapsed",
                              format_func=lambda x: f"Spécialité : {x or 'Toutes'}")
    statut = f3.selectbox("Statut", [None] + list(COULEURS), label_visibility="collapsed",
                          format_func=lambda x: f"Statut : {ui.STATUTS[x][0] if x else 'Tous'}")

    vue = st.session_state.get("r_vue") or "Semaine"
    d = st.session_state.r_jour
    debut = d - timedelta(days=d.weekday()) if vue == "Semaine" else d
    duree = 7 if vue == "Semaine" else 1
    prec.button("‹", key="g_av", on_click=_decaler, args=(-1, duree))
    suiv.button("›", key="g_ap", on_click=_decaler, args=(1, duree))
    libelle = f"{'Semaine du' if vue == 'Semaine' else 'Jour :'} {debut.day} {MOIS[debut.month - 1]} {debut.year}"
    titre.markdown(f"**:material/calendar_month: {libelle}**")

    filtre = {"date": {"$gte": jour(debut), "$lt": jour(debut + timedelta(days=duree))}}
    if medecin:
        filtre["medecin._id"] = medecin
    if specialite:
        filtre["medecin.specialite"] = specialite
    tous = list(c.base.rendez_vous.find(filtre).sort([("date", 1), ("heure", 1)]))
    rdvs = [r for r in tous if (r["statut"] == statut if statut else r["statut"] != "ANNULE")]

    gauche, droite = st.columns([3.3, 1], gap="medium")
    with gauche, st.container(key="carte_grille"):
        t, v = st.columns([3, 1.2], vertical_alignment="center")
        t.subheader(f"{libelle} · {len(rdvs)} rendez-vous")
        v.segmented_control("Vue", ["Semaine", "Jour"], default="Semaine", key="r_vue", label_visibility="collapsed")
        # lundi à samedi ; le dimanche seulement s'il contient un rendez-vous
        jours = [debut + timedelta(days=i) for i in range(duree)]
        if vue == "Semaine" and not any(r["date"].date() == jours[6] for r in rdvs):
            jours = jours[:6]
        largeurs = [.45] + [1] * len(jours)
        for col, j in zip(st.columns(largeurs)[1:], jours):
            col.html(f'<div class="cf-jr{" auj" if j == date.today() else ""}">{JOURS[j.weekday()]} {j.day}</div>')
        cases = {}
        for r in rdvs:
            cases.setdefault((r["date"].date(), r["heure"]), []).append(r)
        for h in sorted(set(MATIN + APRES_MIDI) | {r["heure"] for r in rdvs}):
            with st.container(key=f"hr_{h.replace(':', '')}"):
                cols = st.columns(largeurs, vertical_alignment="center")
                cols[0].markdown(f"**{h}**")
                for col, j in zip(cols[1:], jours):
                    ici = cases.get((j, h), [])
                    visibles = 1 if vue == "Semaine" else len(ici)
                    with col:
                        for r in ici[:visibles]:
                            _evenement(c, r, vue == "Jour")
                        if len(ici) > visibles:
                            with st.popover(f"+{len(ici) - visibles}"):
                                for r in ici[visibles:]:
                                    _evenement(c, r, True)

    with droite:
        with st.container(key="carte_resume"):
            st.subheader("Résumé de la semaine" if vue == "Semaine" else "Résumé du jour")
            lignes = [("Total des rendez-vous", len(tous), "#dcf7e5")]
            lignes += [(nom, sum(r["statut"] == s for r in tous), fond) for s, (nom, fond, _) in COULEURS.items()]
            st.html("".join(f'<div class="cf-res"><span>{nom}</span><b style="background:{fond}">{n}</b></div>'
                            for nom, n, fond in lignes))
        with st.container(key="carte_actions"):
            st.subheader("Actions rapides")
            if st.button("Nouveau rendez-vous", key="nv_bas", icon=":material/add:", width="stretch"):
                _nouveau(c)
            if st.button("Voir les demandes en attente", icon=":material/list:", width="stretch"):
                _demandes(c)
            if st.button("Gérer les annulations", icon=":material/close:", width="stretch"):
                _annulations(c, [r for r in tous if r["statut"] == "ANNULE"])
            st.download_button("Exporter (CSV)", _csv(rdvs), "rendez_vous.csv", "text/csv",
                               icon=":material/download:", width="stretch")
