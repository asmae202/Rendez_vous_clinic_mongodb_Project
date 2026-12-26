"""Page "Gestion des consultations" de l'administrateur."""
from html import escape as e

import streamlit as st
import streamlit.components.v1 as composants

import ui
from donnees_reference import SPECIALITES
from services import ErreurMetier
from vues.admin_medecins import COULEURS
from vues.admin_patients import CSS, _cellule, _numeros
from vues.pdf_simple import pdf

PAR_PAGE = 5
LARGEURS = [.3, 1.75, 2, 1.25, 1.15, 1.5, 1.15, 1.35]

STYLE = """<style>
[class*="st-key-carte_k_"]{padding:.8rem .8rem}.cf-kpi{gap:.6rem}.cf-kpi .i{width:50px;height:50px}
.st-key-carte_liste,.st-key-carte_detail{min-height:455px}
.st-key-carte_liste .cf-c,.st-key-carte_liste .cf-p{height:44px;font-size:.84rem}
[class*="st-key-actions_"]{flex-wrap:nowrap!important;gap:.3rem}
[class*="st-key-act_"] button{width:32px}
[class*="st-key-ligne_"]{padding:0 .3rem}
.st-key-carte_detail{padding:.8rem 1rem}.st-key-carte_detail [data-testid="stVerticalBlock"]{gap:.4rem}
.cf-fiche{display:flex;justify-content:space-between;align-items:center;gap:.4rem;flex-wrap:nowrap;border:1px solid #e3ecef;border-radius:12px;padding:.4rem .6rem}
.cf-info{display:flex;gap:.5rem;font-size:.86rem;margin:0;line-height:1.35}.cf-info span{color:#56617a}
.cf-bloc{background:#e9f7f0;border-radius:12px;padding:.5rem .7rem;font-size:.88rem}.cf-bloc b{color:#101a33}
.cf-bloc ul{margin:0;padding-left:1.1rem}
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


@st.dialog("Supprimer la consultation")
def _supprimer(c, x):
    if x.get("statut") != "EN_COURS":
        st.info("Une consultation terminée fait partie du dossier médical : elle ne peut pas être supprimée.")
    elif st.button("Supprimer cette consultation en cours", type="primary"):
        c.supprimer_consultation(x["_id"])
        ui.message("Consultation supprimée.")
        st.rerun()


def _detail(x, section):
    with st.container(key="carte_detail"):
        section("Détails de la consultation", "info")
        if not x:
            st.info("Aucune consultation à afficher.")
            return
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
            composants.html(f"""<style>body{{margin:0;font-family:Arial}}button{{width:100%;height:38px;border:1px solid #08804f;
                color:#08804f;background:#fff;border-radius:999px;font-weight:700;cursor:pointer}}#doc{{display:none}}
                @media print{{button{{display:none}}#doc{{display:block}}}}</style>
                <button onclick="window.print()">Imprimer</button><div id="doc"><h2>CliniqueFlow - Consultation</h2>{corps}</div>""",
                            height=40)
        b.download_button("PDF", pdf("CliniqueFlow - Consultation", lignes), file_name=f"consultation_{x['rdv_id']}.pdf",
                          mime="application/pdf", type="primary", icon=":material/download:", width="stretch")


def page(c, entete, kpi, section):
    st.html(CSS)
    st.html(STYLE)
    entete("Gestion des consultations", "Suivi et historique des consultations médicales")
    s = c.stats_consultations()
    k = st.columns(5)
    cartes = [("ct", "dossier", "#08804f", "#e2f6ed", "total", "Consultations"),
              ("cf", "event", "#5b35d5", "#ece6ff", "terminees", "Consultations terminées"),
              ("ce", "medecins", "#c8750c", "#fff3df", "en_cours", "Consultations en cours"),
              ("cp", "patients", "#08804f", "#e2f6ed", "patients", "Patients consultés"),
              ("cd", "feuille", "#5b35d5", "#ece6ff", "diagnostics", "Diagnostics établis")]
    for col, (cle, icone, couleur, fond, champ, libelle) in zip(k, cartes):
        with col:
            kpi(cle, icone, couleur, fond, s[champ], libelle, c.variation("consultations") if champ == "total" else None)

    with st.container(key="carte_filtres"):
        a, b, d, f, g = st.columns([2.6, 1.3, 1.3, 1.3, 1.55], vertical_alignment="center")
        texte = a.text_input("Recherche", placeholder="Rechercher une consultation (patient, médecin, motif...)",
                             icon=":material/search:", label_visibility="collapsed")
        jours = b.selectbox("Période", [None, 1, 7, 30, 365], label_visibility="collapsed",
                            format_func=lambda x: "Période : " + {None: "Toutes", 1: "Aujourd'hui", 7: "7 jours",
                                                                  30: "30 jours", 365: "12 mois"}[x])
        spec = d.selectbox("Spécialité", [None] + list(SPECIALITES), label_visibility="collapsed",
                           format_func=lambda x: f"Spécialité : {x or 'Toutes'}")
        statut = f.selectbox("Statut", [None, "TERMINEE", "EN_COURS"], label_visibility="collapsed",
                             format_func=lambda x: "Statut : " + {None: "Tous", "TERMINEE": "Terminée", "EN_COURS": "En cours"}[x])
        if g.button("Nouvelle consultation", type="primary", icon=":material/add:", width="stretch"):
            _nouvelle(c)

    filtres = (texte, jours, spec, statut)
    if st.session_state.get("c_filtres") != filtres:
        st.session_state.c_filtres, st.session_state.c_page = filtres, 1
    liste, nb = c.liste_consultations(*filtres, page=st.session_state.c_page - 1, taille=PAR_PAGE)
    pages = max(1, -(-nb // PAR_PAGE))
    if st.session_state.c_page > pages:
        st.session_state.c_page = pages
        st.rerun()
    n = st.session_state.c_page

    gauche, droite = st.columns([2.75, 1], gap="small")
    with gauche, st.container(key="carte_liste"):
        section("Liste des consultations", "dossier")
        with st.container(key="entete"):
            for col, t in zip(st.columns(LARGEURS), ["#", "Patient", "Médecin", "Spécialité", "Date", "Motif", "Statut",
                                                     "Actions"]):
                col.html(f'<div class="cf-c"><b>{t}</b></div>')
        for i, x in enumerate(liste, (n - 1) * PAR_PAGE + 1):
            cle = str(x["_id"])
            with st.container(key=f"ligne_{cle}"):
                col = st.columns(LARGEURS, vertical_alignment="center")
                col[0].html(_cellule(str(i)))
                col[1].html(ui.personne(x["patient"].get("nom", x["patient_id"]), "", 28))
                col[2].html(ui.personne(x["medecin"]["nom"], "", 28))
                col[3].html(f'<span class="cf-b {COULEURS.get(x["specialite"], "vert")}">{e(x["specialite"])}</span>')
                col[4].html(_cellule(ui.date_fr(x["date"], True)))
                col[5].html(_cellule(x["motif"]))
                cours = x.get("statut") == "EN_COURS"
                col[6].html(f'<span class="cf-b {"jaune" if cours else "vert"}">{"◷ En cours" if cours else "✓ Terminée"}</span>')
                with col[7].container(key=f"actions_{cle}", horizontal=True):
                    if st.button("", key=f"act_see_{cle}", icon=":material/visibility:", help="Voir"):
                        st.session_state.c_sel = cle
                    if st.button("", key=f"act_edit_{cle}", icon=":material/edit:", help="Modifier"):
                        _modifier(c, x)
                    if st.button("", key=f"act_del_{cle}", icon=":material/delete:", help="Supprimer"):
                        _supprimer(c, x)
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
                        st.button(str(x), key=f"page_{x}", type="primary" if x == n else "tertiary", on_click=aller, args=(x,))
                st.button("", key="suiv", icon=":material/chevron_right:", disabled=n == pages, on_click=aller, args=(n + 1,))
    with droite:
        sel = st.session_state.get("c_sel")
        _detail(next((x for x in liste if str(x["_id"]) == sel), liste[0] if liste else None), section)
