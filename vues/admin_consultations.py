"""Page "Consultations" de l'administrateur."""
import re
from datetime import timedelta
from html import escape as e

import streamlit as st
import streamlit.components.v1 as composants

import ui
from connexion import jour
from services import ErreurMetier
from vues.admin_patients import CSS, _cellule, _kpi_patient, _numeros
from vues.pdf_simple import pdf

PAR_PAGE = 5
LARGEURS = [.8, 1.7, 1.7, 1.05, 1.4, 1.4, 1.05, .85]
STYLE = """<style>
.cf-2{display:flex;flex-direction:column;justify-content:center;height:46px;line-height:1.3;color:#0b1446;overflow:hidden;white-space:nowrap;font-size:.87rem}
.cf-2 b,.cf-2 span{overflow:hidden;text-overflow:ellipsis}.cf-2 span{color:#56617a;font-size:.8rem}
.st-key-carte_liste .cf-c{height:46px;font-size:.86rem}
[class*="st-key-actions_"]{flex-wrap:nowrap!important}
.cf-fiche{display:flex;justify-content:space-between;align-items:center;border:1px solid #e3ecef;border-radius:12px;padding:.4rem .6rem}
.cf-info{display:flex;gap:.5rem;margin:0}.cf-info span{color:#56617a}
.cf-bloc{background:#e9f7f0;border-radius:12px;padding:.5rem .7rem}
</style>"""


def _medicaments(texte):
    """Une ligne par medicament : 'Nom ; nombre de jours'."""
    liste = []
    for ligne in texte.splitlines():
        nom, _, duree = ligne.partition(";")
        if nom.strip():
            liste.append({"nom": nom.strip(), "duree_jours": int(duree) if duree.strip().isdigit() else 7})
    return liste


def _saisie(c, rdv_id, x=None):
    x = x or {}
    diagnostic = st.text_area("Diagnostic", x.get("diagnostic", ""))
    medicaments = st.text_area("Médicaments (un par ligne : nom ; jours)", "\n".join(
        f"{m['nom']} ; {m.get('duree_jours', 7)}" for m in x.get("medicaments", [])))
    notes = st.text_input("Notes", x.get("notes", ""))
    terminee = st.toggle("Consultation terminée", x.get("statut") != "EN_COURS" and bool(x))
    if st.button("Enregistrer", type="primary", width="stretch"):
        try:
            c.enregistrer_consultation(rdv_id, diagnostic, _medicaments(medicaments), notes, terminee)
        except ErreurMetier as err:
            st.error(str(err))
        else:
            ui.message("Consultation enregistrée.")
            st.rerun()


@st.dialog("Nouvelle consultation")
def _nouvelle(c):
    rdvs = c.rdv_sans_consultation()
    if not rdvs:
        st.info("Aucun rendez-vous (aujourd'hui ou avant) n'attend de consultation.")
        return
    r = st.selectbox("Rendez-vous", rdvs, format_func=lambda r: (
        f"{ui.date_fr(r['date'], True)} {r['heure']} · {r['patient']['nom']} · {r['medecin']['nom']}"))
    _saisie(c, r["_id"])


@st.dialog("Modifier la consultation")
def _modifier(c, x):
    _saisie(c, x["rdv_id"], x)


