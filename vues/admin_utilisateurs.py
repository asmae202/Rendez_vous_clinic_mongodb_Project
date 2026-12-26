"""Page "Gestion des utilisateurs" de l'administrateur : toutes les donnees viennent de la collection comptes."""
from html import escape as e

import streamlit as st

import ui
from services import ErreurMetier
from vues.admin_patients import CSS, _cellule, _numeros
from vues.parametres import roles_personnalises

PAR_PAGE = 5
LARGEURS = [.4, 2.1, 2.5, 1.4, 1.35, 1, 1.35]
ROLES_BASE = {"Admin": ("Administrateur", "violet"), "Secrétaire": ("Secrétaire", "jaune"),
              "Médecin": ("Médecin", "vert"), "Patient": ("Patient", "bleu")}


def _roles(c):
    resultat = dict(ROLES_BASE)
    for nom, data in roles_personnalises(c.base).items():
        resultat[nom] = (data.get("nom", nom), "bleu")
    return resultat


def _enregistrer(action, message):
    try:
        action()
    except ErreurMetier as err:
        st.error(str(err))
    else:
        ui.message(message)
        st.rerun()


@st.dialog("Ajouter un utilisateur")
def _ajouter(c):
    roles = _roles(c)
    role = st.selectbox("Rôle", list(roles), format_func=lambda r: roles[r][0])
    nom = ""
    if role in ("Médecin", "Patient"):
        if role == "Médecin":
            fiches = c.medecins()
        else:
            fiches = c.chercher_patients(st.text_input("Rechercher le patient"), taille=20)[0]
        fiche = st.selectbox(role, fiches, format_func=lambda f: f"{f['nom']} · {f['_id']}")
        identifiant = fiche["_id"] if fiche else ""
        st.caption(f"Identifiant de connexion : {identifiant or '—'}")
    else:
        nom = st.text_input("Nom complet")
        identifiant = st.text_input("Identifiant de connexion")
    email = st.text_input("Email")
    mdp = st.text_input("Mot de passe (8 caractères minimum)", type="password")
    if st.button("Créer le compte", type="primary", width="stretch"):
        _enregistrer(lambda: c.creer_utilisateur(identifiant, role, mdp, email, nom), "Compte créé.")


@st.dialog("Modifier l'utilisateur")
def _modifier(c, u, moi):
    roles = _roles(c)
    choix_roles = list(roles)
    role_actuel = u.get("role", "Patient")
    if role_actuel not in choix_roles:
        choix_roles.append(role_actuel)
        roles[role_actuel] = (role_actuel, "bleu")
    role = st.selectbox("Rôle", choix_roles, index=choix_roles.index(role_actuel),
                        format_func=lambda r: roles[r][0])
    nom = st.text_input("Nom", u["nom"]) if role not in ("Médecin", "Patient") else ""
    email = st.text_input("Email", u["email"])
    mdp = st.text_input("Nouveau mot de passe (laisser vide pour le garder)", type="password")
    actif = st.toggle("Compte actif", u["actif"], disabled=u["_id"] == moi)
    if st.button("Enregistrer", type="primary", width="stretch"):
        _enregistrer(lambda: c.modifier_utilisateur(u["_id"], email, actif, mdp, nom, role), "Compte modifié.")


@st.dialog("Détails du compte")
def _voir(u, roles):
    ui.details([("Identifiant", u["_id"]), ("Nom", u["nom"]), ("Rôle", roles.get(u["role"], (u["role"], "bleu"))[0]), ("Email", u["email"] or "—"),
                ("Date d'ajout", ui.date_fr(u["date_ajout"], True) if u.get("date_ajout") else "—"),
                ("Statut", "Actif" if u["actif"] else "Inactif")])


@st.dialog("Supprimer le compte")
def _supprimer(c, u, moi):
    if u["_id"] == moi:
        st.info("Vous ne pouvez pas supprimer votre propre compte.")
        return
    st.write(f"Supprimer le compte de {u['nom']} ? La fiche et l'historique sont conservés.")
    if st.button("Supprimer", type="primary"):
        _enregistrer(lambda: c.supprimer_utilisateur(u["_id"]), "Compte supprimé.")


