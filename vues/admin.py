"""Interface ADMIN : statistiques (A5 et agregations), medecins, etat de la base."""
from datetime import date, datetime
from html import escape as e

import altair as alt
import pandas as pd
import streamlit as st

import ui
from donnees_reference import SPECIALITES
from vues.parametres import HERO_CSS
from vues.pdf_simple import excel, pdf
from vues import admin_consultations, admin_medecins, admin_patients, admin_rdv, admin_utilisateurs, login

VERTS = ["#07694a", "#17a06c", "#4fc79a", "#93dfc3", "#c3d3d6"]
COURTS = ["Janv", "Févr", "Mars", "Avr", "Mai", "Juin", "Juil", "Août", "Sept", "Oct", "Nov", "Déc"]


# Les statistiques lisent beaucoup de documents : on garde le resultat 60 secondes
@st.cache_data(ttl=60, show_spinner="Calcul des statistiques...")
def _stats(_c, nom, *args):
    return getattr(_c, nom)(*args)


def _mois(m):
    return f"{COURTS[int(m[5:]) - 1]} {m[2:4]}"


def _style(graphique, hauteur):
    return (graphique.properties(height=hauteur, background="transparent").configure_view(strokeWidth=0)
            .configure_axis(labelFont="Figtree", titleFont="Figtree", labelFontSize=13, titleFontSize=13, labelColor="#48536a",
                            titleColor="#48536a", gridColor="#edf2f4", domain=False, ticks=False)
            .configure_legend(labelFont="Figtree", labelFontSize=13, labelColor="#26314a", title=None)
            .configure_text(font="Figtree"))


def _barres(donnees, valeur, nom, titre_x):
    base = alt.Chart(pd.DataFrame(donnees)).encode(
        y=alt.Y(f"{nom}:N", sort="-x", title=None, axis=alt.Axis(labelLimit=190)),
        x=alt.X(f"{valeur}:Q", title=titre_x, axis=None), tooltip=[nom, valeur])
    barres = base.mark_bar(color="#17a06c", cornerRadiusEnd=5, height=16)
    textes = base.mark_text(align="left", dx=5, fontSize=13, color="#26314a").encode(text=f"{valeur}:Q")
    st.altair_chart(_style(barres + textes, max(180, 27 * len(donnees))), width="stretch")


ICONES_NAV = ["home", "group", "stethoscope", "calendar_month", "assignment", "person", "bar_chart"]
COULEURS_ROLES = {"Médecin": "vert", "Secrétaire": "violet", "Patient": "bleu", "Admin": "jaune"}

