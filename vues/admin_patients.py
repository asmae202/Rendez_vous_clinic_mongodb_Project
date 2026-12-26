"""Page "Gestion des patients" de l'administrateur."""
from datetime import date, datetime
from html import escape as e

import streamlit as st

import ui
from donnees_reference import VILLES
from services import ErreurMetier
from sms import notifier

PAR_PAGE = 5
STATUTS = {"Actif": "vert", "Inactif": "jaune"}
LARGEURS = [.45, 2, 1.1, 1.75, .8, 1, 1.45, 1.9]

CSS = """<style>
[data-testid="stAppViewContainer"]{background:#F4F7FB}
[data-testid="stAppViewContainer"]::after,.cf-feuille{display:none}
.stMainBlockContainer{padding-left:2rem;padding-right:2rem}
.pt-titre{border-left:6px solid #008F3D;padding-left:1.5rem;margin:.3rem 0 .2rem}
.pt-titre b{display:block;font-size:2.2rem;line-height:1.15;color:#0b1446}.pt-titre span{color:#1c2756;font-size:1.05rem}
.pt-kpis{display:grid;grid-template-columns:repeat(4,1fr);gap:1.2rem}
.pt-kpi{display:flex;align-items:center;gap:1.3rem;background:#fff;border-radius:18px;height:98px;padding:0 1.4rem;box-shadow:0 6px 24px rgba(16,40,80,.06)}
.pt-kpi i{width:66px;height:66px;border-radius:50%;display:flex;align-items:center;justify-content:center;flex:none}
.pt-kpi b{display:block;font-size:1.9rem;line-height:1.1;color:#0b1446}
.pt-kpi .cf-b{margin-left:auto;align-self:flex-end;margin-bottom:1.1rem}
.st-key-carte_liste{padding:1rem 1.1rem;border-radius:18px}
.st-key-carte_liste [data-testid="stVerticalBlock"]{gap:.25rem}
.st-key-carte_liste input{height:46px}
.st-key-carte_liste button[kind="primary"]{border-radius:999px;min-height:46px}
.st-key-entete{background:#eaf6f1;border-radius:10px;padding:.2rem .6rem}
[class*="st-key-ligne_"]{border-bottom:1px solid #edf2f4;padding:.2rem .6rem}
.cf-c{display:flex;align-items:center;height:36px;white-space:nowrap;overflow:hidden;color:#0b1446}
.cf-c span{overflow:hidden;text-overflow:ellipsis}
[class*="st-key-act_"] button{width:38px;min-height:34px;height:34px;padding:0;border:none;border-radius:10px;background:#e2f6ed;color:#008F3D}
[class*="st-key-act_edit"] button{background:#fff;border:1px solid #dfe5ef;color:#0b1446}
[class*="st-key-act_not"] button{background:#ece6ff;color:#4b2ca8}
[class*="st-key-act_del"] button{background:#fde6e8;color:#c62828}
.st-key-pagination button{min-width:40px;min-height:40px;border-radius:10px}
.st-key-pagination button[kind="primary"]{border-radius:10px;min-height:40px}
</style>"""


