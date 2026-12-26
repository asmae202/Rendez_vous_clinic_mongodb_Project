"""Page "Gestion des patients" de l'administrateur."""
from datetime import date, datetime
from html import escape as e

import streamlit as st

import ui
from donnees_reference import VILLES
from services import ErreurMetier

PAR_PAGE = 5
STATUTS = {"Actif": "vert", "En suivi": "bleu", "Inactif": "gris"}
LARGEURS = [.4, 2.1, 1.1, 1.55, 2.1, 1.35, 1.1, 1.3]

CSS = """<style>
.cf-c{display:flex;align-items:center;gap:.45rem;height:34px;font-size:.9rem;white-space:nowrap;overflow:hidden}
.cf-c span{overflow:hidden;text-overflow:ellipsis}
.st-key-carte_filtres{padding:.7rem 1.1rem}
.st-key-carte_filtres input{height:40px}
.st-key-carte_filtres button[kind="primary"]{border-radius:10px;height:42px}
.st-key-carte_liste{padding:.7rem 1rem}
.st-key-carte_liste [data-testid="stVerticalBlock"]{gap:.2rem}
.st-key-entete{background:#f3f7f9;border-radius:10px;padding:.1rem .6rem;font-weight:700}
[class*="st-key-ligne_"]{border-bottom:1px solid #edf2f4;padding:.15rem .6rem}
.st-key-carte_liste p{margin:0;font-size:.9rem;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
[class*="st-key-act_"] button{width:38px;min-height:34px;height:34px;padding:0;border:none;border-radius:10px;background:#e2f6ed;color:#08804f}
[class*="st-key-act_del"] button{background:#fde6e8;color:#c62828}
.st-key-pagination button{min-width:36px;min-height:34px;height:34px;border-radius:9px}
</style>"""


TRAITS = {
    "tel": ('#08804f', '<path d="M5 3h4l2 5-3 2a12 12 0 0 0 6 6l2-3 5 2v4c0 1-1 2-2 2C10 21 3 14 3 5c0-1 1-2 2-2Z"/>'),
    "mail": ('#08804f', '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="M3 7l9 6 9-6"/>'),
    "date": ('#26314a', '<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M3 10h18M8 3v4M16 3v4"/>'),
}


def _cellule(texte, icone=None):
    image = ""
    if icone:
        couleur, trait = TRAITS[icone]
        image = ui.image_svg(f'<g fill="none" stroke="{couleur}" stroke-width="2">{trait}</g>', "0 0 24 24", 18, 18)
    return f'<div class="cf-c">{image}<span>{e(texte or "—")}</span></div>'


def _infos(c, patient=None):
    """Formulaire d'ajout (patient=None) ou de modification."""
    p = patient or {}
    with st.form("fiche"):
        nom = st.text_input("Nom complet", p.get("nom", ""))
        a, b = st.columns(2)
        cin = a.text_input("CIN", p.get("cin", ""))
        sexe = b.selectbox("Sexe", ["F", "M"], index=1 if p.get("sexe") == "M" else 0)
        tel = a.text_input("Téléphone", p.get("telephone", ""))
        email = b.text_input("Email", p.get("email", ""))
        naissance = a.date_input("Date de naissance", p.get("date_naissance", date(2000, 1, 1)), min_value=date(1900, 1, 1),
                                 max_value=date.today())
        villes = list(VILLES) + ([p["ville"]] if p.get("ville") and p["ville"] not in VILLES else [])
        ville = b.selectbox("Ville", villes, index=villes.index(p["ville"]) if p.get("ville") else 0)
        if st.form_submit_button("Enregistrer", type="primary", width="stretch"):
            try:
                if patient:
                    c.modifier_patient(p["_id"], nom, sexe, naissance, tel, ville, cin, email)
                else:
                    c.ajouter_patient(nom, sexe, naissance, tel, ville, [], cin=cin, email=email)
            except ErreurMetier as err:
                st.error(str(err))
            else:
                ui.message("Patient enregistré.")
                st.rerun()


@st.dialog("Ajouter un patient")
def _ajouter(c):
    _infos(c)


@st.dialog("Modifier le patient")
def _modifier(c, p):
    _infos(c, p)


@st.dialog("Fiche du patient")
def _voir(p):
    ui.details([("Numéro", p["_id"]), ("Nom", p["nom"]), ("CIN", p.get("cin") or "—"), ("Téléphone", p.get("telephone") or "—"),
                ("Email", p.get("email") or "—"), ("Ville", p.get("ville") or "—"),
                ("Naissance", ui.date_fr(p["date_naissance"], True) if p.get("date_naissance") else "—"),
                ("Allergies", ", ".join(p.get("allergies", [])) or "Aucune")])


@st.dialog("Supprimer le patient")
def _supprimer(c, p):
    st.write(f"Supprimer définitivement {p['nom']} ({p['_id']}) ?")
    if st.button("Supprimer", type="primary"):
        try:
            c.supprimer_patient(p["_id"])
        except ErreurMetier as err:
            st.error(str(err))
        else:
            ui.message("Patient supprimé.")
            st.rerun()


