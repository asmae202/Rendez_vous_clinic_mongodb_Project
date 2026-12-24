"""Interface SECRETAIRE : dashboard, planning, rendez-vous, patients."""

from datetime import date, timedelta, datetime
from html import escape as e
from base64 import b64encode

import streamlit as st
import plotly.graph_objects as go

import ui
from donnees_reference import ALLERGIES, SPECIALITES, VILLES
from schema import APRES_MIDI, MATIN
from vues.commun import age, choisir_creneau, choisir_patient


# ==========================================
# STYLE DU DASHBOARD
# ==========================================

def _dashboard_style():
    st.html("""
    <style>

        .sec-header {
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin: 12px 0 26px;
            gap: 20px;
            flex-wrap: wrap;
        }

        .sec-header h1 {
            color: #142238;
            font-size: 32px;
            font-weight: 800;
            margin: 0;
        }

        .sec-header p {
            color: #64748b;
            font-size: 15px;
            margin: 6px 0 0;
        }

        .sec-date {
            background: white;
            border: 1px solid #dcebe5;
            padding: 12px 20px;
            border-radius: 12px;
            color: #087f5b;
            font-size: 14px;
            font-weight: 600;
        }

        .sec-kpi {
            background: white;
            border: 1px solid #e4eeea;
            border-radius: 18px;
            padding: 20px;
            min-height: 165px;
            box-shadow: 0 5px 20px rgba(20,60,45,.04);
            transition: transform .2s, box-shadow .2s;
        }

        .sec-kpi:hover {
            transform: translateY(-4px);
            box-shadow: 0 10px 25px rgba(20,60,45,.09);
        }

        .sec-kpi-top {
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 8px;
        }

        .sec-kpi-label {
            color: #64748b;
            font-size: 14px;
            font-weight: 500;
        }

        .sec-kpi-icon {
            width: 44px;
            height: 44px;
            border-radius: 12px;
            display: flex;
            align-items: center;
            justify-content: center;
            flex-shrink: 0;
        }

        .sec-kpi-icon img {
            width: 23px;
            height: 23px;
            display: block;
        }

        .sec-kpi-value {
            font-size: 36px;
            font-weight: 800;
            color: #142238;
            line-height: 1.3;
            margin-top: 8px;
        }

        .sec-kpi-sub {
            font-size: 12px;
            color: #94a3b8;
            margin-top: 5px;
        }

        .sec-progress {
            height: 5px;
            background: #edf2f0;
            border-radius: 10px;
            margin-top: 15px;
            overflow: hidden;
        }

        .sec-progress div {
            height: 100%;
            border-radius: 10px;
        }

        .sec-alert {
            display: flex;
            align-items: center;
            gap: 16px;
            padding: 16px;
            background: #fff9ed;
            border: 1px solid #f5e3bc;
            border-radius: 14px;
            margin-bottom: 10px;
        }

        .sec-alert-number {
            color: #b7791f;
            font-size: 30px;
            font-weight: 800;
        }

        .sec-alert-text {
            color: #795b25;
            font-size: 13px;
        }

        .sec-time {
            background: #e5f5ee;
            color: #087f5b;
            padding: 7px 12px;
            border-radius: 8px;
            font-weight: 700;
            font-size: 13px;
        }

        /* Alignement des cartes graphiques */

        .st-key-carte_activite,
        .st-key-carte_statuts {
            min-height: 390px;
            box-sizing: border-box;
        }

      /* Alignement des deux colonnes du bas */

.st-key-carte_prochains {
    min-height: 460px;
    box-sizing: border-box;
}

.st-key-sec_colonne_droite {
    min-height: 460px;
    box-sizing: border-box;
}

.st-key-carte_resume {
    min-height: 240px;
    height: auto !important;
    overflow: visible !important;
    box-sizing: border-box;
}

.st-key-carte_actions {
    min-height: 204px;
    height: auto !important;
    overflow: visible !important;
    box-sizing: border-box;
}

.st-key-carte_prochains {
    overflow: visible !important;
}

.st-key-carte_prochains
[data-testid="stVerticalBlock"] {
    min-height: 410px;
}

.st-key-carte_prochains
[data-testid="stButton"] {
    margin-top: auto;
}

        /* Responsive */

      @media (max-width: 768px) {

    .st-key-carte_prochains,
    .st-key-sec_colonne_droite,
    .st-key-carte_resume,
    .st-key-carte_actions {
        min-height: auto;
        height: auto !important;
    }

    .st-key-carte_prochains
    [data-testid="stVerticalBlock"] {
        min-height: auto;
    }

    .sec-header h1 {
        font-size: 26px;
    }
}

    </style>
    """)