CSS = """<style>
.stMainBlockContainer{max-width:1536px;padding:0 3.2rem 4rem}
.st-key-nav{flex-wrap:wrap;border-radius:0;box-shadow:0 0 0 100vmax #fff;clip-path:inset(0 -100vmax);padding:.75rem 0}
.st-key-nav button{padding:.4rem .7rem;min-height:40px}
.st-key-nav .st-key-p_ms button[kind="primary"]{background:#08804f;color:#fff;border-radius:24px}
.st-key-engrenage button,.st-key-cloche button{border:none;background:transparent;box-shadow:none}
.st-key-nav [data-testid="stPopover"] button{border:none;background:transparent;box-shadow:none}
.stMainBlockContainer [data-testid="stVerticalBlock"]{gap:.75rem}
[class*="st-key-carte"]{padding:.8rem 1.1rem}
.st-key-carte_evolution,.st-key-carte_repartition{height:295px}
.st-key-carte_users,.st-key-carte_activites{height:232px}
.cf-rep{min-height:215px!important}
.st-key-nav .st-key-p_q button>div>div:last-child:not(:first-child),.st-key-nav .st-key-p_n button>div>div:last-child:not(:first-child){display:none}
.st-key-p_a button:before{content:"A";width:36px;height:36px;border-radius:50%;background:#08804f;color:#fff;display:flex;align-items:center;justify-content:center;font-weight:700;margin-right:.5rem}
.st-key-nav{flex-wrap:nowrap!important}
.st-key-nav>div{flex-shrink:0}
.st-key-nav [data-testid="stHorizontalBlock"],.st-key-nav [data-testid="stVerticalBlock"]{flex-wrap:nowrap!important}
.st-key-p_periode [data-baseweb="select"]>div{border-radius:999px}
.cf-feuille{position:fixed;bottom:0;pointer-events:none;z-index:0;width:4.3vw;mix-blend-mode:multiply}
.cf-logo small{display:block;font-size:.72rem;font-weight:500;letter-spacing:0;color:#26314a}
.cf-adm{position:relative;height:112px;margin:0 -3.2rem;display:flex;align-items:center;padding-left:4.6rem;overflow:hidden}
.cf-adm img{position:absolute;right:0;top:0;height:100%;width:60%;object-fit:cover;-webkit-mask-image:linear-gradient(90deg,transparent,#000 18%);mask-image:linear-gradient(90deg,transparent,#000 18%)}
.cf-adm div{position:relative;border-left:5px solid #0b8a5c;padding-left:1.1rem}
.cf-adm b{display:block;font-size:2.1rem;line-height:1.15;color:#101a33}
.cf-sec{display:flex;align-items:center;gap:.7rem;font-weight:750;font-size:1.25rem;color:#101a33}
.cf-fil{position:relative}
.cf-fil:before{content:"";position:absolute;left:5px;top:18px;bottom:18px;width:2px;background:#bfe6d5}
.cf-li{display:flex;align-items:center;gap:.8rem;height:38px;color:#26314a}
.cf-li i{width:12px;height:12px;border-radius:50%;background:#0b8a5c;flex:none;position:relative}
.cf-li .ic{width:32px;height:32px;border-radius:50%;background:#e2f6ed;display:flex;align-items:center;justify-content:center;flex:none}
.cf-li span{flex:1;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.cf-li small{color:#56617a;white-space:nowrap}
.st-key-carte_users .cf-t td{padding:.3rem .8rem}.st-key-carte_users .cf-t th{padding:.45rem .8rem}
.violet{background:#ece6ff;color:#4b2ca8}
.cf-kpi{display:flex;align-items:center;gap:.9rem}
.cf-kpi .i{width:58px;height:58px;border-radius:50%;display:flex;align-items:center;justify-content:center;flex:none}
.cf-kpi .v{font-size:1.6rem;font-weight:800;color:#101a33;line-height:1.1}
.cf-kpi .d{margin-left:auto;align-self:flex-end}
.cf-rep{display:flex;align-items:center;gap:1.4rem;flex-wrap:wrap;min-height:250px}
.cf-donut{position:relative;width:185px;height:185px;border-radius:50%;flex:none}
.cf-donut div{position:absolute;inset:32px;border-radius:50%;background:#fff;display:flex;flex-direction:column;align-items:center;justify-content:center}
.cf-donut b{font-size:1.4rem;color:#101a33}
.cf-leg{flex:1;min-width:170px}.cf-leg p{display:flex;align-items:center;gap:.6rem;margin:.45rem 0}
.cf-leg i{width:13px;height:13px;border-radius:50%}.cf-leg b{margin-left:auto}
</style>"""


def _il_y_a(d):
    s = max(0, int((datetime.now() - d).total_seconds()))
    if s < 60:
        return "à l'instant"
    if s < 3600:
        return f"il y a {s // 60} min"
    if s < 86400:
        return f"il y a {s // 3600} h"
    return f"il y a {s // 86400} j"


def _activite(a):
    x, y = st.columns([4, 1.1], vertical_alignment="center")
    x.markdown(f":green[:material/{a['icone']}:]  {a['texte']}")
    y.caption(_il_y_a(a["date"]))


ECHELLE = "<style>" + "".join(
    f"@media(min-width:{w}px){{.stMainBlockContainer{{zoom:{w / 1536:.3f}}}}}" for w in range(940, 2581, 20)) + "</style>"


