"""Interface MEDECIN : agenda du jour (A3) et de la semaine, consultation, dossier du patient (A4)."""
from datetime import date, datetime, timedelta
from html import escape as e

import streamlit as st

import ui
from donnees_reference import SPECIALITES
from vues.commun import age

# Style propre a l'espace medecin : sobre et compact. Il n'est charge que sur ces pages,
# les autres espaces gardent le theme commun (ui.py).
STYLE = """<style>
[data-testid="stAppViewContainer"]{background:#f6f8f9}
[data-testid="stAppViewContainer"]::after{display:none}
.stMainBlockContainer{max-width:1200px;padding-bottom:3rem}
.st-key-nav,[class*="st-key-carte"]{background:#fff;border:1px solid #e3e9ec;border-radius:12px;box-shadow:none}
[class*="st-key-carte"]{padding:1.1rem 1.25rem}
.st-key-nav button,button[kind="primary"],button[kind="secondary"]{border-radius:8px!important}
.md-h{font-size:1.55rem;font-weight:750;color:#101a33;line-height:1.2}
.md-s{color:#64708a;font-size:.95rem}
.md-t{font-weight:700;font-size:1.02rem;color:#101a33;margin-bottom:.5rem}
.md-k{display:grid;grid-template-columns:repeat(3,1fr);background:#fff;border:1px solid #e3e9ec;border-radius:12px}
.md-k div{padding:.7rem 1.25rem;border-left:1px solid #e3e9ec}.md-k div:first-child{border-left:none}
.md-k b{display:block;font-size:1.5rem;font-weight:750;color:#101a33;line-height:1.2}.md-k span{color:#64708a;font-size:.88rem}
.md-al{background:#fdecee;border:1px solid #f6c9cf;border-radius:8px;padding:.55rem .8rem;color:#8a1628;font-size:.92rem}
.md-ok{background:#f3f6f7;border-radius:8px;padding:.55rem .8rem;color:#64708a;font-size:.92rem}
.md-p{display:flex;flex-wrap:wrap;align-items:center;gap:1rem 2.4rem}
.md-p small{display:block;color:#64708a;font-size:.8rem}.md-p b{color:#101a33;font-weight:650}
.cf-t th{background:transparent;color:#64708a;font-weight:600;font-size:.82rem;border-bottom:1px solid #e3e9ec;border-radius:0!important}
.cf-t td{padding:.6rem .8rem;vertical-align:middle}
.st-key-carte_semaine .cf-t{table-layout:fixed;min-width:560px}
.st-key-carte_semaine .cf-t th:first-child{width:14%}.st-key-carte_semaine .cf-t th:nth-child(2){width:36%}
.st-key-carte_semaine .cf-t th:nth-child(3){width:34%}
</style>"""


def _entete(titre, sous):
    st.html(f'<div class="md-h">{e(titre)}</div><div class="md-s">{e(sous)}</div>')


def _sous_titre(texte):
    st.html(f'<div class="md-t">{e(texte)}</div>')


def _allergies(liste):
    if liste:
        st.html(f'<div class="md-al"><b>Allergies :</b> {e(", ".join(liste))}</div>')
    else:
        st.html('<div class="md-ok">Aucune allergie connue</div>')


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
    chiffres = [(len(liste), "Rendez-vous"), (len(ouverts), "À voir"),
                (sum(r["statut"] == "TERMINE" for r in liste), "Terminés")]
    st.html('<div class="md-k">' + "".join(f"<div><b>{n}</b><span>{t}</span></div>" for n, t in chiffres) + "</div>")
    gauche, droite = st.columns([1.75, 1], gap="medium")
    with gauche, st.container(key="carte_agenda"):
        _sous_titre(ui.date_fr(d))
        if liste:
            ui.tableau(["Heure", "Patient", "Motif", "Allergies", "Statut"], [[
                f"<b>{r['heure']}</b>",
                f'<b>{e(r["patient"]["nom"])}</b><br><span class="md-s">{e(r["telephone"])}</span>',
                e(r.get("motif", "")),
                ui.etiquettes(r["allergies"], "rouge", "—"), ui.badge(r["statut"])] for r in liste])
        else:
            st.info("Aucun rendez-vous ce jour-là.")
    with droite, st.container(key="carte_consultation"):
        _sous_titre("Consultation")
        commences = [r for r in ouverts if _commence(r)]
        if not ouverts:
            st.caption("Aucun patient à voir.")
        elif not commences:
            st.caption(f"Disponible à partir du {ui.date_fr(d, court=True)} à {ouverts[0]['heure']}.")
        else:
            par_id = {r["_id"]: r for r in commences}
            choix = st.selectbox("Patient", list(par_id),
                                 format_func=lambda i: f"{par_id[i]['heure']} · {par_id[i]['patient']['nom']}")
            _allergies(par_id[choix]["allergies"])
            _formulaire(c, par_id[choix])