# ==========================================
# CARTES STATISTIQUES AVEC ICONES
# ==========================================

def _kpi(titre, valeur, couleur, fond, icone,
         total, sous_titre):

    pourcentage = (
        min(100, valeur / total * 100)
        if total else 0
    )

    icones = {

        "calendar": """
            <rect x="3" y="5"
                  width="18" height="16" rx="2"/>
            <path d="M16 3v4M8 3v4M3 10h18"/>
            <path d="M8 14h2M14 14h2M8 17h2"/>
        """,

        "check": """
            <circle cx="12" cy="12" r="9"/>
            <path d="m8 12 3 3 5-6"/>
        """,

        "clock": """
            <circle cx="12" cy="12" r="9"/>
            <path d="M12 7v5l3 2"/>
        """,

        "cancel": """
            <circle cx="12" cy="12" r="9"/>
            <path d="m9 9 6 6m0-6-6 6"/>
        """
    }

    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" '
        f'viewBox="0 0 24 24" '
        f'fill="none" stroke="{couleur}" '
        f'stroke-width="1.8" '
        f'stroke-linecap="round" '
        f'stroke-linejoin="round">'
        f'{icones[icone]}</svg>'
    )

    icone_src = (
        "data:image/svg+xml;base64,"
        + b64encode(svg.encode()).decode()
    )

    st.html(f"""
        <div class="sec-kpi">

            <div class="sec-kpi-top">

                <span class="sec-kpi-label">
                    {e(titre)}
                </span>

                <div class="sec-kpi-icon"
                     style="background:{fond}">

                    <img src="{icone_src}"
                         alt=""
                         width="23"
                         height="23">

                </div>

            </div>

            <div class="sec-kpi-value">
                {valeur}
            </div>

            <div class="sec-kpi-sub">
                {e(sous_titre)}
            </div>

            <div class="sec-progress">
                <div style="width:{pourcentage}%;
                            background:{couleur}">
                </div>
            </div>

        </div>
    """)


# ==========================================
# DASHBOARD SECRETAIRE
# ==========================================

