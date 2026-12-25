"""Admin : page Rendez-vous (calendrier, semaine ou mois)."""
import calendar
import csv
import io
import re
from datetime import date, timedelta
from html import escape as e

import streamlit as st

import ui
from connexion import jour
from donnees_reference import MOTIFS, SPECIALITES
from services import ErreurMetier
from vues.parametres import HERO_CSS

MOIS = ["Janvier", "Février", "Mars", "Avril", "Mai", "Juin", "Juillet", "Août", "Septembre", "Octobre", "Novembre", "Décembre"]
JOURS = ["Lun", "Mar", "Mer", "Jeu", "Ven", "Sam", "Dim"]
ACTIFS = ["CONFIRME", "EN_ATTENTE"]
# couleur de chaque motif, dans l'ordre de MOTIFS : (fond, bord)
TEINTES = [("#dcfbe6", "#0a9b3c"), ("#f1e2fd", "#9410d8"), ("#fde3f0", "#d8106a"), ("#fdf6d5", "#e7a400"), ("#dbf0fd", "#0a95e8")]
CSS = "<style>" + "".join(
    f'[class*="st-key-ev{i}_"] button{{background:{f};border:none;border-left:5px solid {b};border-radius:8px;'
    'justify-content:flex-start;text-align:left;padding:.25rem .4rem;font-size:.78rem;line-height:1.25}'
    for i, (f, b) in enumerate(TEINTES)) + """
[class*="st-key-hr_"]{border-top:1px solid #e6ebf2;min-height:52px}
[class*="st-key-mj_"] button{padding:0;min-height:30px}
.st-key-nouveau button{background:#08904a;border-color:#08904a;border-radius:24px}
.cf-jr{text-align:center;font-weight:800;padding:.5rem;border-radius:8px;background:#f6f8fb}.cf-jr.auj{background:#c8f7d8}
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
            c.base.rendez_vous.update_one({"_id": r["_id"]}, {"$set": {"motif": motif}})
        _executer(enregistrer, "Rendez-vous modifié.")
    if r["statut"] == "EN_ATTENTE" and st.button("Confirmer", width="stretch"):
        _executer(lambda: c.confirmer_rdv(r["_id"]), "Rendez-vous confirmé.")


def _aller(d):
    st.session_state.r_jour = d


def _decaler(sens, vue):
    d = st.session_state.r_jour
    if vue == "Semaine":
        _aller(d + timedelta(weeks=sens))
    else:
        _aller((d.replace(day=15) + timedelta(days=30 * sens)).replace(day=1))


def _mini(d):
    a, t, b = st.columns([1, 4, 1], vertical_alignment="center")
    a.button("‹", key="m_av", on_click=_decaler, args=(-1, "Mois"))
    t.markdown(f"**{MOIS[d.month - 1]} {d.year}**")
    b.button("›", key="m_ap", on_click=_decaler, args=(1, "Mois"))
    for col, x in zip(st.columns(7), JOURS):
        col.caption(x)
    for semaine in calendar.monthcalendar(d.year, d.month):
        for col, n in zip(st.columns(7), semaine):
            if n:
                col.button(str(n), key=f"mj_{n}", on_click=_aller, args=(d.replace(day=n),),
                           type="primary" if n == d.day else "tertiary")


def _evenement(c, r, avec_patient=True):
    i = list(MOTIFS).index(r["motif"]) if r.get("motif") in MOTIFS else 0
    texte = f"**{r.get('motif') or 'Consultation'}**  \n{r['patient']['nom']}  \n{r['heure']}"
    if st.button(texte, key=f"ev{i}_{r['_id']}", width="stretch"):
        _modifier(c, r)


def page(c, entete, kpi, section, courbe):
    st.html(CSS)
    st.html(HERO_CSS)
    ui.hero("Rendez-vous", "Gestion et planification des rendez-vous", "clinique")
    st.session_state.setdefault("r_jour", date.today())
    d = st.session_state.r_jour
    f, v, x, q, n = st.columns([1, 1.2, 1.2, 3, 2], vertical_alignment="center")
    with f.popover("Filtrer", icon=":material/filter_list:"):
        statut = st.selectbox("Statut", ["Tous sauf annulés"] + list(ui.STATUTS),
                              format_func=lambda s: ui.STATUTS[s][0] if s in ui.STATUTS else s)
        specialite = st.selectbox("Spécialité", list(SPECIALITES), index=None, placeholder="Toutes")
        medecins = {m["_id"]: m["nom"] for m in c.medecins(actifs=False)}
        medecin = st.selectbox("Médecin", list(medecins), index=None, format_func=medecins.get, placeholder="Tous")
    vue = v.selectbox("Vue", ["Semaine", "Mois"], label_visibility="collapsed")
    texte = q.text_input("Recherche", placeholder="Rechercher un rendez-vous...", label_visibility="collapsed")
    if n.button("Nouveau rendez-vous", key="nouveau", icon=":material/add:", type="primary", width="stretch"):
        _nouveau(c)

    if vue == "Semaine":
        debut = d - timedelta(days=d.weekday())
        fin = debut + timedelta(days=7)
    else:
        debut = d.replace(day=1)
        fin = (debut + timedelta(days=32)).replace(day=1)
    filtre = {"date": {"$gte": jour(debut), "$lt": jour(fin)},
              "statut": {"$ne": "ANNULE"} if statut not in ui.STATUTS else statut}
    if specialite:
        filtre["medecin.specialite"] = specialite
    if medecin:
        filtre["medecin._id"] = medecin
    if texte.strip():
        motif = {"$regex": re.escape(texte.strip()), "$options": "i"}
        filtre["$or"] = [{"patient.nom": motif}, {"medecin.nom": motif}, {"_id": motif}]
    rdvs = list(c.base.rendez_vous.find(filtre).sort([("date", 1), ("heure", 1)]))
    sortie = io.StringIO()
    ecrire = csv.writer(sortie, delimiter=";").writerow
    ecrire(["Date", "Heure", "Patient", "Médecin", "Type", "Statut"])
    for r in rdvs:
        ligne = [r["patient"]["nom"], r["medecin"]["nom"], r.get("motif", "")]
        ecrire([f"{r['date']:%d/%m/%Y}", r["heure"]] + ["'" + t if t[:1] in "=+-@" else t for t in ligne] + [r["statut"]])
    x.download_button("Exporter", sortie.getvalue().encode("utf-8-sig"), "rendez_vous.csv", "text/csv",
                      icon=":material/download:")

    gauche, droite = st.columns([1, 3.6], gap="small")
    with gauche:
        with st.container(key="carte_cal"):
            ui.titre("Calendrier")
            _mini(d)
        with st.container(key="carte_docs"):
            ui.titre("Médecins")
            occupes = set(c.base.rendez_vous.distinct("medecin._id", {"date": jour(date.today()), "statut": {"$in": ACTIFS}}))
            for m in c.medecins()[:3]:
                st.markdown(f"{':green[●]' if m['_id'] in occupes else ':gray[○]'} **{e(m['nom'])}**  \n{m['specialite']}")
            if st.button("Voir tous les médecins ›", width="stretch"):
                ui.aller("Médecins")
    with droite, st.container(key="carte_grille"):
        a, t, b = st.columns([.6, 8, .6], vertical_alignment="center")
        a.button("‹", key="g_av", on_click=_decaler, args=(-1, vue))
        b.button("›", key="g_ap", on_click=_decaler, args=(1, vue))
        dernier = fin - timedelta(days=1)
        t.subheader(f"{debut.day} – {dernier.day} {MOIS[dernier.month - 1]} {dernier.year}" if vue == "Semaine"
                    else f"{MOIS[d.month - 1]} {d.year}")
        cases = {}
        for r in rdvs:
            cases.setdefault((r["date"].date(), r["heure"][:2]), []).append(r)
        if vue == "Mois":
            for col, nom in zip(st.columns(7), JOURS):
                col.markdown(f"**{nom}**")
            for semaine in calendar.monthcalendar(d.year, d.month):
                for col, num in zip(st.columns(7), semaine):
                    if num:
                        total = sum(r["date"].day == num for r in rdvs)
                        col.metric(str(num), total, border=True)
            return
        largeurs = [.6] + [1] * 7
        jours = [debut + timedelta(days=i) for i in range(7)]
        for col, j in zip(st.columns(largeurs, gap="small")[1:], jours):
            col.html(f'<div class="cf-jr{" auj" if j == date.today() else ""}">{JOURS[j.weekday()]} {j.day}</div>')
        heures = sorted({f"{h:02d}" for h in range(8, 18)} | {h for _, h in cases})
        for h in heures:
            with st.container(key=f"hr_{h}"):
                cols = st.columns(largeurs, gap="small")
                cols[0].caption(f"{h}:00")
                for col, j in zip(cols[1:], jours):
                    ici = cases.get((j, h), [])
                    with col:
                        for r in ici[:1]:
                            _evenement(c, r)
                        if len(ici) > 1:
                            with st.popover(f"+{len(ici) - 1}", width="stretch"):
                                for r in ici[1:]:
                                    _evenement(c, r)