def barre(c, pages):
    """Barre de l'admin : menu, recherche, notifications et compte."""
    st.html(CSS)
    st.html(ECHELLE)
    st.html('<img class="cf-feuille" style="left:0" src="app/static/feuille_g.jpg" alt="">'
            '<img class="cf-feuille" style="right:0" src="app/static/feuille_d.jpg" alt="">')
    moi = st.session_state.compte_id
    with st.container(key="nav", horizontal=True, vertical_alignment="center", horizontal_alignment="distribute"):
        st.html(f'<div class="cf-logo">{ui.LOGO}<span>Clinique<b>Flow</b><small>Gestion clinique intelligente</small></span></div>', width="content")
        with st.container(horizontal=True, width="content", gap=None):
            for nom, ic in zip(pages, ICONES_NAV):
                actif = st.session_state.page == nom
                if nom == "Médecins":
                    groupe = st.session_state.page in ("Médecins", "Spécialités")
                    with st.container(key="p_ms", width="content"), st.popover(
                            "Médecins et spécialités", icon=":material/stethoscope:",
                            type="primary" if groupe else "secondary"):
                        for cible, ico, aide in (("Médecins", "person", "Gérer les médecins de la clinique"),
                                                 ("Spécialités", "stethoscope", "Gérer les spécialités médicales")):
                            if st.button(f"**{cible}**  \n{aide}", key=f"ms_{cible}", icon=f":material/{ico}:", width="stretch",
                                         type="secondary" if st.session_state.page == cible else "tertiary"):
                                ui.aller(cible)
                elif st.button(nom, key=f"menu_{nom}", icon=f":material/{ic}:", type="primary" if actif else "secondary"):
                    ui.aller(nom)
        with st.container(horizontal=True, width="content", gap="small"):
            with st.container(key="p_q", width="content"), st.popover("", icon=":material/search:"):
                q = st.text_input("Rechercher un patient ou un médecin", key="recherche")
                if q.strip():
                    trouves = [m["nom"] + " · " + m["specialite"] for m in c.medecins(actifs=False)
                               if q.strip().lower() in m["nom"].lower()]
                    trouves += [f"{p['nom']} · {p['_id']}" for p in c.chercher_patients(q, taille=6)[0]]
                    for t in trouves[:10] or ["Aucun résultat."]:
                        st.write(t)
            n = c.non_lues(moi)
            with st.container(key="p_n", width="content"):
                if st.button(f":red-badge[{min(n, 99)}]" if n else "", key="cloche", icon=":material/notifications:"):
                    ui.aller("Notifications")
            with st.container(key="p_reg", width="content"):
                if st.button("", key="engrenage", icon=":material/settings:", help="Paramètres"):
                    ui.aller("Paramètres")
            with st.container(key="p_a", width="content"), st.popover("Admin"):
                if st.button("Base de données", icon=":material/database:", width="stretch"):
                    ui.aller("Base de données")
                if st.button("Se déconnecter", icon=":material/logout:", width="stretch"):
                    login.deconnecter()


def _kpi(cle, icone, couleur, fond, valeur, libelle, variation):
    svg = ui.image_svg(f'<g fill="none" stroke="{couleur}" stroke-width="1.8" stroke-linecap="round" '
                       f'stroke-linejoin="round">{ui.ICONES.get(icone) or TRAITS[icone]}</g>', "0 0 24 24", 34, 34)
    d = "" if variation is None else (f'<span class="d cf-b {"vert" if variation >= 0 else "rouge"}">'
                                      f'{"↑" if variation >= 0 else "↓"} {variation:+d}%</span>')
    with st.container(key=f"carte_k_{cle}"):
        st.html(f'<div class="cf-kpi"><div class="i" style="background:{fond}">{svg}</div>'
                f'<div><div class="v">{ui.nombre(valeur)}</div><div>{libelle}</div></div>{d}</div>')


TRAITS = {
    "casque": '<path d="M4 14v-2a8 8 0 0 1 16 0v2M4 14h3v5H5a1 1 0 0 1-1-1zM20 14h-3v5h2a1 1 0 0 0 1-1zM17 19c0 2-2 2-4 2"/>',
    "bouclier": '<path d="M12 3l8 3v6c0 5-4 8-8 9-4-1-8-4-8-9V6z"/><path d="M8.5 12l2.5 2.500 4.500-5"/>',
    "feuille": '<rect x="5" y="3" width="14" height="18" rx="2"/><path d="M9 8h6M9 12h6M9 16h4"/>',
    "info": '<circle cx="12" cy="12" r="9"/><path d="M12 11v6M12 7v.5"/>',
    "coche": '<circle cx="12" cy="12" r="9"/><path d="M8 12l3 3 5-6"/>',
    "dossier": '<rect x="5" y="4" width="14" height="17" rx="2"/><path d="M9 4V3h6v1M12 9v6M9 12h6"/>',
    "ajout": '<circle cx="10" cy="8" r="4"/><path d="M2 21c0-5 4-7 8-7s8 2 8 7M19 6v6M16 9h6"/>',
    "barres": '<path d="M5 20v-6M12 20V9M19 20V4"/>',
    "horloge": '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    "event": '<rect x="3" y="5" width="18" height="16" rx="3"/><path d="M3 10h18M8 3v4M16 3v4"/>',
    "settings": '<circle cx="12" cy="12" r="3.5"/><path d="M12 2v4M12 18v4M2 12h4M18 12h4M5 5l3 3M16 16l3 3M19 5l-3 3M8 16l-3 3"/>',
    "personne": '<circle cx="12" cy="8" r="4"/><path d="M4 21c0-5 4-7 8-7s8 2 8 7"/>',
}