def _semaine(c, medecin_id, d):
    lundi = d - timedelta(days=d.weekday())
    liste = c.rdv_semaine(medecin_id, lundi, ["EN_ATTENTE", "CONFIRME", "TERMINE", "ABSENT"])
    with st.container(key="carte_semaine"):
        _sous_titre(f"Semaine du {ui.date_fr(lundi).lower()} · {len(liste)} rendez-vous")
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
    st.html(STYLE)
    medecin_id = st.session_state.compte_id
    moi = c.medecin(medecin_id)
    a, b, x = st.columns([2.4, 1, 1], vertical_alignment="bottom")
    with a:
        _entete("Agenda", f"{moi['nom']} · {moi['specialite']}")
    vue = b.segmented_control("Vue", ["Jour", "Semaine"], default="Jour", key="vue_agenda") or "Jour"
    d = x.date_input("Date", date.today(), format="DD/MM/YYYY")
    (_jour if vue == "Jour" else _semaine)(c, medecin_id, d)


def _corriger(c, patient_id, medecin_id):
    miennes = {str(x["_id"]): x for x in c.historique_patient(patient_id, medecin_id=medecin_id)}
    if not miennes:
        st.caption("Aucune consultation à corriger.")
        return
    with st.container(key="carte_correction"):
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


def _historique(c, patient_id, medecin_id):
    """A4 : historique des consultations du patient chez ce medecin."""
    liste = c.historique_patient(patient_id, medecin_id=medecin_id)
    with st.container(key="carte_dossier"):
        if not liste:
            st.caption("Aucune consultation avec vous pour le moment.")
            return
        ui.tableau(["Date", "Diagnostic", "Traitement", "Notes"], [[
            ui.date_fr(x["date"], court=True), f"<b>{e(x['diagnostic'])}</b>",
            "<br>".join(f"{e(m['nom'])} · {m['duree_jours']} j" for m in x["medicaments"]) or "—",
            e(x["notes"]) or "—"] for x in liste])


def dossier(c):
    st.html(STYLE)
    medecin_id = st.session_state.compte_id
    a, b = st.columns([1.6, 1], vertical_alignment="bottom")
    with a:
        _entete("Dossier patient", "Vos consultations avec ce patient.")
    noms = {p["_id"]: f"{p['nom']} · {p['_id']}" for p in c.mes_patients(medecin_id)}
    patient_id = b.selectbox("Mes patients", list(noms), format_func=noms.get)
    if not patient_id:
        return
    p = c.patient(patient_id)
    with st.container(key="carte_fiche"):
        infos = [("Patient", p["nom"]), ("Âge", f"{age(p)} ans"), ("Sexe", "Femme" if p["sexe"] == "F" else "Homme"),
                 ("Téléphone", p["telephone"]), ("Ville", p["ville"])]
        st.html('<div class="md-p">' + "".join(f"<div><small>{t}</small><b>{e(v)}</b></div>" for t, v in infos) + "</div>")
        _allergies(p["allergies"])
    historique, correction = st.tabs(["Historique", "Corriger une consultation"])
    with historique:
        _historique(c, patient_id, medecin_id)
    with correction:
        _corriger(c, patient_id, medecin_id)