def dashboard(c):

    _dashboard_style()

    # 1. RECUPERATION DES DONNEES MONGODB

    aujourd_hui = datetime.combine(
        date.today(),
        datetime.min.time()
    )

    demain = aujourd_hui + timedelta(days=1)

    rdvs = c.base.rendez_vous

    filtre_jour = {
        "date": {
            "$gte": aujourd_hui,
            "$lt": demain
        }
    }

    pipeline = [
        {"$match": filtre_jour},
        {
            "$group": {
                "_id": "$statut",
                "total": {"$sum": 1}
            }
        }
    ]

    stats = {
        r["_id"]: r["total"]
        for r in rdvs.aggregate(pipeline)
    }

    total = sum(stats.values())

    confirmes = stats.get("CONFIRME", 0)
    termines = stats.get("TERMINE", 0)
    annules = stats.get("ANNULE", 0)

    attente = c.nb_en_attente()

    # 2. EN-TETE

    st.html(f"""
        <div class="sec-header">

            <div>
                <h1>Bonjour, Secrétaire !</h1>

                <p>
                    Voici l'activité de votre clinique
                    aujourd'hui.
                </p>
            </div>

            <div class="sec-date">
                {ui.date_fr(date.today())}
            </div>

        </div>
    """)

    # 3. CARTES STATISTIQUES

    a, b, d, f = st.columns(4, gap="medium")

    with a:

        _kpi(
            "Rendez-vous du jour",
            total,
            "#087f5b",
            "#e5f5ee",
            "calendar",
            total,
            "Total des réservations"
        )

    with b:

        _kpi(
            "Confirmés",
            confirmes,
            "#2563eb",
            "#eaf1ff",
            "check",
            total,
            "Réservations validées"
        )

    with d:

        _kpi(
            "Terminés",
            termines,
            "#64748b",
            "#eef2f6",
            "clock",
            total,
            "Consultations terminées"
        )

    with f:

        _kpi(
            "Annulés",
            annules,
            "#dc2626",
            "#fce8e8",
            "cancel",
            total,
            "Réservations annulées"
        )

    st.write("")

    # ==========================================
    # 4. ACTIVITE DE LA SEMAINE
    # ==========================================

    lundi = aujourd_hui - timedelta(
        days=aujourd_hui.weekday()
    )

    dimanche = lundi + timedelta(days=7)

    pipeline_semaine = [
        {
            "$match": {
                "date": {
                    "$gte": lundi,
                    "$lt": dimanche
                }
            }
        },
        {
            "$group": {
                "_id": {
                    "$dateToString": {
                        "format": "%Y-%m-%d",
                        "date": "$date"
                    }
                },
                "total": {"$sum": 1}
            }
        },
        {"$sort": {"_id": 1}}
    ]

    resultats = {
        r["_id"]: r["total"]
        for r in rdvs.aggregate(pipeline_semaine)
    }

    jours = [
        "Lun", "Mar", "Mer",
        "Jeu", "Ven", "Sam"
    ]

    valeurs = [
        resultats.get(
            (lundi + timedelta(days=i))
            .strftime("%Y-%m-%d"),
            0
        )
        for i in range(6)
    ]

    gauche, droite = st.columns(
        [1.6, 1],
        gap="medium"
    )

    with gauche, st.container(
        key="carte_activite"
    ):

        ui.titre("Activité de la semaine")

        st.caption(
            "Nombre de rendez-vous par jour"
        )

        couleurs = [
            "#087f5b"
            if i == aujourd_hui.weekday()
            else "#b5e5d2"
            for i in range(6)
        ]

        fig = go.Figure(go.Bar(
            x=jours,
            y=valeurs,
            marker_color=couleurs,
            text=valeurs,
            textposition="outside",
            hovertemplate=(
                "%{x} : %{y} rendez-vous"
                "<extra></extra>"
            )
        ))

        fig.update_layout(

            height=280,

            margin=dict(
                l=10, r=10, t=30, b=10
            ),

            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",

            font=dict(color="#64748b"),

            showlegend=False,
            bargap=0.45,

            xaxis=dict(
                showgrid=False,
                fixedrange=True
            ),

            yaxis=dict(
                gridcolor="#edf2f0",
                fixedrange=True,
                range=[
                    0,
                    max(valeurs + [1]) * 1.25
                ]
            )
        )

        st.plotly_chart(
            fig,
            use_container_width=True,
            config={"displayModeBar": False}
        )

    # ==========================================
    # 5. REPARTITION DES STATUTS
    # ==========================================

    with droite, st.container(
        key="carte_statuts"
    ):

        ui.titre("Statut des rendez-vous")

        st.caption(
            "Répartition de la journée"
        )

        palette = {
            "CONFIRME": "#087f5b",
            "EN_ATTENTE": "#eab308",
            "TERMINE": "#64748b",
            "ANNULE": "#ef4444"
        }

        labels = [
            ui.STATUTS.get(s, (s, ""))[0]
            for s in stats
        ]

        if total:

            fig2 = go.Figure(go.Pie(

                labels=labels,

                values=list(stats.values()),

                hole=0.76,

                marker=dict(

                    colors=[
                        palette.get(s, "#94a3b8")
                        for s in stats
                    ],

                    line=dict(
                        color="white",
                        width=3
                    )
                ),

                textinfo="none",
                sort=False,

                hovertemplate=(
                    "%{label}: %{value}"
                    "<extra></extra>"
                )
            ))

            fig2.update_layout(

                height=280,

                margin=dict(
                    l=10, r=10, t=10, b=10
                ),

                paper_bgcolor="rgba(0,0,0,0)",

                font=dict(color="#64748b"),

                legend=dict(
                    orientation="h",
                    x=0.5,
                    xanchor="center",
                    y=-0.1
                ),

                annotations=[

                    dict(
                        text=f"<b>{total}</b>",
                        x=0.5,
                        y=0.56,
                        font_size=30,
                        font_color="#142238",
                        showarrow=False
                    ),

                    dict(
                        text="Rendez-vous",
                        x=0.5,
                        y=0.42,
                        font_size=12,
                        showarrow=False
                    )
                ]
            )

            st.plotly_chart(
                fig2,
                use_container_width=True,
                config={"displayModeBar": False}
            )

        else:

            st.info(
                "Aucun rendez-vous aujourd'hui."
            )

    # ==========================================
    # 6. PROCHAINS RENDEZ-VOUS
    # ==========================================

    gauche, droite = st.columns(
        [1.8, 1],
        gap="medium"
    )

    with gauche, st.container(
        key="carte_prochains"
    ):

        ui.titre("Prochains rendez-vous")

        maintenant = datetime.now().strftime(
            "%H:%M"
        )

        prochains = list(

            rdvs.find({

                **filtre_jour,

                "heure": {
                    "$gte": maintenant
                },

                "statut": "CONFIRME"

            }).sort("heure", 1).limit(4)
        )

        if prochains:

            lignes = []

            for r in prochains:

                lignes.append([

                    f'<span class="sec-time">'
                    f'{e(r["heure"])}</span>',

                    ui.personne(
                        r["patient"]["nom"],
                        r["patient"]["_id"],
                        34
                    ),

                    e(r["medecin"]["nom"]),

                    ui.badge(r["statut"])
                ])

            ui.tableau(
                [
                    "Heure",
                    "Patient",
                    "Médecin",
                    "Statut"
                ],
                lignes
            )

        else:

            st.info(
                "Aucun prochain rendez-vous confirmé."
            )

        if st.button(
            "Voir plus",
            icon=":material/arrow_forward:",
            key="dash_planning",
            width="stretch"
        ):

            ui.aller("Planning")

    # ==========================================
    # 7. DEMANDES ET ACTIONS RAPIDES
    # ==========================================

    with droite, st.container(
        key="sec_colonne_droite"
    ):

        # DEMANDES EN ATTENTE

        with st.container(key="carte_resume"):

            ui.titre("Demandes en attente")

            st.html(f"""

                <div class="sec-alert">

                    <div class="sec-alert-number">
                        {attente}
                    </div>

                    <div class="sec-alert-text">

                        Demandes de rendez-vous
                        <br>
                        à confirmer ou à refuser

                    </div>

                </div>

            """)

            if st.button(

                "Gérer les demandes",

                type="primary",

                key="dash_demandes",

                width="stretch"

            ):

                ui.aller("Demandes")

        # ACTIONS RAPIDES

        with st.container(key="carte_actions"):

            ui.titre("Actions rapides")

            if st.button(

                "Nouveau rendez-vous",

                icon=":material/calendar_add_on:",

                key="dash_nouveau",

                width="stretch"

            ):

                ui.aller("Nouveau rendez-vous")

            if st.button(

                "Gérer les patients",

                icon=":material/group:",

                key="dash_patients",

                width="stretch"

            ):

                ui.aller("Patients")


