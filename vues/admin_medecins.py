"""Page "Gestion des medecins" de l'administrateur."""
from html import escape as e

import streamlit as st

import ui
from donnees_reference import SPECIALITES
from services import ErreurMetier
from vues.admin_patients import CSS, _cellule, _kpi_patient, _numeros

PAR_PAGE = 5
LARGEURS = [.4, 2, .95, 1.55, 1.55, 2.3, .85, 1.45]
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
        cin = st.text_input("CIN", m.get("cin", ""))
        actif = st.toggle("Actif", m.get("actif", True)) if medecin else True
        if st.form_submit_button("Enregistrer", type="primary", width="stretch"):
            cin = cin.strip().upper()
            if not cin or not tel.strip():
                st.error("Le CIN et le téléphone sont obligatoires.")
                return
            if c.base.medecins.find_one({"cin": cin, "_id": {"$ne": m.get("_id")}}):
                st.error("Ce CIN est déjà utilisé par un autre médecin.")
                return
            try:
                if medecin:
                    c.modifier_medecin(m["_id"], nom, spec, tel, exp, email, actif, cin=cin)
                else:
                    c.ajouter_medecin(nom, spec, tel, exp, email=email, cin=cin)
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
    ui.details([("Numéro", m["_id"]), ("Nom", m["nom"]), ("CIN", m.get("cin") or "—"), ("Spécialité", m["specialite"]),
                ("Téléphone", m.get("telephone") or "—"), ("Email", m.get("email") or "—"),
                ("Expérience", f"{m.get('experience', 0)} ans"), ("Statut", "Actif" if m["actif"] else "Inactif")])


@st.dialog("Supprimer le médecin")
def _supprimer(c, m):
    historique = c.base.rendez_vous.count_documents({"medecin._id": m["_id"]}, limit=1)
    if historique:
        st.warning(f"{m['nom']} a des rendez-vous : la suppression effacerait le lien avec l'historique.")
        if m["actif"] and st.button("Désactiver ce médecin", type="primary"):
            c.changer_activite(m["_id"], False)
            ui.message("Médecin désactivé.")
            st.rerun()
        if not m["actif"]:
            st.info("Ce médecin est déjà désactivé.")
        return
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
    st.html('<div class="pt-titre"><b>Gestion des médecins</b>'
            '<span>Ajouter, consulter, modifier et gérer les médecins de la clinique</span></div>')
    total_med = c.base.medecins.count_documents({})
    actifs = c.base.medecins.count_documents({"actif": True})
    st.html('<div class="pt-kpis">'
            + _kpi_patient('<circle cx="12" cy="8" r="4"/><path d="M4 21c0-5 4-7 8-7s8 2 8 7"/>', "#008F3D", "#e3f8eb",
                           total_med, "Médecins", None)
            + _kpi_patient('<path d="M12 3l9 5-9 5-9-5zM3 12l9 5 9-5M3 16l9 5 9-5"/>', "#3a1fd0", "#ece6ff",
                           len(c.base.medecins.distinct("specialite")), "Spécialités", None)
            + _kpi_patient('<circle cx="12" cy="12" r="9"/><path d="M8 12l3 3 5-6"/>', "#008F3D", "#e3f8eb",
                           actifs, "Actifs", None)
            + _kpi_patient('<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>', "#e8740c", "#fff0df",
                           total_med - actifs, "Inactifs", None)
            + '</div>')

    with st.container(key="carte_liste"):
        a, b, d, f = st.columns([2.8, 1.35, 1.2, 1.2], vertical_alignment="center")
        texte = a.text_input("Recherche", placeholder="Rechercher un médecin (nom, CIN, spécialité...)",
                             icon=":material/search:", label_visibility="collapsed")
        spec = b.selectbox("Spécialité", [None] + list(SPECIALITES), label_visibility="collapsed",
                           format_func=lambda x: x or "Toutes les spécialités")
        statut = d.selectbox("Statut", [None, True, False], label_visibility="collapsed",
                             format_func={None: "Tous les statuts", True: "Actif", False: "Inactif"}.get)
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

        with st.container(key="entete"):
            for col, t in zip(st.columns(LARGEURS), ["#", "Nom et Prénom", "CIN", "Spécialité", "Téléphone",
                                                     "Email", "Statut", "Actions"]):
                col.html(f'<div class="cf-c"><b>{t}</b></div>')
        for i, m in enumerate(liste, (n - 1) * PAR_PAGE + 1):
            with st.container(key=f"ligne_{m['_id']}"):
                col = st.columns(LARGEURS, vertical_alignment="center")
                col[0].html(_cellule(str(i)))
                col[1].html(_cellule(m["nom"]))
                col[2].html(_cellule(m.get("cin")))
                couleur = COULEURS.get(m["specialite"], "vert")
                col[3].html(f'<span class="cf-b {couleur}">{e(m["specialite"])}</span>')
                col[4].html(_cellule(m.get("telephone")))
                col[5].html(_cellule(m.get("email")))
                col[6].html(f'<span class="cf-b {"vert" if m["actif"] else "jaune"}">{"Actif" if m["actif"] else "Inactif"}</span>')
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
                        st.button(str(x), key=f"page_{x}", type="primary" if x == n else "secondary", on_click=aller, args=(x,))
                st.button("", key="suiv", icon=":material/chevron_right:", disabled=n == pages, on_click=aller, args=(n + 1,))
