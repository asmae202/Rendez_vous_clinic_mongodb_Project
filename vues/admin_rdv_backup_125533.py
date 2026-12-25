"""Page "Gestion des rendez-vous" de l'administrateur."""
import calendar
from datetime import date, timedelta
from html import escape as e

import pandas as pd
import streamlit as st

import ui
from donnees_reference import MOTIFS, SPECIALITES
from services import ErreurMetier
from vues.admin_medecins import COULEURS
from vues.admin_patients import CSS, _cellule, _numeros

PAR_PAGE = 5
LARGEURS = [.35, 1.9, 2, 1.3, 1.7, 1.1, 1.4]
STATUTS = {"CONFIRME": ("Confirmés", "#08803f"), "EN_ATTENTE": ("En attente", "#f5c518"), "TERMINE": ("Terminés", "#8b1fc9"),
           "ABSENT": ("Absents", "#9aa7b4"), "ANNULE": ("Annulés", "#e0455a")}
ACTIFS = ["CONFIRME", "EN_ATTENTE"]
MOIS_COURTS = ["Juil", "Août", "Sep", "Oct", "Nov", "Déc"]

STYLE = """<style>
.st-key-carte_cal{height:100%;min-height:296px;padding:.7rem .8rem}
.st-key-carte_cal [data-testid="stHorizontalBlock"]{gap:0;flex-wrap:nowrap}
.st-key-carte_cal [data-testid="stColumn"]{min-width:0}
.st-key-carte_cal [data-testid="stVerticalBlock"]{gap:.15rem}
.st-key-carte_cal button{min-height:30px;height:30px;padding:0;border-radius:8px;width:100%}
.st-key-carte_g1,.st-key-carte_g2{height:204px;padding:.6rem 1rem}
.st-key-carte_g2 .cf-rep{min-height:150px!important;gap:1rem;flex-wrap:nowrap}
.st-key-carte_g2 .cf-donut{width:140px;height:140px}.st-key-carte_g2 .cf-donut div{inset:22px}
.st-key-carte_g2 .cf-leg p{margin:.25rem 0;font-size:.85rem;white-space:nowrap}
.st-key-carte_liste .cf-c,.st-key-carte_liste .cf-p{height:29px}
[class*="st-key-act_"] button{height:29px;min-height:29px}
[class*="st-key-ligne_"]{padding:0 .6rem}
[class*="st-key-actions_"]{flex-wrap:nowrap!important}
.st-key-carte_liste [data-testid="stVerticalBlock"]{gap:.1rem}
.stMainBlockContainer [data-testid="stVerticalBlock"]{gap:.4rem}
.cf-adm{height:96px}.cf-adm b{font-size:1.9rem}
[class*="st-key-carte_k_"]{padding:.4rem .7rem}
.cf-kpi{gap:.5rem}.cf-kpi .i{width:46px;height:46px}.cf-kpi .v{font-size:1.35rem}.cf-kpi .d{font-size:.75rem}.cf-kpi>div:nth-child(2){white-space:nowrap}
.st-key-carte_g1,.st-key-carte_g2{height:186px;padding:.4rem .9rem}
.st-key-carte_g2 .cf-donut{width:126px;height:126px}.st-key-carte_g2 .cf-donut div{inset:20px}.st-key-carte_g2 .cf-rep{min-height:130px!important}
.st-key-carte_cal{min-height:260px;padding:.3rem .7rem}.st-key-carte_cal button{height:26px;min-height:26px}
.st-key-carte_cal [data-testid="stVerticalBlock"]{gap:0}
.st-key-carte_filtres{padding:.35rem .9rem}
.st-key-carte_liste{padding:.35rem 1rem}
.st-key-carte_liste [data-testid="stVerticalBlock"]{gap:0}
.st-key-carte_liste .cf-c,.st-key-carte_liste .cf-p{height:27px}
[class*="st-key-act_"] button{height:26px;min-height:26px}
.st-key-pagination button{height:28px;min-height:28px}
</style>"""


