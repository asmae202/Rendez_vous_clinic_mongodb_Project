"""Page Historique des activites : chiffres, filtres et tableau lus dans MongoDB (historique_activites)."""
from datetime import date, timedelta
from html import escape

import streamlit as st

import audit
import ui
from permissions import ErreurMetier
from vues.admin_patients import _numeros

PERIODES = {"tout": "Toute la période", "jour": "Aujourd’hui", "semaine": "7 derniers jours",
            "mois": "30 derniers jours", "perso": "Période personnalisée"}
VERT, ROUGE = "#008F3D", "#C4121A"
TRAITS = {
    "total": '<path d="M12 3l9 5-9 5-9-5zM3 12l9 5 9-5M3 16l9 5 9-5"/>',
    "ok": '<path d="M5 12.5l5 5L19 7"/>', "echec": '<path d="M6 6l12 12M18 6L6 18"/>',
    "date": '<rect x="4" y="5" width="16" height="16" rx="2"/><path d="M4 10h16M8 3v4M16 3v4"/>',
    "personne": '<circle cx="12" cy="8" r="4"/><path d="M5 21v-1a7 6 0 0 1 14 0v1"/>',
    "CREATION": '<path d="M12 5v14M5 12h14"/>', "MODIFICATION": '<path d="M4 20l1-5L16 4l4 4L9 19z"/>',
    "SUPPRESSION": '<path d="M4 7h16M9 7V4h6v3M6 7l1 14h10l1-14M10 11v6M14 11v6"/>',
    "CONSULTATION": '<path d="M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>',
    "NOTIFICATION": '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="M3 7l9 7 9-7"/>',
    "CONNEXION": '<path d="M14 4h5v16h-5M3 12h12M11 8l4 4-4 4"/>',
    "DECONNEXION": '<path d="M10 4H5v16h5M9 12h12M17 8l4 4-4 4"/>',
    "SAUVEGARDE": '<path d="M12 3v12M7 10l5 5 5-5M4 20h16"/>',
    "RESTAURATION": '<path d="M4 12a8 8 0 1 0 3-6M4 4v5h5"/>',
}
CSS = """<style>
.hi-titre{border-left:8px solid #008F3D;border-radius:4px;padding-left:1.4rem;margin:.2rem 0 .6rem}
.hi-titre b{display:block;font-size:2.2rem;line-height:1.2;color:#0b1446}.hi-titre span{color:#3d4766;font-size:1.1rem}
.hi-kpis{display:grid;grid-template-columns:repeat(3,1fr);gap:1.6rem}
.hi-kpi{display:flex;align-items:center;gap:1.5rem;padding:1.2rem 1.6rem;border-radius:14px;border:1px solid #E3E9F2;background:#fff;color:#0b1446}
.hi-kpi i{width:72px;height:72px;border-radius:50%;background:#e4f4ea;display:flex;align-items:center;justify-content:center;flex:none}
.hi-kpi span{font-size:1.1rem}.hi-kpi b{display:block;font-size:2.2rem;line-height:1.1}
.hi-kpi.ok{background:#eefaf2;border-color:#cfead9}.hi-kpi.ok b{color:#008F3D}
.hi-kpi.ko{background:#fdf0f2;border-color:#f3d3d8}.hi-kpi.ko i{background:#fcdfe2}.hi-kpi.ko b{color:#C4121A}
.hi-zone{overflow-x:auto}
.hi{width:100%;min-width:780px;border-collapse:collapse;border:none;color:#0b1446}
.hi th{background:#eaf6f1;text-align:left;padding:.85rem 1.3rem;border:none}
.hi td{padding:.65rem 1.3rem;border:none;border-top:1px solid #edf0f5;vertical-align:middle}
.hi .c{display:flex;align-items:center;gap:.8rem;white-space:nowrap}
.hi-b{display:inline-flex;align-items:center;gap:.4rem;padding:.2rem .9rem;border-radius:999px;font-weight:700;white-space:nowrap;background:#d8f5e2;color:#05661a}
.hi-b.ko{background:#fddfe2;color:#C4121A}
.st-key-hi_pages button{min-width:40px;min-height:40px;border-radius:8px!important}
.cf-feuille{display:none!important}
.stApp,[data-testid="stAppViewContainer"],[data-testid="stMain"]{background:#fbfcfe!important}
.st-key-carte_hi_table{box-shadow:none!important;border:1px solid #E3E9F2!important}
@media(max-width:760px){.hi-kpis{grid-template-columns:1fr}}
</style>"""


def _icone(nom, couleur="#0b1446", taille=20):
    dessin = (f'<g fill="none" stroke="{couleur}" stroke-width="2" stroke-linecap="round" '
              f'stroke-linejoin="round">{TRAITS.get(nom, TRAITS["total"])}</g>')
    return ui.image_svg(dessin, "0 0 24 24", taille, taille)


def _premiere_page():
    st.session_state.hi_page = 1


def _filtres():
    """Lit les filtres affiches : ils sont tous combinables et appliques des qu'ils changent."""
    a, b, d, f = st.columns([2.2, 1.1, 1.1, 1.1], gap="medium")
    mot = a.text_input("Rechercher", key="hi_f_mot", placeholder="Rechercher une activité…",
                       icon=":material/search:", label_visibility="collapsed", on_change=_premiere_page)
    return mot, b, d, f