# ==========================================
# GRILLE DU PLANNING
# ==========================================

def _grille(rdvs, lundi):

    """Planning de la semaine, du lundi au samedi."""

    par_case = {}

    for r in rdvs:

        par_case.setdefault(
            (r["date"].weekday(), r["heure"]),
            []
        ).append(r)

    h = (
        '<div class="cf-scroll">'
        '<div class="cf-w">'
        '<div class="h"></div>'
    )

    for j in range(6):

        d = lundi + timedelta(days=j)

        classe = "j on" if d == date.today() else "j"

        h += (
            f'<div class="{classe}">'
            f'{ui.JOURS[j][:3].capitalize()}'
            f'<br>{d.day:02d}/{d.month:02d}'
            f'</div>'
        )

    for heure in MATIN + APRES_MIDI:

        h += f'<div class="h">{heure}</div>'

        for j in range(6):

            fermee = (
                " class='f'"
                if j == 5 and heure in APRES_MIDI
                else ""
            )

            h += f"<div{fermee}>"

            for r in par_case.get((j, heure), []):

                statut = ui.STATUTS[r["statut"]]

                nom = e(r["patient"]["nom"])

                h += (
                    f'<div class="cf-ev {statut[1]}" '
                    f'title="{nom} : {statut[0]}">'
                    f'{nom}</div>'
                )

            h += "</div>"

    return h + "</div></div>"