def _creneau(c, medecin_id, cle):
    jour_choisi = st.date_input("Date", date.today(), min_value=date.today(), key=f"{cle}_date")
    libres = c.creneaux_libres(medecin_id, jour_choisi)
    heure = st.selectbox("Heure", libres, key=f"{cle}_heure", placeholder="Aucun créneau libre")
    return jour_choisi, heure


def _executer(action, message):
    try:
        action()
    except ErreurMetier as err:
        st.error(str(err))
    else:
        ui.message(message)
        st.rerun()


@st.dialog("Nouveau rendez-vous")
def _nouveau(c):
    recherche = st.text_input("Rechercher le patient (nom ou numéro)")
    patients = c.chercher_patients(recherche, taille=15)[0]
    p = st.selectbox("Patient", patients, format_func=lambda x: f"{x['nom']} · {x['_id']}")
    m = st.selectbox("Médecin", c.medecins(), format_func=lambda x: f"{x['nom']} · {x['specialite']}")
    if not p or not m:
        st.info("Choisissez un patient et un médecin.")
        return
    d, heure = _creneau(c, m["_id"], "nv")
    motif = st.selectbox("Motif", list(MOTIFS))
    if st.button("Enregistrer", type="primary", disabled=not heure, width="stretch"):
        _executer(lambda: c.prendre_rdv(p["_id"], m["_id"], d, heure, motif), "Rendez-vous créé.")


@st.dialog("Détails du rendez-vous")
def _voir(r):
    ui.details([("Numéro", r["_id"]), ("Patient", r["patient"]["nom"]), ("Médecin", r["medecin"]["nom"]),
                ("Spécialité", r["medecin"]["specialite"]), ("Date", f"{ui.date_fr(r['date'])} à {r['heure']}"),
                ("Motif", r.get("motif") or "—"), ("Statut", ui.STATUTS[r["statut"]][0])])


@st.dialog("Modifier le rendez-vous")
def _modifier(c, r):
    if r["statut"] not in ACTIFS:
        st.info("Seul un rendez-vous confirmé ou en attente peut être modifié.")
        return
    if r["statut"] == "EN_ATTENTE" and st.button("Confirmer ce rendez-vous", width="stretch"):
        _executer(lambda: c.confirmer_rdv(r["_id"]), "Rendez-vous confirmé.")
    st.write("Déplacer vers un autre créneau du même médecin :")
    d, heure = _creneau(c, r["medecin"]["_id"], "mv")
    if st.button("Déplacer", type="primary", disabled=not heure, width="stretch"):
        _executer(lambda: c.deplacer_rdv(r["_id"], d, heure), "Rendez-vous déplacé.")


@st.dialog("Annuler ou supprimer")
def _supprimer(c, r):
    actif = r["statut"] in ACTIFS
    verbe = "Annuler" if actif else "Supprimer définitivement"
    st.write(f"{verbe} le rendez-vous de {r['patient']['nom']} du {ui.date_fr(r['date'], True)} à {r['heure']} ?")
    if st.button(verbe, type="primary"):
        action = c.annuler_rdv if actif else c.supprimer_rdv
        _executer(lambda: action(r["_id"]), "Rendez-vous annulé." if actif else "Rendez-vous supprimé.")


def _choisir(jour_choisi):
    st.session_state.r_date = jour_choisi


def _changer_mois(sens):
    m = st.session_state.r_mois
    st.session_state.r_mois = (m + timedelta(days=32) if sens > 0 else m - timedelta(days=1)).replace(day=1)


def _calendrier():
    m = st.session_state.setdefault("r_mois", date.today().replace(day=1))
    with st.container(key="carte_cal"):
        a, b, d = st.columns([1, 4, 1], vertical_alignment="center")
        a.button("", key="m_prec", icon=":material/chevron_left:", type="tertiary", on_click=_changer_mois, args=(-1,))
        b.html(f'<div style="text-align:center;font-weight:750">{ui.MOIS[m.month - 1].capitalize()} {m.year}</div>')
        d.button("", key="m_suiv", icon=":material/chevron_right:", type="tertiary", on_click=_changer_mois, args=(1,))
        for col, nom in zip(st.columns(7), ["Lun", "Mar", "Mer", "Jeu", "Ven", "Sam", "Dim"]):
            col.html(f'<div style="text-align:center;font-size:.85rem">{nom}</div>')
        for semaine in calendar.monthcalendar(m.year, m.month):
            for col, n in zip(st.columns(7), semaine):
                if n:
                    j = m.replace(day=n)
                    col.button(str(n), key=f"cal_{n}", on_click=_choisir, args=(j,),
                               type="primary" if j == st.session_state.r_date else "tertiary")