@st.dialog("Détails de la consultation", width="large")
def _voir(c, x):
    p, quand = x["patient"], f"{ui.date_fr(x['date'], True)}{' à ' + x['heure'] if x['heure'] else ''}"
    tel = p.get("telephone") or "—"
    st.html(f'<div class="cf-fiche">{ui.personne(p.get("nom", x["patient_id"]), "CIN : " + (p.get("cin") or "—"), 46)}'
            f'<div style="font-size:.78rem;white-space:nowrap">{e(tel)}</div></div>')
    st.html("".join(f'<div class="cf-info"><span>{a} :</span>{e(b)}</div>' for a, b in [
        ("Date", quand), ("Médecin", x["medecin"]["nom"]), ("Spécialité", x["specialite"]), ("Motif", x["motif"] or "—")]))
    traitements = [f"{m['nom']} pendant {m.get('duree_jours', '?')} jours" for m in x.get("medicaments", [])]
    if x.get("notes"):
        traitements.append(x["notes"])
    st.html(f'<div class="cf-bloc"><b>Diagnostic</b><div>{e(x.get("diagnostic") or "En attente")}</div></div>')
    puces = "".join(f"<li>{e(t)}</li>" for t in traitements) or "<li>Aucune</li>"
    st.html(f'<div class="cf-bloc"><b>Prescription</b><ul>{puces}</ul></div>')

    lignes = [f"Patient : {p.get('nom', x['patient_id'])}", f"CIN : {p.get('cin') or '-'}", f"Téléphone : {tel}",
              f"Date : {quand}", f"Médecin : {x['medecin']['nom']}", f"Spécialité : {x['specialite']}",
              f"Motif : {x['motif'] or '-'}", "", f"Diagnostic : {x.get('diagnostic') or 'En attente'}", "",
              "Prescription :"] + [f"- {t}" for t in traitements]
    a, b = st.columns(2)
    with a:     # le bouton imprime uniquement le contenu de ce petit cadre
        corps = "".join(f"<p>{e(l)}</p>" for l in lignes)
        composants.html(f"""<style>body{{margin:0;font-family:Arial}}button{{width:100%;height:38px;border:1px solid #008F3D;
            color:#008F3D;background:#fff;border-radius:999px;font-weight:700;cursor:pointer}}#doc{{display:none}}
            @media print{{button{{display:none}}#doc{{display:block}}}}</style>
            <button onclick="window.print()">Imprimer</button><div id="doc"><h2>CliniqueFlow - Consultation</h2>{corps}</div>""",
                        height=40)
    b.download_button("PDF", pdf("CliniqueFlow - Consultation", lignes), file_name=f"consultation_{x['rdv_id']}.pdf",
                      mime="application/pdf", type="primary", icon=":material/download:", width="stretch")
    if x.get("statut") == "EN_COURS" and st.button("Supprimer cette consultation en cours"):
        c.supprimer_consultation(x["_id"])
        ui.message("Consultation supprimée.")
        st.rerun()


def _deux(haut, bas):
    return f'<div class="cf-2"><b>{e(haut or "—")}</b><span>{e(bas or "")}</span></div>'


def _chercher(c, texte, medecin, statut, periode, page):
    """Filtre, compte et lit une page de consultations."""
    conditions = []
    if medecin:
        conditions.append({"medecin._id": medecin})
    if statut:
        conditions.append({"statut": "EN_COURS" if statut == "EN_COURS" else {"$ne": "EN_COURS"}})
    if periode:                              # une date, ou un intervalle
        conditions.append({"date": {"$gte": jour(periode[0]), "$lt": jour(periode[-1] + timedelta(days=1))}})
    if texte.strip():
        mot = {"$regex": re.escape(texte.strip()), "$options": "i"}
        conditions.append({"$or": [
            {"patient_id": {"$in": c.base.patients.distinct("_id", {"nom": mot})}},
            {"medecin.nom": mot},
            {"rdv_id": {"$in": c.base.rendez_vous.distinct("_id", {"motif": mot})}}]})
    filtre = {"$and": conditions} if conditions else {}
    total = c.base.consultations.count_documents(filtre)
    liste = list(c.base.consultations.find(filtre).sort([("date", -1), ("_id", -1)])
                 .skip((page - 1) * PAR_PAGE).limit(PAR_PAGE))
    for x in liste:
        r = c.base.rendez_vous.find_one({"_id": x.get("rdv_id")}) or {}
        x["motif"], x["heure"] = r.get("motif", ""), r.get("heure", "")
        x["patient"] = c.patient(x["patient_id"]) or {}
    return liste, total