def _ic(nom, taille=28):
    trait = TRAITS.get(nom) or ui.ICONES.get({"stethoscope": "medecins"}.get(nom, nom)) or TRAITS["personne"]
    return ui.image_svg(f'<g fill="none" stroke="#0b8a5c" stroke-width="2" stroke-linecap="round" '
                        f'stroke-linejoin="round">{trait}</g>', "0 0 24 24", taille, taille)


def _section(titre, icone):
    st.html(f'<div class="cf-sec">{_ic(icone, 30)}{titre}</div>', width="stretch")


def _voir_tout(titre, page, icone):
    with st.container(horizontal=True, horizontal_alignment="distribute", vertical_alignment="center"):
        _section(titre, icone) 
        clic = st.button("Voir tout", key=f"voir_{page}", type="tertiary", icon=":material/arrow_forward:")
    if clic:
        ui.aller(page)


def _tableau_utilisateurs(liste):
    if not liste:
        st.info("Aucun compte. Lancez : python creer_compte.py")
        return
    ui.tableau(["Nom", "Rôle", "Date d'ajout", "Statut"], [[
        ui.personne(u["nom"], "", 30),
        f'<span class="cf-b {COULEURS_ROLES.get(u.get("role", "Patient"), "gris")}">{e(u.get("role", "Patient"))}</span>',
        ui.date_fr(u["date_ajout"], True) if u.get("date_ajout") else "—",
        '<span class="cf-b vert">✓ Actif</span>' if u["actif"] else '<span class="cf-b gris">Inactif</span>'] for u in liste])