def _numeros(page, pages):
    if pages <= 6:
        return list(range(1, pages + 1))
    if page <= 4:
        return [1, 2, 3, 4, 5, None, pages]
    if page >= pages - 3:
        return [1, None] + list(range(pages - 4, pages + 1))
    return [1, None, page - 1, page, page + 1, None, pages]


def page(c, entete, kpi, section):
    st.html(CSS)
    entete("Gestion des patients", "Liste et suivi des patients de la clinique")
    s = c.stats_patients()
    k = st.columns(3)
    with k[0]:
        kpi("pt", "patients", "#08804f", "#e2f6ed", s["total"], "Patients", s["v_total"])
    with k[1]:
        kpi("pn", "ajout", "#08804f", "#e2f6ed", s["nouveaux"], "Nouveaux patients", s["v_nouveaux"])
    with k[2]:
        kpi("pa", "coeur", "#08804f", "#e2f6ed", s["actifs"], "Patients actifs", s["v_actifs"])

    with st.container(key="carte_filtres"):
        a, b, d, f, g = st.columns([2.7, 1.1, 1.1, 1.35, 1.2], vertical_alignment="center")
        texte = a.text_input("Recherche", placeholder="Rechercher un patient (nom, CIN, téléphone...)",
                             icon=":material/search:", label_visibility="collapsed")
        sexe = b.selectbox("Sexe", [None, "F", "M"], label_visibility="collapsed",
                           format_func=lambda x: "Sexe : " + {None: "Tous", "F": "Femmes", "M": "Hommes"}[x])
        statut = d.selectbox("Statut", [None] + list(STATUTS), label_visibility="collapsed",
                             format_func=lambda x: f"Statut : {x or 'Tous'}")
        periode = f.selectbox("Date", [None, 7, 30, 365], label_visibility="collapsed",
                              format_func=lambda x: {None: "Date d'inscription", 7: "7 derniers jours",
                                                     30: "30 derniers jours", 365: "12 derniers mois"}[x])
        if g.button("Ajouter un patient", type="primary", icon=":material/add:", width="stretch"):
            _ajouter(c)

    filtres = (texte, sexe, statut, periode)
    if st.session_state.get("p_filtres") != filtres:          # nouveau filtre : retour a la page 1
        st.session_state.p_filtres, st.session_state.p_page = filtres, 1
    liste, total = c.liste_patients(*filtres, page=st.session_state.p_page - 1, taille=PAR_PAGE)
    pages = max(1, -(-total // PAR_PAGE))
    if st.session_state.p_page > pages:
        st.session_state.p_page = pages
        st.rerun()
    n = st.session_state.p_page

    with st.container(key="carte_liste"):
        section("Liste des patients", "personne")
        with st.container(key="entete"):
            for col, t in zip(st.columns(LARGEURS), ["#", "Patient", "CIN", "Téléphone", "Email", "Date d'inscription",
                                                     "Statut", "Actions"]):
                col.html(f'<div class="cf-c"><b>{t}</b></div>')
        for i, p in enumerate(liste, (n - 1) * PAR_PAGE + 1):
            with st.container(key=f"ligne_{p['_id']}"):
                col = st.columns(LARGEURS, vertical_alignment="center")
                col[0].html(_cellule(str(i)))
                col[1].html(ui.personne(p["nom"], "", 34))
                col[2].html(_cellule(p.get("cin")))
                col[3].html(_cellule(p.get("telephone"), "tel"))
                col[4].html(_cellule(p.get("email"), "mail"))
                col[5].html(_cellule(ui.date_fr(p["date_ajout"], True) if p.get("date_ajout") else "", "date"))
                col[6].html(f'<span class="cf-b {STATUTS[p["statut"]]}">● {p["statut"]}</span>')
                with col[7].container(horizontal=True, gap="small"):
                    if st.button("", key=f"act_see_{p['_id']}", icon=":material/visibility:", help="Voir"):
                        _voir(p)
                    if st.button("", key=f"act_edit_{p['_id']}", icon=":material/edit:", help="Modifier"):
                        _modifier(c, p)
                    if st.button("", key=f"act_del_{p['_id']}", icon=":material/delete:", help="Supprimer"):
                        _supprimer(c, p)
        if not liste:
            st.info("Aucun patient ne correspond à ces critères.")
        with st.container(horizontal=True, horizontal_alignment="distribute", vertical_alignment="center"):
            debut = (n - 1) * PAR_PAGE + 1 if total else 0
            st.caption(f"Affichage de {debut} à {(n - 1) * PAR_PAGE + len(liste)} sur {ui.nombre(total)} patients",
                       width="content")
            with st.container(key="pagination", horizontal=True, width="content", gap="small"):
                def aller(x):
                    st.session_state.p_page = x
                st.button("", key="prec", icon=":material/chevron_left:", disabled=n == 1, on_click=aller, args=(n - 1,))
                for j, x in enumerate(_numeros(n, pages)):
                    if x is None:
                        st.button("…", key=f"pts_{j}", type="tertiary", disabled=True)
                    else:
                        st.button(str(x), key=f"page_{x}", type="primary" if x == n else "tertiary", on_click=aller, args=(x,))
                st.button("", key="suiv", icon=":material/chevron_right:", disabled=n == pages, on_click=aller, args=(n + 1,))
