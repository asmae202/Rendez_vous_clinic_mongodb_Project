"""Interface ADMIN : statistiques (A5 et agregations), medecins, etat de la base."""
from datetime import date, datetime
from html import escape as e

import altair as alt
import pandas as pd
import streamlit as st

import ui
from donnees_reference import SPECIALITES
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
                if st.button(nom, key=f"menu_{nom}", icon=f":material/{ic}:", type="primary" if actif else "secondary"):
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
            n, attente = c.non_lues(moi), c.nb_en_attente()
            with st.container(key="p_n", width="content"), st.popover(f":red-badge[{min(n, 99)}]" if n else "", icon=":material/notifications:"):
                st.markdown("**Notifications**")
                if attente:
                    st.warning(f"{ui.nombre(attente)} rendez-vous à confirmer")
                liste = c.activites(6)
                for a in liste:
                    _activite(a)
                if not liste:
                    st.caption("Aucune activité pour le moment.")
                if n and st.button("Marquer comme lu", width="stretch"):
                    c.marquer_lu(moi)
                    st.rerun()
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


def rapports(c):
    ui.hero("Rapports", "Les agrégations MongoDB de la clinique.", "specialites")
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
