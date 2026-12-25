"""Page "Gestion des medecins" de l'administrateur."""
from html import escape as e

import streamlit as st

import ui
from donnees_reference import SPECIALITES
from services import ErreurMetier
from vues.admin_patients import CSS, _cellule, _numeros

PAR_PAGE = 5
LARGEURS = [.35, 2.05, 1.3, 1.45, 2.1, 1.6, .85, 1.55]
COULEURS = {"Cardiologie": "vert", "Dermatologie": "violet", "Pédiatrie": "bleu", "Généraliste": "jaune",
            "Médecine générale": "jaune", "Orthopédie": "rouge"}


def _fiche(c, medecin=None):
    m = medecin or {}
    specs = list(SPECIALITES)
    with st.form("fiche_medecin"):
        nom = st.text_input("Nom complet", m.get("nom", ""))
        a, b = st.columns(2)
        spec = a.selectbox("Spécialité", specs, index=specs.index(m["specialite"]) if m.get("specialite") in specs else 0)
        exp = b.number_input("Années d'expérience", 0, 60, m.get("experience", 1))
        tel = a.text_input("Téléphone", m.get("telephone", ""))
        email = b.text_input("Email", m.get("email", ""))
        actif = st.toggle("Actif", m.get("actif", True)) if medecin else True
        if st.form_submit_button("Enregistrer", type="primary", width="stretch"):
            try:
                if medecin:
                    c.modifier_medecin(m["_id"], nom, spec, tel, exp, email, actif)
                else:
                    c.ajouter_medecin(nom, spec, tel, exp, email=email)
            except ErreurMetier as err:
                st.error(str(err))
            else:
                ui.message("Médecin enregistré.")
                st.rerun()


@st.dialog("Ajouter un médecin")
def _ajouter(c):
    _fiche(c)


@st.dialog("Modifier le médecin")
def _modifier(c, m):
    _fiche(c, m)


@st.dialog("Fiche du médecin")
def _voir(m):
    ui.details([("Numéro", m["_id"]), ("Nom", m["nom"]), ("Spécialité", m["specialite"]),
                ("Téléphone", m.get("telephone") or "—"), ("Email", m.get("email") or "—"),
                ("Expérience", f"{m.get('experience', 0)} ans"), ("Statut", "Actif" if m["actif"] else "Inactif")])


@st.dialog("Supprimer le médecin")
def _supprimer(c, m):
    st.write(f"Supprimer définitivement {m['nom']} ({m['_id']}) ?")
    if st.button("Supprimer", type="primary"):
        try:
            c.supprimer_medecin(m["_id"])
        except ErreurMetier as err:
            st.error(str(err))
        else:
            ui.message("Médecin supprimé.")
            st.rerun()