def page(c, entete, kpi, section):
    st.html(CSS)
    st.html(STYLE)
    a, b = st.columns([4, 1.3], vertical_alignment="center")
    a.html('<div class="pt-titre"><b>Consultations</b><span>Gestion et suivi des consultations médicales</span></div>')
    if b.button("Ajouter une consultation", type="primary", icon=":material/add:", width="stretch"):
        _nouvelle(c)

    s = c.stats_consultations()
    st.html('<div class="pt-kpis">'
            + _kpi_patient('<path d="M6 3v6a5 5 0 0 0 10 0V3M11 14v2a5 5 0 0 0 9 0v-2"/>', "#008F3D", "#e3f8eb",
                           s["total"], "Consultations totales", None)
            + _kpi_patient('<rect x="3" y="5" width="18" height="16" rx="3"/><path d="M3 10h18M8 3v4M16 3v4"/>',
                           "#008F3D", "#e3f8eb", s["terminees"], "Consultations terminées", None)
            + _kpi_patient('<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>', "#c89b00", "#fdf6d5",
                           s["en_cours"], "Consultations en cours", None)
            + _kpi_patient('<circle cx="12" cy="8" r="4"/><path d="M4 21c0-5 4-7 8-7s8 2 8 7"/>', "#008F3D",
                           "#e3f8eb", s["patients"], "Patients concernés", None)
            + '</div>')

    a, b, d, f = st.columns([2.6, 1.4, 1.2, 1.3], vertical_alignment="center")
    texte = a.text_input("Recherche", placeholder="Rechercher par patient, médecin ou motif...",
                         icon=":material/search:", label_visibility="collapsed")
    medecins = {m["_id"]: m["nom"] for m in c.medecins(actifs=False)}
    medecin = b.selectbox("Médecin", [None] + list(medecins), label_visibility="collapsed",
                          format_func=lambda x: medecins.get(x, "Tous les médecins"))
    statut = d.selectbox("Statut", [None, "TERMINEE", "EN_COURS"], label_visibility="collapsed",
                         format_func={None: "Tous les statuts", "TERMINEE": "Terminée", "EN_COURS": "En cours"}.get)
    periode = f.date_input("Période", value=(), format="DD/MM/YYYY", label_visibility="collapsed")

    filtres = (texte, medecin, statut, tuple(periode))
    if st.session_state.get("c_filtres") != filtres:
        st.session_state.c_filtres, st.session_state.c_page = filtres, 1
    liste, nb = _chercher(c, *filtres, st.session_state.c_page)
    pages = max(1, -(-nb // PAR_PAGE))
    if st.session_state.c_page > pages:
        st.session_state.c_page = pages
        st.rerun()
    n = st.session_state.c_page

    with st.container(key="carte_liste"):
        with st.container(key="entete"):
            for col, t in zip(st.columns(LARGEURS), ["#", "Patient", "Médecin", "Date", "Motif de consultation",
                                                     "Diagnostic", "Statut", "Actions"]):
                col.html(f'<div class="cf-c"><b>{t}</b></div>')
        specialites = {m["_id"]: m["specialite"] for m in c.medecins(actifs=False)}
        for x in liste:
            cle = str(x["_id"])
            with st.container(key=f"ligne_{cle}"):
                col = st.columns(LARGEURS, vertical_alignment="center")
                col[0].html(_cellule("C-" + x["rdv_id"].lstrip("R")))
                col[1].html(_deux(x["patient"].get("nom"), x["patient_id"]))
                col[2].html(_deux(x["medecin"]["nom"], specialites.get(x["medecin"]["_id"])))
                col[3].html(_deux(ui.date_fr(x["date"], True), x["heure"]))
                col[4].html(_cellule(x["motif"]))
                col[5].html(_cellule(x.get("diagnostic")))
                cours = x.get("statut") == "EN_COURS"
                col[6].html(f'<span class="cf-b {"bleu" if cours else "vert"}">{"◷ En cours" if cours else "✓ Terminée"}</span>')
                with col[7].container(key=f"actions_{cle}", horizontal=True, gap="small"):
                    if st.button("", key=f"act_see_{cle}", icon=":material/visibility:", help="Voir"):
                        _voir(c, x)
                    if st.button("", key=f"act_edit_{cle}", icon=":material/edit:", help="Modifier"):
                        _modifier(c, x)
        if not liste:
            st.info("Aucune consultation ne correspond à ces critères.")

    with st.container(horizontal=True, horizontal_alignment="distribute", vertical_alignment="center"):
        debut = (n - 1) * PAR_PAGE + 1 if nb else 0
        st.caption(f"Affichage de {debut} à {(n - 1) * PAR_PAGE + len(liste)} sur {ui.nombre(nb)} consultations",
                   width="content")
        with st.container(key="pagination", horizontal=True, width="content", gap="small"):
            def aller(x):
                st.session_state.c_page = x
            st.button("", key="prec", icon=":material/chevron_left:", disabled=n == 1, on_click=aller, args=(n - 1,))
            for j, x in enumerate(_numeros(n, pages)):
                if x is None:
                    st.button("…", key=f"pts_{j}", type="tertiary", disabled=True)
                else:
                    st.button(str(x), key=f"page_{x}", type="primary" if x == n else "secondary", on_click=aller, args=(x,))
            st.button("", key="suiv", icon=":material/chevron_right:", disabled=n == pages, on_click=aller, args=(n + 1,))