TRAITS = {
    "tel": ('#008F3D', '<path d="M5 3h4l2 5-3 2a12 12 0 0 0 6 6l2-3 5 2v4c0 1-1 2-2 2C10 21 3 14 3 5c0-1 1-2 2-2Z"/>'),
    "mail": ('#008F3D', '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="M3 7l9 6 9-6"/>'),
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
            cin = cin.strip().upper()
            if not cin:
                st.error("Le CIN est obligatoire.")
                return
            if c.base.patients.find_one({"cin": cin, "_id": {"$ne": p.get("_id")}}):
                st.error("Ce CIN est déjà utilisé par un autre patient.")
                return
            try:
                if patient:
                    c.modifier_patient(p["_id"], nom, sexe, naissance, tel, ville, cin, email)
                else:
                    c.ajouter_patient(nom, sexe, naissance, tel, ville, [], cin=cin, email=email)
            except ErreurMetier as err:
                st.error(str(err))
            else:
                st.cache_data.clear()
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
            st.cache_data.clear()
            ui.message("Patient supprimé.")
            st.rerun()


@st.dialog("Envoyer une notification")
def _notifier(c, p):
    st.caption(f"{p['nom']} : site, email et SMS")
    message = st.text_area("Message", max_chars=160)
    if st.button("Envoyer", type="primary", disabled=not message.strip(), width="stretch"):
        res = notifier(c.base, f"manuel-{datetime.now():%Y%m%d%H%M%S%f}", p, message.strip())
        ui.message(res or "Notifications désactivées dans les paramètres")
        st.rerun()


def _age(naissance):
    if not naissance:
        return "—"
    auj = date.today()
    return f"{auj.year - naissance.year - ((auj.month, auj.day) < (naissance.month, naissance.day))} ans"


def _kpi_patient(trait, couleur, fond, valeur, libelle, v):
    image = ui.image_svg(f'<g fill="none" stroke="{couleur}" stroke-width="2" stroke-linecap="round" '
                         f'stroke-linejoin="round">{trait}</g>', "0 0 24 24", 36, 36)
    badge = "" if v is None else (f'<span class="cf-b {"vert" if v >= 0 else "rouge"}">'
                                  f'{"↑" if v >= 0 else "↓"} {v:+d}%</span>')
    return (f'<div class="pt-kpi"><i style="background:{fond}">{image}</i>'
            f'<div><b>{ui.nombre(valeur)}</b>{libelle}</div>{badge}</div>')


def _numeros(page, pages):
    if pages <= 6:
        return list(range(1, pages + 1))
    if page <= 4:
        return [1, 2, 3, 4, 5, None, pages]
    if page >= pages - 3:
        return [1, None] + list(range(pages - 4, pages + 1))
    return [1, None, page - 1, page, page + 1, None, pages]


@st.cache_data(ttl=60, show_spinner=False)
def _stats(_c):
    return _c.stats_patients()


def page(c, entete, kpi, section):
    st.html(CSS)
    st.html('<div class="pt-titre"><b>Gestion des patients</b>'
            '<span>Ajouter, consulter, modifier et gérer les dossiers patients</span></div>')
    s = _stats(c)
    st.html('<div class="pt-kpis">'
            + _kpi_patient(ui.ICONES["patients"], "#008F3D", "#e3f8eb", s["total"], "Patients total", s["v_total"])
            + _kpi_patient('<circle cx="12" cy="12" r="9"/><path d="M8 12l3 3 5-6"/>', "#008F3D", "#e3f8eb",
                           s["actifs"], "Patients actifs", s["v_actifs"])
            + _kpi_patient('<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>', "#e8740c", "#fff0df",
                           s["inactifs"], "Patients inactifs", s["v_inactifs"])
            + _kpi_patient('<rect x="3" y="5" width="18" height="16" rx="3"/><path d="M3 10h18M8 3v4M16 3v4"/>',
                           "#3a1fd0", "#ece6ff", s["nouveaux"], "Nouveaux ce mois", s["v_nouveaux"])
            + '</div>')

    with st.container(key="carte_liste"):
        x, y, z, w = st.columns([2.9, 1.5, 1.5, 1.2], vertical_alignment="center")
        texte = x.text_input("Recherche", placeholder="Rechercher un patient (nom, CIN, téléphone...)",
                             icon=":material/search:", label_visibility="collapsed")
        statut = y.selectbox("Statut", [None, "Actif", "Inactif"], label_visibility="collapsed",
                             format_func=lambda v: v or "Tous les statuts")
        tri = z.selectbox("Tri", ["date", "nom", "age"], label_visibility="collapsed",
                          format_func={"date": "Trier par date d'inscription", "nom": "Trier par nom",
                                       "age": "Trier par âge"}.get)
        if w.button("Ajouter un patient", type="primary", icon=":material/add:", width="stretch"):
            _ajouter(c)

        filtres = (texte, statut, tri)
        if st.session_state.get("p_filtres") != filtres:          # nouveau filtre : retour a la page 1
            st.session_state.p_filtres, st.session_state.p_page = filtres, 1
        liste, total = c.liste_patients(*filtres, page=st.session_state.p_page - 1, taille=PAR_PAGE)
        pages = max(1, -(-total // PAR_PAGE))
        if st.session_state.p_page > pages:
            st.session_state.p_page = pages
            st.rerun()
        n = st.session_state.p_page

        with st.container(key="entete"):
            for col, t in zip(st.columns(LARGEURS), ["#", "Nom et Prénom", "CIN", "Téléphone", "Âge", "Statut",
                                                     "Date d'inscription", "Actions"]):
                col.html(f'<div class="cf-c"><b>{t}</b></div>')
        for i, p in enumerate(liste, (n - 1) * PAR_PAGE + 1):
            with st.container(key=f"ligne_{p['_id']}"):
                col = st.columns(LARGEURS, vertical_alignment="center")
                for k, valeur in enumerate([str(i), p["nom"], p.get("cin"), p.get("telephone"),
                                            _age(p.get("date_naissance"))]):
                    col[k].html(_cellule(valeur))
                col[5].html(f'<span class="cf-b {STATUTS[p["statut"]]}">{p["statut"]}</span>')
                col[6].html(_cellule(ui.date_fr(p["date_ajout"], True) if p.get("date_ajout") else ""))
                with col[7].container(horizontal=True, gap="small"):
                    if st.button("", key=f"act_see_{p['_id']}", icon=":material/visibility:", help="Voir"):
                        _voir(p)
                    if st.button("", key=f"act_edit_{p['_id']}", icon=":material/edit:", help="Modifier"):
                        _modifier(c, p)
                    if st.button("", key=f"act_not_{p['_id']}", icon=":material/notifications:", help="Notifier"):
                        _notifier(c, p)
                    if st.button("", key=f"act_del_{p['_id']}", icon=":material/delete:", help="Supprimer"):
                        _supprimer(c, p)
        if not liste:
            st.info("Aucun patient ne correspond à ces critères.")
        with st.container(horizontal=True, horizontal_alignment="distribute", vertical_alignment="center"):
            debut = (n - 1) * PAR_PAGE + 1 if total else 0
            st.caption(f"Affichage de {debut} à {(n - 1) * PAR_PAGE + len(liste)} sur {ui.nombre(total)} patients",
                       width="content")
            with st.container(key="pagination", horizontal=True, width="content", gap="small"):
                def aller(v):
                    st.session_state.p_page = v
                st.button("", key="prec", icon=":material/chevron_left:", disabled=n == 1, on_click=aller, args=(n - 1,))
                for j, v in enumerate(_numeros(n, pages)):
                    if v is None:
                        st.button("…", key=f"pts_{j}", type="tertiary", disabled=True)
                    else:
                        st.button(str(v), key=f"page_{v}", type="primary" if v == n else "secondary",
                                  on_click=aller, args=(v,))
                st.button("", key="suiv", icon=":material/chevron_right:", disabled=n == pages, on_click=aller, args=(n + 1,))