def page(c, entete, kpi, section):
    st.html(CSS)
    st.html('<style>[class*="st-key-actions_"]{flex-wrap:nowrap!important}</style>')
    entete("Gestion des médecins", "Liste et suivi des médecins de la clinique")
    s = c.stats_medecins()
    k = st.columns(4)
    with k[0]:
        kpi("mt", "medecins", "#08804f", "#e2f6ed", s["total"], "Médecins", c.croissance("medecins"))
    with k[1]:
        kpi("ms", "personne", "#6d3fd1", "#ece6ff", s["specialites"], "Spécialités", None)
    with k[2]:
        kpi("mr", "event", "#6d3fd1", "#ece6ff", s["rdv_mois"], "Rendez-vous ce mois", s["v_rdv"])
    with k[3]:
        kpi("mc", "dossier", "#0e8f9e", "#dff5f7", s["consultations"], "Consultations", c.variation("consultations"))

    with st.container(key="carte_filtres"):
        a, b, d, f = st.columns([2.8, 1.75, 1.7, 1.35], vertical_alignment="center")
        texte = a.text_input("Recherche", placeholder="Rechercher un médecin (nom, spécialité...)",
                             icon=":material/search:", label_visibility="collapsed")
        spec = b.selectbox("Spécialité", [None] + list(SPECIALITES), label_visibility="collapsed",
                           format_func=lambda x: f"Spécialité : {x or 'Toutes'}")
        statut = d.selectbox("Statut", [None, True, False], label_visibility="collapsed",
                             format_func=lambda x: "Statut : " + {None: "Tous", True: "Actif", False: "Inactif"}[x])
        if f.button("Ajouter un médecin", type="primary", icon=":material/add:", width="stretch"):
            _ajouter(c)

    filtres = (texte, spec, statut)
    if st.session_state.get("m_filtres") != filtres:
        st.session_state.m_filtres, st.session_state.m_page = filtres, 1
    liste, total = c.liste_medecins(*filtres, page=st.session_state.m_page - 1, taille=PAR_PAGE)
    pages = max(1, -(-total // PAR_PAGE))
    if st.session_state.m_page > pages:
        st.session_state.m_page = pages
        st.rerun()
    n = st.session_state.m_page

    with st.container(key="carte_liste"):
        section("Liste des médecins", "patients")
        with st.container(key="entete"):
            for col, t in zip(st.columns(LARGEURS), ["#", "Médecin", "Spécialité", "Téléphone", "Email",
                                                     "Prochain rendez-vous", "Statut", "Actions"]):
                col.html(f'<div class="cf-c"><b>{t}</b></div>')
        for i, m in enumerate(liste, (n - 1) * PAR_PAGE + 1):
            with st.container(key=f"ligne_{m['_id']}"):
                col = st.columns(LARGEURS, vertical_alignment="center")
                col[0].html(_cellule(str(i)))
                col[1].html(ui.personne(m["nom"], "", 34))
                couleur = COULEURS.get(m["specialite"], "vert")
                col[2].html(f'<span class="cf-b {couleur}">{e(m["specialite"])}</span>')
                col[3].html(_cellule(m.get("telephone"), "tel"))
                col[4].html(_cellule(m.get("email"), "mail"))
                r = m["prochain"]
                col[5].html(_cellule(f"{ui.date_fr(r['date'], True)} à {r['heure']}" if r else "", "date"))
                col[6].html(f'<span class="cf-b {"vert" if m["actif"] else "gris"}">● {"Actif" if m["actif"] else "Inactif"}</span>')
                with col[7].container(key=f"actions_{m['_id']}", horizontal=True, gap="small"):
                    if st.button("", key=f"act_see_{m['_id']}", icon=":material/visibility:", help="Voir"):
                        _voir(m)
                    if st.button("", key=f"act_edit_{m['_id']}", icon=":material/edit:", help="Modifier"):
                        _modifier(c, m)
                    if st.button("", key=f"act_del_{m['_id']}", icon=":material/delete:", help="Supprimer"):
                        _supprimer(c, m)
        if not liste:
            st.info("Aucun médecin ne correspond à ces critères.")
        with st.container(horizontal=True, horizontal_alignment="distribute", vertical_alignment="center"):
            debut = (n - 1) * PAR_PAGE + 1 if total else 0
            st.caption(f"Affichage de {debut} à {(n - 1) * PAR_PAGE + len(liste)} sur {total} médecins", width="content")
            with st.container(key="pagination", horizontal=True, width="content", gap="small"):
                def aller(x):
                    st.session_state.m_page = x
                st.button("", key="prec", icon=":material/chevron_left:", disabled=n == 1, on_click=aller, args=(n - 1,))
                for j, x in enumerate(_numeros(n, pages)):
                    if x is None:
                        st.button("…", key=f"pts_{j}", type="tertiary", disabled=True)
                    else:
                        st.button(str(x), key=f"page_{x}", type="primary" if x == n else "tertiary", on_click=aller, args=(x,))
                st.button("", key="suiv", icon=":material/chevron_right:", disabled=n == pages, on_click=aller, args=(n + 1,))