# ==========================================
# PAGE PLANNING
# ==========================================

def _planning_style():

    st.html("""
    <style>

    .sec-page-header {
        margin: 15px 0 20px;
    }

    .sec-page-header h1 {
        font-size: 32px;
        font-weight: 800;
        color: #142238;
        margin: 0;
    }

    .sec-page-header p {
        color: #64748b;
        margin: 6px 0 0;
    }

    .sec-plan-kpi {
        display: flex;
        justify-content: space-between;
        align-items: center;
        background: white;
        border: 1px solid #e4eeea;
        border-radius: 18px;
        padding: 20px;
        box-shadow: 0 5px 20px rgba(20,60,45,.04);
    }

    .sec-plan-kpi-label {
        font-size: 14px;
        color: #64748b;
    }

    .sec-plan-kpi-value {
        font-size: 32px;
        font-weight: 800;
        color: #142238;
    }

    .sec-plan-icon {
        background: #e4f5ee;
        width: 46px;
        height: 46px;
        border-radius: 12px;
        display: flex;
        align-items: center;
        justify-content: center;
    }

    .sec-week {
        font-size: 18px;
        font-weight: 750;
        color: #142238;
        text-align: center;
        padding: 8px 0;
    }

    .st-key-carte_planning .cf-w {
        grid-template-columns:
            65px repeat(6, minmax(130px, 1fr));
        min-width: 845px;
    }

    .st-key-carte_planning .cf-w > div {
        min-height: 46px;
        padding: 4px;
    }

    .st-key-carte_planning .cf-ev {
        white-space: normal;
        overflow-wrap: anywhere;
        font-size: 12px;
        padding: 7px;
        margin-bottom: 3px;
        transition: filter .2s;
    }

    .st-key-carte_planning .cf-ev:hover {
        filter: brightness(.94);
    }

    .sec-legende {
        display: flex;
        justify-content: center;
        flex-wrap: wrap;
        gap: 10px;
        padding: 15px 0 0;
    }

    .sec-demande-header {
        background: #f3f7f9;
        padding: 12px;
        border-radius: 10px;
        font-weight: 650;
        color: #142238;
    }

    .st-key-carte_demandes hr {
        margin: 8px 0;
        border-color: #edf2f4;
    }

    </style>
    """)
def _planning_kpi(titre, valeur, icone):
    st.html(f"""<div class="sec-plan-kpi"><div>
        <div class="sec-plan-kpi-label">{e(titre)}</div>
        <div class="sec-plan-kpi-value">{valeur}</div></div>
        <div class="sec-plan-icon">{ui.icone(icone, 25)}</div></div>""")