def _periode(choix):
    auj = date.today()
    if choix == "perso":
        dates = st.date_input("Du – au", value=(), format="DD/MM/YYYY", key="hi_f_dates", on_change=_premiere_page)
        return tuple(dates)
    jours = {"jour": 0, "semaine": 6, "mois": 29}.get(choix)
    return () if jours is None else (auj - timedelta(days=jours), auj)


def section(c):
    st.html(CSS)
    st.html('<div class="hi-titre"><b>Historique des activités</b>'
            '<span>Suivez les opérations effectuées sur la plateforme.</span></div>')
    try:
        _contenu(c)
    except ErreurMetier as err:
        st.error(str(err))


@st.fragment(run_every="30s")       # les chiffres et le tableau se mettent a jour tout seuls
def _contenu(c):
    base = c.base
    if st.session_state.get("role") != "Admin":
        st.error("L’historique est réservé à l’administrateur.")
        return
    zone_chiffres = st.container()
    mot, col_qui, col_action, col_periode = _filtres()
    noms = sorted(n for n in base[audit.COLLECTION].distinct("user_name") if n)
    qui = col_qui.selectbox("Utilisateur", [None] + noms, key="hi_f_nom", label_visibility="collapsed",
                            format_func=lambda x: x or "Tous les utilisateurs", on_change=_premiere_page)
    action = col_action.selectbox("Action", [None] + list(audit.ACTIONS), key="hi_f_action",
                                  format_func=lambda x: audit.ACTIONS.get(x, "Toutes les actions"),
                                  label_visibility="collapsed", on_change=_premiere_page)
    choix = col_periode.selectbox("Période", list(PERIODES), key="hi_f_choix", format_func=PERIODES.get,
                                  label_visibility="collapsed", on_change=_premiere_page)
    periode = _periode(choix)
    with st.popover("Plus de filtres", type="tertiary", icon=":material/tune:"):
        statut = st.selectbox("Statut", [None] + list(audit.STATUTS), key="hi_f_statut",
                              format_func=lambda x: audit.STATUTS.get(x, "Tous"), on_change=_premiere_page)
        module = st.selectbox("Module", [None] + list(audit.MODULES), key="hi_f_module",
                              format_func=lambda x: audit.MODULES.get(x, "Tous"), on_change=_premiere_page)
        taille = st.segmented_control("Lignes par page", [5, 10, 20, 50], default=5, key="hi_f_taille",
                                      on_change=_premiere_page) or 5
    filtres = {"mot": mot, "user_name": qui, "action": action, "periode": periode, "status": statut,
               "module": module}

    liste, total, n = audit.rechercher(base, filtres, st.session_state.get("hi_page", 1), taille)
    st.session_state.hi_page = n
    _, reussies, echouees = audit.statistiques(base, filtres)
    zone_chiffres.html('<div class="hi-kpis">' + "".join(
        f'<div class="hi-kpi {classe}"><i>{_icone(dessin, couleur, 34)}</i><div><span>{titre}</span>'
        f'<b>{ui.nombre(valeur)}</b></div></div>'
        for classe, dessin, couleur, titre, valeur in (
            ("", "total", VERT, "Total des activités", total), ("ok", "ok", VERT, "Réussies", reussies),
            ("ko", "echec", ROUGE, "Échouées", echouees))) + "</div>")

    lignes = ""
    for x in liste:
        ok = x["status"] == "SUCCESS"
        couleur = ROUGE if x["action"] == "SUPPRESSION" else VERT
        lignes += (f'<tr><td><div class="c">{_icone("date")}{x["created_at"]:%d/%m/%Y %H:%M}</div></td>'
                   f'<td><div class="c">{_icone("personne")}{escape(x["user_name"])}</div></td>'
                   f'<td><div class="c">{_icone(x["action"], couleur)}{escape(audit.ACTIONS.get(x["action"], x["action"]))}</div></td>'
                   f'<td>{escape(x["description"])}</td>'
                   f'<td><span class="hi-b{"" if ok else " ko"}">{_icone("ok" if ok else "echec", "#05661a" if ok else ROUGE, 15)}'
                   f'{audit.STATUTS[x["status"]]}</span></td></tr>')
    with st.container(key="carte_hi_table"):
        st.html('<div class="hi-zone"><table class="hi"><tr><th>Date et heure</th><th>Utilisateur</th><th>Action</th>'
                f'<th>Description</th><th>Statut</th></tr>{lignes}</table></div>')
        if not liste:
            st.info("Aucune activité ne correspond à ces critères.")
        pages = max(1, -(-total // taille))
        with st.container(horizontal=True, horizontal_alignment="distribute", vertical_alignment="center"):
            debut = (n - 1) * taille + 1 if total else 0
            st.markdown(f"Affichage de {debut} à {(n - 1) * taille + len(liste)} sur {total} activités", width="content")
            with st.container(key="hi_pages", horizontal=True, width="content", gap="small"):
                def aller(p):
                    st.session_state.hi_page = p
                st.button("", key="hi_prec", icon=":material/chevron_left:", disabled=n == 1,
                          on_click=aller, args=(n - 1,))
                for j, p in enumerate(_numeros(n, pages)):
                    if p is None:
                        st.button("…", key=f"hi_pts_{j}", type="tertiary", disabled=True)
                    else:
                        st.button(str(p), key=f"hi_p_{p}", type="primary" if p == n else "secondary",
                                  on_click=aller, args=(p,))
                st.button("", key="hi_suiv", icon=":material/chevron_right:", disabled=n == pages,
                          on_click=aller, args=(n + 1,))