def page(c, entete, kpi, section):
    st.html(CSS)
    st.html('<style>[class*="st-key-actions_"]{flex-wrap:nowrap!important}</style>')
    moi = st.session_state.compte_id
    entete("Gestion des utilisateurs", "Administration des comptes et des accès")
    tous = c.comptes_detailles()
    ROLES = _roles(c)
    k = st.columns(5)
    cartes = [("ut", "patients", "#008F3D", "#e2f6ed", None, "Utilisateurs"),
              ("um", "medecins", "#6d3fd1", "#ece6ff", "Médecin", "Médecins"),
              ("up", "personne", "#0e7fc4", "#e0f1fc", "Patient", "Patients"),
              ("us", "casque", "#c8850c", "#fff3df", "Secrétaire", "Secrétaires"),
              ("ua", "bouclier", "#6d3fd1", "#ece6ff", "Admin", "Administrateurs")]
    for col, (cle, icone, couleur, fond, role, libelle) in zip(k, cartes):
        with col:
            kpi(cle, icone, couleur, fond, sum(1 for u in tous if role in (None, u["role"])), libelle,
                c.croissance("comptes") if role is None else None)

    with st.container(key="carte_filtres"):
        a, b, d, f = st.columns([2.8, 1.65, 1.65, 1.55], vertical_alignment="center")
        texte = a.text_input("Recherche", placeholder="Rechercher un utilisateur (nom, email...)",
                             icon=":material/search:", label_visibility="collapsed").strip().lower()
        role = b.selectbox("Rôle", [None] + list(ROLES), label_visibility="collapsed",
                           format_func=lambda r: f"Rôle : {ROLES[r][0] if r else 'Tous'}")
        statut = d.selectbox("Statut", [None, True, False], label_visibility="collapsed",
                             format_func=lambda x: "Statut : " + {None: "Tous", True: "Actif", False: "Inactif"}[x])
        if f.button("Ajouter un utilisateur", type="primary", icon=":material/add:", width="stretch"):
            _ajouter(c)

    filtres = (texte, role, statut)
    if st.session_state.get("u_filtres") != filtres:
        st.session_state.u_filtres, st.session_state.u_page = filtres, 1
    trouves = [u for u in tous if (role is None or u["role"] == role) and (statut is None or u["actif"] == statut)
               and (not texte or any(texte in x.lower() for x in (u["nom"], u["email"], u["_id"])))]
    total = len(trouves)
    pages = max(1, -(-total // PAR_PAGE))
    n = st.session_state.u_page = min(st.session_state.u_page, pages)
    liste = trouves[(n - 1) * PAR_PAGE:n * PAR_PAGE]

    with st.container(key="carte_liste"):
        section("Liste des utilisateurs", "patients")
        with st.container(key="entete"):
            for col, t in zip(st.columns(LARGEURS), ["#", "Nom", "Email", "Rôle", "Date d'ajout", "Statut", "Actions"]):
                col.html(f'<div class="cf-c"><b>{t}</b></div>')
        for i, u in enumerate(liste, (n - 1) * PAR_PAGE + 1):
            with st.container(key=f"ligne_{u['_id']}"):
                col = st.columns(LARGEURS, vertical_alignment="center")
                col[0].html(_cellule(str(i)))
                col[1].html(ui.personne(u["nom"], "", 34))
                col[2].html(_cellule(u["email"], "mail"))
                libelle, couleur = ROLES.get(u["role"], (u["role"], "bleu"))
                col[3].html(f'<span class="cf-b {couleur}">{e(libelle)}</span>')
                col[4].html(_cellule(ui.date_fr(u["date_ajout"], True) if u.get("date_ajout") else "", "date"))
                col[5].html(f'<span class="cf-b {"vert" if u["actif"] else "gris"}">● {"Actif" if u["actif"] else "Inactif"}</span>')
                with col[6].container(key=f"actions_{u['_id']}", horizontal=True, gap="small"):
                    if st.button("", key=f"act_see_{u['_id']}", icon=":material/visibility:", help="Voir"):
                        _voir(u, ROLES)
                    if st.button("", key=f"act_edit_{u['_id']}", icon=":material/edit_square:", help="Modifier"):
                        _modifier(c, u, moi)
                    if st.button("", key=f"act_del_{u['_id']}", icon=":material/delete:", help="Supprimer"):
                        _supprimer(c, u, moi)
        if not liste:
            st.info("Aucun compte ne correspond à ces critères.")
        with st.container(horizontal=True, horizontal_alignment="distribute", vertical_alignment="center"):
            debut = (n - 1) * PAR_PAGE + 1 if total else 0
            st.caption(f"Affichage de {debut} à {(n - 1) * PAR_PAGE + len(liste)} sur {total} utilisateurs", width="content")
            with st.container(key="pagination", horizontal=True, width="content", gap="small"):
                def aller(x):
                    st.session_state.u_page = x
                st.button("", key="prec", icon=":material/chevron_left:", disabled=n == 1, on_click=aller, args=(n - 1,))
                for j, x in enumerate(_numeros(n, pages)):
                    if x is None:
                        st.button("…", key=f"pts_{j}", type="tertiary", disabled=True)
                    else:
                        st.button(str(x), key=f"page_{x}", type="primary" if x == n else "tertiary", on_click=aller, args=(x,))
                st.button("", key="suiv", icon=":material/chevron_right:", disabled=n == pages, on_click=aller, args=(n + 1,))