def planning(c):
    _planning_style()
    a, b = st.columns([4, 1], vertical_alignment="center")
    a.html('<div class="sec-page-header"><h1>Planning des rendez-vous</h1><p>Organisez les consultations de la clinique.</p></div>')
    if b.button("Nouveau RDV", type="primary", key="plan_new", width="stretch"):
        ui.aller("Nouveau rendez-vous")
    st.session_state.setdefault("planning_date", date.today())
    with st.container(key="carte_planning_filtres"):
        ui.titre("Filtres du planning")
        a, b, d = st.columns([1, 1.4, 1.8])
        specialite = a.selectbox("Spécialité", ["Toutes"] + list(SPECIALITES), key="plan_spec")
        noms = {m["_id"]: m["nom"] for m in c.medecins(None if specialite == "Toutes" else specialite)}
        medecin_id = b.selectbox("Médecin", list(noms), format_func=noms.get, key="plan_med")
        statuts = d.multiselect("Statuts", list(ui.STATUTS), default=[s for s in ui.STATUTS if s != "ANNULE"], format_func=lambda s: ui.STATUTS[s][0], key="plan_statuts")
    if not medecin_id:
        st.info("Aucun médecin disponible.")
        return
    def changer_semaine(n):
        st.session_state.planning_date += timedelta(days=7*n)
    def aujourd_hui():
        st.session_state.planning_date = date.today()
    d = st.session_state.planning_date
    lundi = d - timedelta(days=d.weekday())
    samedi = lundi + timedelta(days=5)
    tous = [r for r in c.rdv_semaine(medecin_id, lundi, list(ui.STATUTS)) if r["date"].weekday() < 6]
    rdvs = [r for r in tous if r["statut"] in statuts]
    for col, (titre, valeur, icone) in zip(st.columns(4), [
        ("Rendez-vous", len(tous), "calendrier"),
        ("Confirmés", sum(r["statut"] == "CONFIRME" for r in tous), "calendrier"),
        ("En attente", sum(r["statut"] == "EN_ATTENTE" for r in tous), "patients"),
        ("Terminés", sum(r["statut"] == "TERMINE" for r in tous), "coeur")]):
        with col:
            _planning_kpi(titre, valeur, icone)
    with st.container(key="carte_planning"):
        a, b, d, f = st.columns([.5, 3, .5, 1.2], vertical_alignment="center")
        a.button("←", key="plan_prev", on_click=changer_semaine, args=(-1,), width="stretch")
        b.html(f'<div class="sec-week">{ui.date_fr(lundi, True)} — {ui.date_fr(samedi, True)}</div>')
        d.button("→", key="plan_next", on_click=changer_semaine, args=(1,), width="stretch")
        f.button("Aujourd’hui", key="plan_today", on_click=aujourd_hui, width="stretch")
        st.date_input("Choisir une date", key="planning_date", format="DD/MM/YYYY", on_change=lambda: None)
        st.caption(f"{noms[medecin_id]} — {len(rdvs)} rendez-vous affichés")
        st.html(_grille(rdvs, lundi))
        st.html('<div class="sec-legende">' + ''.join(ui.badge(s) for s in ui.STATUTS) + '</div>')
    with st.container(key="carte_details_planning"):
        ui.titre("Détails d’un rendez-vous")
        if not rdvs:
            st.info("Aucun rendez-vous pour cette sélection.")
            return
        choix = {r["_id"]: r for r in rdvs}
        identifiant = st.selectbox("Sélectionner un rendez-vous", list(choix), format_func=lambda i: f'{ui.date_fr(choix[i]["date"], True)} à {choix[i]["heure"]} — {choix[i]["patient"]["nom"]}', key="plan_detail")
        r = choix[identifiant]
        a, b = st.columns(2)
        with a:
            ui.details([("Patient", r["patient"]["nom"]), ("Identifiant", r["patient"]["_id"]), ("Médecin", r["medecin"]["nom"]), ("Spécialité", r["medecin"]["specialite"])])
        with b:
            ui.details([("Date", ui.date_fr(r["date"])), ("Heure", r["heure"]), ("Motif", r.get("motif") or "Non précisé")])
            st.html(ui.badge(r["statut"]))