def page(c, entete, kpi, section, courbe):
    st.html(CSS)
    st.html(STYLE)
    st.session_state.setdefault("r_date", date.today())
    entete("Gestion des rendez-vous", "Planification et suivi des rendez-vous de la clinique")
    statuts = c.rdv_par_statut()
    total = sum(statuts.values())

    gauche, droite = st.columns([3.6, 1], gap="small")
    with gauche:
        k = st.columns(4)
        with k[0]:
            kpi("rt", "calendrier", "#08804f", "#e2f6ed", total, "Rendez-vous", c.variation("rendez_vous"))
        with k[1]:
            kpi("rc", "coche", "#08804f", "#e2f6ed", statuts.get("CONFIRME", 0), "Confirmés", None)
        with k[2]:
            kpi("ra", "horloge", "#e8740c", "#fff3d6", statuts.get("EN_ATTENTE", 0), "En attente", None)
        with k[3]:
            kpi("rf", "coche", "#7b1fc0", "#f0e4fb", statuts.get("TERMINE", 0), "Terminés", None)
        g1, g2 = st.columns([1.35, 1])
        with g1, st.container(key="carte_g1"):
            a, b = st.columns([2.4, 1], vertical_alignment="center")
            with a:
                section("Évolution des rendez-vous", "barres")
            mensuel = b.selectbox("Période", ["Mensuel", "Hebdomadaire"], label_visibility="collapsed") == "Mensuel"
            auj = pd.Timestamp(date.today())
            debut = ((auj.replace(day=1) - pd.DateOffset(months=5)) if mensuel
                     else auj - pd.Timedelta(days=auj.weekday() + 35)).date()
            jours = c.rdv_par_jour(debut)
            if jours:
                d = pd.DataFrame(jours)
                d["p"] = d["_id"].dt.to_period("M" if mensuel else "W")
                d = d.groupby("p", as_index=False)["nombre"].sum()
                noms = ["Jan", "Fév", "Mar", "Avr", "Mai", "Juin"] + MOIS_COURTS
                courbe([noms[p.month - 1] if mensuel else p.start_time.strftime("%d/%m") for p in d["p"]],
                       [int(x) for x in d["nombre"]], largeur=730, hauteur=125)
        with g2, st.container(key="carte_g2"):
            section("Répartition par statut", "horloge")
            if total:
                arcs, legende, cumul = [], [], 0
                for code, (nom, couleur) in STATUTS.items():
                    n = statuts.get(code, 0)
                    if not n:
                        continue
                    arcs.append(f"{couleur} {100 * cumul / total:.2f}% {100 * (cumul + n) / total:.2f}%")
                    cumul += n
                    legende.append(f'<p><i style="background:{couleur}"></i>{nom}<b>{ui.nombre(n)} ({100 * n / total:.1f}%)</b></p>')
                st.html(f'<div class="cf-rep"><div class="cf-donut" style="background:conic-gradient({",".join(arcs)})">'
                        f'<div><b>{ui.nombre(total)}</b>Total</div></div><div class="cf-leg">{"".join(legende)}</div></div>')
    with droite:
        _calendrier()

    with st.container(key="carte_filtres"):
        a, b, d, f, g, h = st.columns([2.4, 1.2, 1.3, 1.1, 1.2, 1.35], vertical_alignment="center")
        texte = a.text_input("Recherche", placeholder="Rechercher un rendez-vous (patient, médecin...)",
                             icon=":material/search:", label_visibility="collapsed")
        noms = {m["_id"]: m["nom"] for m in c.medecins(actifs=False)}
        medecin = b.selectbox("Médecin", [None] + list(noms), label_visibility="collapsed",
                              format_func=lambda x: f"Médecin : {noms.get(x, 'Tous')}")
        spec = d.selectbox("Spécialité", [None] + list(SPECIALITES), label_visibility="collapsed",
                           format_func=lambda x: f"Spécialité : {x or 'Toutes'}")
        statut = f.selectbox("Statut", [None] + list(STATUTS), label_visibility="collapsed",
                             format_func=lambda x: f"Statut : {ui.STATUTS[x][0] if x else 'Tous'}")
        depuis = g.date_input("À partir du", key="r_date", format="DD/MM/YYYY", label_visibility="collapsed",
                              help="À partir de cette date. Effacez-la pour tout voir.")
        if h.button("Nouveau rendez-vous", type="primary", icon=":material/add:", width="stretch"):
            _nouveau(c)

    filtres = (texte, medecin, spec, statut, depuis)
    if st.session_state.get("r_filtres") != filtres:
        st.session_state.r_filtres, st.session_state.r_page = filtres, 1
    liste, nb = c.liste_rdv(*filtres, page=st.session_state.r_page - 1, taille=PAR_PAGE)
    pages = max(1, -(-nb // PAR_PAGE))
    if st.session_state.r_page > pages:
        st.session_state.r_page = pages
        st.rerun()
    n = st.session_state.r_page

    with st.container(key="carte_liste"):
        section("Liste des rendez-vous", "event")
        with st.container(key="entete"):
            for col, t in zip(st.columns(LARGEURS), ["#", "Patient", "Médecin", "Spécialité", "Date et heure", "Statut",
                                                     "Actions"]):
                col.html(f'<div class="cf-c"><b>{t}</b></div>')
        for i, r in enumerate(liste, (n - 1) * PAR_PAGE + 1):
            with st.container(key=f"ligne_{r['_id']}"):
                col = st.columns(LARGEURS, vertical_alignment="center")
                col[0].html(_cellule(str(i)))
                col[1].html(ui.personne(r["patient"]["nom"], "", 28))
                col[2].html(ui.personne(r["medecin"]["nom"], "", 28))
                s = r["medecin"]["specialite"]
                col[3].html(f'<span class="cf-b {COULEURS.get(s, "vert")}">{e(s)}</span>')
                col[4].html(_cellule(f"{ui.date_fr(r['date'], True)} à {r['heure']}", "date"))
                texte_s, couleur = ui.STATUTS[r["statut"]]
                col[5].html(f'<span class="cf-b {couleur}">● {texte_s}</span>')
                with col[6].container(key=f"actions_{r['_id']}", horizontal=True, gap="small"):
                    if st.button("", key=f"act_see_{r['_id']}", icon=":material/visibility:", help="Voir"):
                        _voir(r)
                    if st.button("", key=f"act_edit_{r['_id']}", icon=":material/edit:", help="Modifier"):
                        _modifier(c, r)
                    if st.button("", key=f"act_del_{r['_id']}", icon=":material/delete:", help="Annuler ou supprimer"):
                        _supprimer(c, r)
        if not liste:
            st.info("Aucun rendez-vous ne correspond à ces critères.")
        with st.container(horizontal=True, horizontal_alignment="distribute", vertical_alignment="center"):
            debut = (n - 1) * PAR_PAGE + 1 if nb else 0
            st.caption(f"Affichage de {debut} à {(n - 1) * PAR_PAGE + len(liste)} sur {ui.nombre(nb)} rendez-vous",
                       width="content")
            with st.container(key="pagination", horizontal=True, width="content", gap="small"):
                def aller(x):
                    st.session_state.r_page = x
                st.button("", key="prec", icon=":material/chevron_left:", disabled=n == 1, on_click=aller, args=(n - 1,))
                for j, x in enumerate(_numeros(n, pages)):
                    if x is None:
                        st.button("…", key=f"pts_{j}", type="tertiary", disabled=True)
                    else:
                        st.button(str(x), key=f"page_{x}", type="primary" if x == n else "tertiary", on_click=aller, args=(x,))
                st.button("", key="suiv", icon=":material/chevron_right:", disabled=n == pages, on_click=aller, args=(n + 1,))