def _courbe(libelles, valeurs, largeur=730, hauteur=210):
    """Courbe dessinee en SVG : elle remplit la carte quelle que soit l'echelle de la page."""
    pas = 10 ** (len(str(max(valeurs))) - 1)
    haut = (max(valeurs) // pas + 1) * pas
    x = [95 + i * 600 / max(len(valeurs) - 1, 1) for i in range(len(valeurs))]
    y = [180 - 165 * v / haut for v in valeurs]
    g = '<g font-family="Segoe UI,Arial" font-size="12" fill="#26314a">'
    for i in range(6):
        h = 180 - 33 * i
        g += f'<path d="M60 {h}H720" stroke="#e8eef0"/><text x="52" y="{h + 4}" text-anchor="end">{ui.nombre(round(haut * i / 5))}</text>'
    pts = " L".join(f"{a:.0f} {b:.0f}" for a, b in zip(x, y))
    g += ('<defs><linearGradient id="d" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#8fdcc0"/>'
          '<stop offset="1" stop-color="#f3fbf8"/></linearGradient></defs>'
          f'<path d="M{pts} L{x[-1]:.0f} 180 L{x[0]:.0f} 180Z" fill="url(#d)"/>'
          f'<path d="M{pts}" fill="none" stroke="#0b8a5c" stroke-width="3"/>')
    for a, b, texte in zip(x, y, libelles):
        g += f'<circle cx="{a:.0f}" cy="{b:.0f}" r="5" fill="#fff" stroke="#0b8a5c" stroke-width="3"/><text x="{a:.0f}" y="205" text-anchor="middle">{texte}</text>'
    st.html(ui.image_svg(g + "</g>", f"0 0 {largeur} 212", "100%", hauteur))


def dashboard(c):
    st.html('<div class="cf-adm"><img src="app/static/admin_hero.jpg" alt=""><div><b>Espace Administrateur</b>'
            'Gestion globale de la clinique CliniqueFlow</div></div>')
    t = c.totaux()
    specs = c.rdv_par_specialite()
    total = sum(x["nombre"] for x in specs)
    k = st.columns(4)
    with k[0]:
        _kpi("p", "patients", "#08804f", "#e2f6ed", t["patients"], "Patients", c.croissance("patients"))
    with k[1]:
        _kpi("m", "medecins", "#08804f", "#e2f6ed", t["medecins"], "Médecins", c.croissance("medecins"))
    with k[2]:
        _kpi("r", "calendrier", "#5b35d5", "#ece6ff", total, "Rendez-vous", c.variation("rendez_vous"))
    with k[3]:
        _kpi("c", "coeur", "#e8740c", "#fff0df", t["consultations"], "Consultations", c.variation("consultations"))

    gauche, droite = st.columns([1.35, 1], gap="medium")
    with gauche, st.container(key="carte_evolution"):
        x, y = st.columns([3.6, 1], vertical_alignment="center")
        with x:
            _section("Évolution des rendez-vous", "barres")
        mensuel = y.container(key="p_periode").selectbox("Période", ["Mensuel", "Hebdomadaire"], label_visibility="collapsed") == "Mensuel"
        auj = pd.Timestamp(date.today())
        debut = ((auj.replace(day=1) - pd.DateOffset(months=5)) if mensuel
                 else auj - pd.Timedelta(days=auj.weekday() + 35)).date()
        jours = c.rdv_par_jour(debut)
        if jours:
            d = pd.DataFrame(jours)
            d["p"] = d["_id"].dt.to_period("M" if mensuel else "W")
            d = d.groupby("p", as_index=False)["nombre"].sum()
            d["libelle"] = [COURTS[p.month - 1] if mensuel else p.start_time.strftime("%d/%m") for p in d["p"]]
            _courbe(list(d["libelle"]), [int(n) for n in d["nombre"]])
        else:
            st.info("Aucun rendez-vous sur la période.")
    with droite, st.container(key="carte_repartition"):
        with st.container(horizontal=True, horizontal_alignment="distribute", vertical_alignment="center"):
            _section("Répartition des rendez-vous", "horloge")
            with st.popover("", icon=":material/more_horiz:", type="tertiary"):
                if st.button("Voir les rapports"):
                    ui.aller("Rapports")
        if total:
            parts = [(x["_id"], x["nombre"]) for x in specs[:4]]
            if len(specs) > 4:
                parts.append(("Autres", sum(x["nombre"] for x in specs[4:])))
            arcs, legende, cumul = [], [], 0
            for (nom, n), coul in zip(parts, VERTS):
                arcs.append(f"{coul} {100 * cumul / total:.2f}% {100 * (cumul + n) / total:.2f}%")
                cumul += n
                legende.append(f'<p><i style="background:{coul}"></i>{e(nom)}<b>{100 * n / total:.0f}%</b></p>')
            st.html(f'<div class="cf-rep"><div class="cf-donut" style="background:conic-gradient({",".join(arcs)})">'
                    f'<div><b>{ui.nombre(total)}</b>Total</div></div><div class="cf-leg">{"".join(legende)}</div></div>')
        else:
            st.info("Aucun rendez-vous.")

    gauche, droite = st.columns(2, gap="medium")
    with gauche, st.container(key="carte_users"):
        _voir_tout("Derniers utilisateurs ajoutés", "Utilisateurs", "patients")
        _tableau_utilisateurs(c.utilisateurs(3))
    with droite, st.container(key="carte_activites"):
        _voir_tout("Activités récentes", "Activités", "horloge")
        liste = c.activites(4)
        if liste:
            st.html('<div class="cf-fil">' + "".join(
                f'<div class="cf-li"><i></i><div class="ic">{_ic(a["icone"], 20)}</div><span>{e(a["texte"])}</span>'
                f'<small>{_il_y_a(a["date"]).capitalize()}</small></div>' for a in liste) + '</div>')
        else:
            st.info("Les prochaines actions apparaîtront ici.")


def activites(c):
    ui.hero("Activités", "Les 100 dernières actions.", "dashboard")
    with st.container(key="carte_journal"):
        for a in c.activites(100):
            _activite(a)


def _entete(titre, sous):
    st.html(f'<div class="cf-adm"><img src="app/static/admin_hero.jpg" alt=""><div><b>{titre}</b>{sous}</div></div>')


def patients(c):
    admin_patients.page(c, _entete, _kpi, _section)


def rendez_vous(c):
    admin_rdv.page(c, _entete, _kpi, _section, _courbe)


def consultations(c):
    admin_consultations.page(c, _entete, _kpi, _section)


def utilisateurs(c):
    admin_utilisateurs.page(c, _entete, _kpi, _section)


def medecins(c):
    admin_medecins.page(c, _entete, _kpi, _section)


CSS_RAPPORTS = """<style>
[class*="st-key-carte_r_"]{text-align:center;min-height:212px}
.cf-ri{width:72px;height:72px;border-radius:18px;margin:0 auto .35rem;display:flex;align-items:center;justify-content:center}
.cf-ri svg{width:46px;height:46px;fill:none;stroke:currentColor;stroke-width:2;stroke-linecap:round;stroke-linejoin:round}
.cf-rt{font-weight:800;font-size:1.15rem;color:#101a33}.cf-rd{color:#56617a}
.cf-rh{display:flex;align-items:center;gap:.7rem;font-weight:800;font-size:1.15rem;color:#101a33}
.cf-rh.petit{font-weight:500;font-size:1rem}
.cf-hero{min-height:140px;border-radius:0;padding:.6rem 0}
.cf-hero>div{border-left:6px solid #0b8a5c;padding-left:1.3rem;margin-left:.8rem}
.cf-hero .t{font-size:2.6rem}.cf-hero .s{margin-top:.1rem}
.cf-hero img{width:34%;-webkit-mask-image:radial-gradient(closest-side,#000 70%,transparent);mask-image:radial-gradient(closest-side,#000 70%,transparent)}
.st-key-carte_periode [data-testid="stRadio"]>div{flex-direction:row;align-items:center;gap:.8rem;flex-wrap:nowrap}
.st-key-carte_periode [data-testid="stRadio"] label{margin:0;white-space:nowrap}
[class*="st-key-carte_r_"] button{background:#d3f8e2;border:none;color:#07694a;font-weight:700}
.st-key-rap_entete{background:#e9f0fa;border-radius:10px;padding:.5rem .8rem}
[class*="st-key-rap_ligne_"]{border-bottom:1px solid #e3e9f2;padding:0 .8rem .4rem}
[class*="st-key-voir_"] button,[class*="st-key-tel_"] button{background:#d3f8e2;border:none;color:#07694a}
[class*="st-key-carte_r_"] [data-testid="stDownloadButton"]{width:80%;margin:0 auto}
[class*="st-key-carte_r_"] button{border-radius:10px}
.st-key-carte_periode [data-testid="stColumn"]:nth-child(6){border-left:1px solid #dbe3ec;padding-left:1rem}
.st-key-rap_tout button{border-radius:10px}
.st-key-rap_tout button{background:#07794a;border:none;color:#fff;min-height:48px;font-weight:700}
</style>"""
VERT, VIOLET, ORANGE = ("#d9fbe5", "#08702f"), ("#e8dcff", "#5319c9"), ("#ffedd5", "#c45a06")
# cle, titre, description, couleurs, dessin de l'icone
CARTES = [
    ("rdv", "Rapport des rendez-vous", "Statistiques et liste des rendez-vous", VERT,
     '<rect x="3" y="4" width="18" height="17" rx="2"/><path d="M8 2v4M16 2v4M3 10h18"/>'),
    ("consultations", "Rapport des consultations", "Détails des consultations médicales", VIOLET,
     '<path d="M5 3v6a5 5 0 0 0 10 0V3M10 14v2a5 5 0 0 0 10 0v-2"/><circle cx="20" cy="12" r="2"/>'),
    ("patients", "Rapport des patients", "Statistiques des patients inscrits", ("#dff1fd", "#0a86c9"),
     '<circle cx="9" cy="8" r="4"/><path d="M2 21a7 7 0 0 1 14 0M16 4a4 4 0 0 1 0 8M18 15a6 6 0 0 1 4 6"/>'),
    ("activite", "Rapport d’activité", "Vue globale de l’activité de la clinique", ORANGE,
     '<path d="M5 20v-5M10 20v-9M15 20V8M20 20V4"/>'),
]


def _icone(dessin, couleur, taille):
    return ui.image_svg(f'<g fill="none" stroke="{couleur}" stroke-width="2" stroke-linecap="round" '
                        f'stroke-linejoin="round">{dessin}</g>', "0 0 24 24", taille, taille)


HORLOGE = '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>'
DOCUMENT = '<path d="M5 3h9l5 5v13H5zM14 3v5h5M9 13h6M9 17h6"/>'


def _titre_rapport(genre):
    return next((x[1] for x in CARTES if x[0] == genre), "Rapport global")


def _fichier(genre, format_, lignes):
    titre = f"CliniqueFlow - {_titre_rapport(genre)}"
    return (excel if format_ == "Excel" else pdf)(titre, lignes)


def _telecharger(genre, format_, du, au, lignes, texte, icone, cle, **options):
    ext, mime = (("xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
                 if format_ == "Excel" else ("pdf", "application/pdf"))
    st.download_button(texte, _fichier(genre, format_, lignes), f"rapport_{genre}_{du:%Y%m%d}_{au:%Y%m%d}.{ext}",
                       mime, key=cle, icon=icone, **options)


@st.cache_data(ttl=60, show_spinner="Préparation du rapport...")
def _lignes(_c, genre, du, au):
    return _c.lignes_rapport(genre, du, au)


@st.dialog("Aperçu du rapport", width="large")
def _apercu(r):
    st.subheader(_titre_rapport(r["genre"]))
    st.text("\n".join(r["lignes"]))


def rapports(c):
    st.html(CSS_RAPPORTS)
    ui.hero("Rapports", "Génération et consultation des rapports", "clinique")
    st.html(HERO_CSS)
    st.session_state.setdefault("rap_du", date.today().replace(day=1))
    st.session_state.setdefault("rap_au", date.today())
    st.session_state.setdefault("rap_format", "PDF")
    du, au, format_ = st.session_state.rap_du, st.session_state.rap_au, st.session_state.rap_format
    valide = du <= au

    def generer(genre, texte, icone, cle):
        if not valide:
            st.button(texte, key=cle, icon=icone, disabled=True, width="stretch")
            return
        lignes = _lignes(c, genre, du, au)
        _telecharger(genre, format_, du, au, lignes, texte, icone, cle, width="stretch",
                     on_click=c.enregistrer_rapport, args=(genre, du, au, format_, lignes))

    for col, (genre, titre, texte, (fond, trait), dessin) in zip(st.columns(4, gap="medium"), CARTES):
        with col, st.container(key=f"carte_r_{genre}"):
            st.html(f'<div class="cf-ri" style="background:{fond}">{_icone(dessin, trait, 44)}</div>'
                    f'<div class="cf-rt">{titre}</div><div class="cf-rd">{texte}</div>')
            generer(genre, "Générer", ":material/download:", f"rap_{genre}")

    with st.container(key="carte_periode"):
        t, l1, d1, l2, d2, f, b = st.columns([2, .35, 1.4, .35, 1.4, 2.1, 2.2], vertical_alignment="center")
        t.html(f'<div class="cf-rh">{_icone(HORLOGE, "#08804f", 32)}<span>Période du rapport</span></div>')
        l1.markdown("**Du**")
        d1.date_input("Du", key="rap_du", format="DD/MM/YYYY", label_visibility="collapsed")
        l2.markdown("**Au**")
        d2.date_input("Au", key="rap_au", format="DD/MM/YYYY", label_visibility="collapsed")
        f.radio("Format :", ["PDF", "Excel"], key="rap_format", horizontal=True)
        with b:
            generer("global", "Générer le rapport", ":material/bar_chart:", "rap_tout")
    if not valide:
        st.error("La date « Du » doit précéder la date « Au ».")

    with st.container(key="carte_generes"):
        st.html(f'<div class="cf-rh">{_icone(DOCUMENT, "#08804f", 32)}<span>Rapports générés</span></div>')
        largeurs = [.4, 2.6, 2.2, 1.7, .8, .5, .5]
        with st.container(key="rap_entete"):
            for col, x in zip(st.columns(largeurs), ["#", "Nom du rapport", "Période", "Date de génération", "Format", "Actions", ""]):
                col.markdown(f"**{x}**" if x else "")
        liste = c.rapports_generes()
        if not liste:
            st.info("Aucun rapport généré. Cliquez sur « Générer ».")
        for n, r in enumerate(liste, 1):
            with st.container(key=f"rap_ligne_{n}"):
                k = st.columns(largeurs, vertical_alignment="center")
                k[0].write(str(n))
                dessin = next((x[4] for x in CARTES if x[0] == r["genre"]), DOCUMENT)
                k[1].html(f'<div class="cf-rh petit">{_icone(dessin, "#08804f", 22)}<span>{_titre_rapport(r["genre"])}</span></div>')
                k[2].write(f"{r['du']:%d/%m/%Y} – {r['au']:%d/%m/%Y}")
                k[3].write(f"{r['date']:%d/%m/%Y %H:%M}")
                k[4].markdown(f":{'green' if r['format'] == 'Excel' else 'red'}-badge[:material/description: {r['format']}]")
                if k[5].button("", key=f"voir_{r['_id']}", icon=":material/visibility:", help="Voir"):
                    _apercu(r)
                with k[6]:
                    _telecharger(r["genre"], r["format"], r["du"], r["au"], r["lignes"], "",
                                 ":material/download:", f"tel_{r['_id']}", help="Télécharger")



def _statistiques(c):
    with st.container(key="carte_a5"):
        ui.titre("Consultations par spécialité et par mois")
        n = st.segmented_control("Période", [3, 6, 12], default=6, format_func=lambda x: f"{x} mois") or 6
        a5 = pd.DataFrame(_stats(c, "consultations_par_specialite_et_mois", n))
        if a5.empty:
            st.info("Aucune consultation sur la période.")
        else:
            t = a5.pivot_table(index="specialite", columns="mois", values="nombre", aggfunc="sum", fill_value=0)
            t["total"] = t.sum(axis=1)
            t = t.sort_values("total", ascending=False)
            ui.tableau(["Spécialité"] + [_mois(m) for m in t.columns[:-1]] + ["Total"],
                       [[f"<b>{e(i)}</b>"] + [ui.nombre(int(v)) for v in l[:-1]] + [f"<b>{ui.nombre(int(l.iloc[-1]))}</b>"] for i, l in t.iterrows()],
                       droite=range(1, len(t.columns) + 1))
    gauche, droite = st.columns(2, gap="medium")
    with gauche, st.container(key="carte_meds"):
        ui.titre("Médicaments les plus prescrits")
        _barres(_stats(c, "top_medicaments"), "nombre", "medicament", "Prescriptions")
    with droite, st.container(key="carte_abs"):
        ui.titre("Taux d'absence par médecin (%), 10 plus élevés")
        _barres(_stats(c, "absences_par_medecin")[:10], "taux", "medecin", "%")
    with st.container(key="carte_rempl"):
        ui.titre("Remplissage des agendas sur 30 jours (%)")
        _barres(_stats(c, "remplissage_par_medecin"), "taux", "medecin", "%")


def base_de_donnees(c):
    ui.hero("Base de données", "État du replica set et des collections MongoDB.", "dashboard")
    with st.expander("Statistiques détaillées"):
        _statistiques(c)
    with st.container(key="carte_rs"):
        ui.titre("Replica set rsClinique")
        ui.tableau(["Serveur", "État"], [[e(m["serveur"]), f'<span class="cf-b {"vert" if m["etat"] == "PRIMARY" else "bleu" if m["etat"] == "SECONDARY" else "rouge"}">'
                                          f'{e(m["etat"])}</span>'] for m in c.etat_replica_set()])
        st.caption("Pour la démonstration : arrêtez le PRIMARY (Ctrl + C dans sa fenêtre), attendez 15 secondes et rechargez. Un autre serveur devient PRIMARY.")
    with st.container(key="carte_cols"):
        ui.titre("Collections")
        ui.tableau(["Collection", "Documents", "Taille (Mo)", "Index"], [[
            f"<b>{x['collection']}</b>", ui.nombre(x["documents"]), f"{x['taille']:.1f}".replace(".", ","), ui.etiquettes(x["index"], "gris")]
            for x in c.etat_collections()], droite=(1, 2))