def demandes(c):
    _dashboard_style()
    _planning_style()
    st.html('<div class="sec-page-header"><h1>Demandes de rendez-vous</h1><p>Consultez, confirmez ou refusez les demandes des patients.</p></div>')
    st.html(f'<div class="sec-alert"><div class="sec-alert-number">{c.nb_en_attente()}</div><div class="sec-alert-text">Demandes en attente de traitement</div></div>')
    with st.container(key="carte_demandes_filtres"):
        ui.titre("Rechercher et filtrer")
        a, b, d, f = st.columns([1.5, 1, 1.3, 1])
        texte = a.text_input("Rechercher", placeholder="Nom ou numéro du patient", key="dem_recherche")
        spec = b.selectbox("Spécialité", ["Toutes"] + list(SPECIALITES), key="dem_spec")
        spec = None if spec == "Toutes" else spec
        noms = {m["_id"]: m["nom"] for m in c.medecins(spec)}
        med = d.selectbox("Médecin", [None] + list(noms), format_func=lambda m: noms.get(m, "Tous les médecins"), key="dem_med")
        jour_filtre = f.date_input("Date", value=None, format="DD/MM/YYYY", key="dem_date")
    filtres = (texte, spec, med, jour_filtre)
    if st.session_state.get("filtres_demandes") != filtres:
        st.session_state.update(filtres_demandes=filtres, page_demandes=0)
        st.session_state.pop("refus_demande", None)
    page = st.session_state.get("page_demandes", 0)
    taille = 8
    liste, total = c.chercher_demandes(texte=texte, specialite=spec, medecin_id=med, d=jour_filtre, page=page, taille=taille)
    nb_pages = max(1, (total + taille - 1)//taille)
    if page >= nb_pages:
        st.session_state.page_demandes = nb_pages - 1
        st.rerun()
    with st.container(key="carte_demandes"):
        ui.titre(f"Demandes à traiter ({total})")
        if not liste:
            st.info("Aucune demande ne correspond à votre recherche.")
        else:
            for col, titre in zip(st.columns([2,2,1.6,1,1]), ["Patient", "Médecin", "Date et heure", "Confirmer", "Refuser"]):
                col.markdown(f"**{titre}**")
            st.divider()
        for r in liste:
            a,b,d,f,g = st.columns([2,2,1.6,1,1], vertical_alignment="center")
            a.html(ui.personne(r["patient"]["nom"], r["patient"]["_id"], 38))
            b.html(f'<b>{e(r["medecin"]["nom"])}</b><br>{e(r["medecin"]["specialite"])}')
            d.html(f'{ui.date_fr(r["date"], True)}<br><b>{e(r["heure"])}</b>')
            if f.button("Confirmer", type="primary", key=f"dem_ok_{r['_id']}", width="stretch"):
                c.confirmer_rdv(r["_id"])
                ui.message("Rendez-vous confirmé.")
                st.rerun()
            if g.button("Refuser", key=f"dem_non_{r['_id']}", width="stretch"):
                st.session_state.refus_demande = r["_id"]
                st.rerun()
            if st.session_state.get("refus_demande") == r["_id"]:
                st.warning("Confirmer le refus ? Le créneau sera libéré.")
                x,y = st.columns(2)
                if x.button("Oui, refuser", key=f"refus_ok_{r['_id']}"):
                    c.annuler_rdv(r["_id"])
                    st.session_state.pop("refus_demande", None)
                    ui.message("Demande refusée, créneau libéré.")
                    st.rerun()
                if y.button("Annuler", key=f"refus_non_{r['_id']}"):
                    st.session_state.pop("refus_demande", None)
                    st.rerun()
            st.divider()
        a,b,d,f = st.columns([3,1,1,1], vertical_alignment="center")
        a.caption(f"{page*taille+1 if total else 0}–{min((page+1)*taille,total)} sur {total} demandes")
        if b.button("Précédent", disabled=page==0, key="dem_prev", width="stretch"):
            st.session_state.page_demandes -= 1
            st.rerun()
        d.markdown(f"**{page+1} / {nb_pages}**")
        if f.button("Suivant", disabled=page+1>=nb_pages, key="dem_next", width="stretch"):
            st.session_state.page_demandes += 1
            st.rerun()


# ==========================================
# PAGE NOUVEAU RENDEZ-VOUS
# ==========================================

def nouveau_rdv(c):

    ui.hero(

        "Nouveau rendez-vous",

        "Le créneau et le rendez-vous sont "
        "enregistrés ensemble, dans une transaction.",

        "reservation"
    )

    gauche, droite = st.columns(
        [1, 1],
        gap="medium"
    )

    with gauche, st.container(key="carte_qui"):

        ui.titre("Patient et médecin")

        patient_id = choisir_patient(c, "sec")

        specialite = st.selectbox(
            "Spécialité",
            list(SPECIALITES)
        )

        noms = {

            m["_id"]: m["nom"]

            for m in c.medecins(specialite)
        }

        medecin_id = st.selectbox(

            "Médecin",

            list(noms),

            format_func=noms.get,

            placeholder="Aucun médecin actif"
        )

        motif = st.text_input(
            "Motif",
            max_chars=200
        )

    with droite, st.container(key="carte_quand"):

        ui.titre("Date et créneau")

        d, heure = (

            choisir_creneau(c, medecin_id, "sec")

            if medecin_id

            else (None, None)
        )

        if st.button(

            "Enregistrer le rendez-vous",

            type="primary",

            icon=":material/check:",

            width="stretch",

            disabled=not (patient_id and heure)

        ):

            rdv = c.prendre_rdv(

                patient_id,

                medecin_id,

                d,

                heure,

                motif
            )

            ui.message(

                f"Rendez-vous {rdv['_id']} enregistré : "

                f"{rdv['patient']['nom']}, "

                f"{ui.date_fr(d, True)} à {heure}"
            )

            st.rerun()


# ==========================================
# PAGE PATIENTS
# ==========================================

def patients(c):

    ui.hero(

        "Patients",

        "Gestion des patients de la clinique.",

        "patients"
    )

    a, b, d = st.columns(

        [2.4, 1.5, 1.2],

        vertical_alignment="bottom"
    )

    texte = a.text_input(

        "Rechercher un patient",

        placeholder="Nom ou numéro"
    )

    sexe = b.segmented_control(

        "Afficher",

        ["Tous", "Femmes", "Hommes"],

        default="Tous"
    )

    with d.popover(

        "Nouveau patient",

        icon=":material/add:",

        type="primary",

        width="stretch"

    ), st.form(

        "form_patient",

        clear_on_submit=True

    ):

        nom = st.text_input("Nom complet *")

        genre = st.radio(

            "Sexe",

            ["F", "M"],

            horizontal=True
        )

        naissance = st.date_input(

            "Date de naissance",

            date(1995, 1, 1),

            min_value=date(1915, 1, 1),

            max_value=date.today(),

            format="DD/MM/YYYY"
        )

        tel = st.text_input(

            "Téléphone *",

            placeholder="+212 6 ..."
        )

        ville = st.selectbox(

            "Ville",

            VILLES
        )

        allergies = st.multiselect(

            "Allergies",

            ALLERGIES
        )

        if st.form_submit_button(

            "Enregistrer",

            type="primary",

            width="stretch"

        ):

            id_ = c.ajouter_patient(

                nom,

                genre,

                naissance,

                tel,

                ville,

                allergies
            )

            ui.message(
                f"Patient {id_} ajouté"
            )

            st.rerun()

    # RECHERCHE ET PAGINATION

    recherche = (texte, sexe)

    if (
        st.session_state.get("recherche_patients")
        != recherche
    ):

        st.session_state.update(

            recherche_patients=recherche,

            page_patients=0
        )

    page = st.session_state.page_patients

    liste, total = c.chercher_patients(

        texte,

        {
            "Femmes": "F",
            "Hommes": "M"
        }.get(sexe),

        page
    )

    with st.container(key="carte_patients"):

        if liste:

            ui.tableau(

                [
                    "Patient",
                    "Âge",
                    "Téléphone",
                    "Ville",
                    "Allergies"
                ],

                [

                    [

                        ui.personne(
                            p["nom"],
                            p["_id"],
                            38
                        ),

                        f"{age(p)} ans",

                        e(p["telephone"]),

                        e(p["ville"]),

                        ui.etiquettes(
                            p["allergies"],
                            "rouge"
                        )
                    ]

                    for p in liste
                ]
            )

        else:

            st.info(
                "Aucun patient trouvé."
            )

        x, y, z = st.columns(

            [4, 1, 1],

            vertical_alignment="center"
        )

        x.caption(

            f"{ui.nombre(total)} patients · "

            f"page {page + 1} sur "

            f"{max(1, -(-total // 8))}"
        )

        if y.button(

            "Précédent",

            disabled=page == 0,

            width="stretch"

        ):

            st.session_state.page_patients -= 1

            st.rerun()

        if z.button(

            "Suivant",

            disabled=(page + 1) * 8 >= total,

            width="stretch"

        ):

            st.session_state.page_patients += 1

            st.rerun()