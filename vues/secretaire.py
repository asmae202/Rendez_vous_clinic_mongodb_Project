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
from services import ErreurMetier
from pymongo.errors import PyMongoError


# Composant Streamlit v2 : conserve le calendrier HTML et transmet les clics.
calendrier_interactif = st.components.v2.component(
    "clinique_calendrier",
    html='<div class="calendrier-contenu"></div>',
    isolate_styles=False,
    js="""
    export default function(component) {
        const { parentElement, data, setTriggerValue } = component;
        const calendrier = parentElement.querySelector('.calendrier-contenu');
        calendrier.innerHTML = data;
        calendrier.querySelectorAll('[data-rdv]').forEach(bouton => {
            bouton.onclick = () => setTriggerValue('rdv_id', bouton.dataset.rdv);
        });
    }
    """
)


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
            "ANNULE": "#ef4444",
            "REJETE": "#be123c"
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

def _grille(rdvs, lundi, jour_selectionne):

    """Planning interactif de la semaine, du lundi au samedi."""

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

        classe = "j on" if d == jour_selectionne else "j"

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

                rdv_id = e(str(r["_id"]), quote=True)

                h += (
                    f'<button type="button" class="cf-ev {statut[1]}" '
                    f'data-rdv="{rdv_id}" '
                    f'title="{nom} : {statut[0]}">'
                    f'{nom}</button>'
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

    /* Boutons du calendrier : mêmes couleurs et mise en page. */
    .st-key-carte_planning button.cf-ev {
        display: block;
        width: 100%;
        border: none;
        border-left: 4px solid currentColor;
        text-align: left;
        font-family: inherit;
        font-weight: 650;
        font-size: 12px;
        cursor: pointer;
        border-radius: 7px;
        transition: filter .2s;
    }

    .st-key-carte_planning button.cf-ev:focus-visible {
        outline: 2px solid #087f5b;
        outline-offset: 2px;
    }

    </style>
    """)
def _planning_kpi(titre, valeur, icone):
    st.html(f"""<div class="sec-plan-kpi"><div>
        <div class="sec-plan-kpi-label">{e(titre)}</div>
        <div class="sec-plan-kpi-value">{valeur}</div></div>
        <div class="sec-plan-icon">{ui.icone(icone, 25)}</div></div>""")


@st.dialog("Détails du rendez-vous", width="medium")
def details_rdv(c, rdv_id):
    """Affiche le rendez-vous sélectionné et les actions autorisées."""
    try:
        r = c.base.rendez_vous.find_one({"_id": rdv_id})
    except PyMongoError:
        st.error("Impossible de consulter le rendez-vous.")
        return

    if not r:
        st.error("Rendez-vous introuvable.")
        return

    def lignes(paires):
        return "".join(
            f'<div class="sec-rdv-mini-ligne"><span>{e(libelle)}</span>'
            f'<strong>{e(str(valeur))}</strong></div>'
            for libelle, valeur in paires
        )

    infos_patient = lignes([
        ("Patient", r["patient"]["nom"]),
        ("Identifiant", r["patient"]["_id"]),
        ("Motif", r.get("motif") or "Non précisé"),
    ])
    infos_rdv = lignes([
        ("Médecin", r["medecin"]["nom"]),
        ("Spécialité", r["medecin"]["specialite"]),
        ("Date", ui.date_fr(r["date"], True)),
        ("Heure", r["heure"]),
    ] + ([("Motif du rejet", r.get("motif_rejet") or "Non renseigné")]
         if r["statut"] == "REJETE" else []))

    st.html(f"""
    <style>
      .sec-rdv-mini {{ font-size:13px; color:#142238; }}
      .sec-rdv-mini-entete {{ display:flex; align-items:center; justify-content:space-between;
         gap:8px; margin-bottom:9px; color:#64748b; }}
      .sec-rdv-mini-grille {{ display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:10px; }}
      .sec-rdv-mini-bloc {{ min-width:0; border:1px solid #e1ece7; background:#fff;
         border-radius:10px; padding:9px 11px; }}
      .sec-rdv-mini-titre {{ font-weight:750; font-size:14px; color:#087f5b;
         padding-bottom:6px; border-bottom:1px solid #e8efec; }}
      .sec-rdv-mini-ligne {{ display:grid; grid-template-columns:minmax(65px,.8fr) minmax(0,1.3fr);
         gap:5px; padding:5px 0; line-height:1.35; border-bottom:1px solid #edf2f4; }}
      .sec-rdv-mini-ligne:last-child {{ border-bottom:none; }}
      .sec-rdv-mini-ligne span {{ color:#64748b; }}
      .sec-rdv-mini-ligne strong {{ color:#142238; font-weight:650; text-align:right; overflow-wrap:anywhere; }}
      @media(max-width:520px) {{ .sec-rdv-mini-grille {{ grid-template-columns:1fr; }} }}
    </style>
    <div class="sec-rdv-mini">
      <div class="sec-rdv-mini-entete">
        <span>Rendez-vous {e(str(rdv_id))}</span>{ui.badge(r["statut"])}
      </div>
      <div class="sec-rdv-mini-grille">
        <div class="sec-rdv-mini-bloc"><div class="sec-rdv-mini-titre">Patient</div>{infos_patient}</div>
        <div class="sec-rdv-mini-bloc"><div class="sec-rdv-mini-titre">Rendez-vous</div>{infos_rdv}</div>
      </div>
    </div>
    """)

    statut = r["statut"]
    debut = datetime.combine(
        r["date"].date(), datetime.strptime(r["heure"], "%H:%M").time()
    )
    fin = debut + timedelta(minutes=30)
    maintenant = datetime.now()

    if statut == "CONFIRME":
        confirmer_annulation = False
        if debut > maintenant:
            confirmer_annulation = st.checkbox(
                "Je confirme l'annulation du rendez-vous",
                key=f"annulation_confirmer_{rdv_id}",
            )
        a, b = st.columns(2)
        try:
            if a.button(
                "Marquer absent", icon=":material/person_off:",
                width="stretch", disabled=maintenant < fin,
                key=f"plan_absent_{rdv_id}",
            ) and datetime.now() >= fin:
                c.marquer_absent_secretaire(r["_id"])
                ui.message("Patient marqué comme absent.")
                st.rerun()

            if b.button(
                "Annuler le rendez-vous", icon=":material/event_busy:",
                width="stretch", disabled=not confirmer_annulation or debut <= maintenant,
                key=f"plan_annuler_{rdv_id}",
            ) and confirmer_annulation and datetime.now() < debut:
                c.annuler_rdv(r["_id"])
                ui.message("Rendez-vous annulé.")
                st.rerun()
        except ErreurMetier as err:
            st.error(str(err))
        except PyMongoError:
            st.error("Erreur lors de l'opération MongoDB.")
    elif statut == "EN_ATTENTE":
        st.info("Cette demande doit être traitée dans l'interface Demandes.")
    else:
        st.info("Aucune action disponible pour ce rendez-vous.")

    if st.button("Fermer", width="stretch", key=f"plan_fermer_{rdv_id}"):
        st.rerun()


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
        statuts = d.multiselect("Statuts", list(ui.STATUTS), default=[s for s in ui.STATUTS if s not in ("ANNULE", "REJETE")], format_func=lambda s: ui.STATUTS[s][0], key="plan_statuts")
    if not medecin_id:
        st.info("Aucun médecin disponible.")
        return
    def changer_semaine(n):
        st.session_state.planning_date += timedelta(days=7*n)
    def aujourd_hui():
        st.session_state.planning_date = date.today()
    jour_selectionne = st.session_state.planning_date
    lundi = jour_selectionne - timedelta(days=jour_selectionne.weekday())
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
        resultat = calendrier_interactif(
            data=_grille(rdvs, lundi, jour_selectionne),
            key="calendrier_secretaire",
            on_rdv_id_change=lambda: None,
        )
        st.html('<div class="sec-legende">' + ''.join(ui.badge(s) for s in ui.STATUTS) + '</div>')
    rdv_id = resultat.rdv_id
    if rdv_id and any(r["_id"] == rdv_id for r in rdvs):
        details_rdv(c, rdv_id)


def _badge_priorite(r):
    """Les anciens rendez-vous sans priorité sont considérés comme normaux."""
    urgente = r.get("priorite") == "URGENTE"
    libelle = "Urgente" if urgente else "Normale"
    fond = "#FCE2E5" if urgente else "#EDF2F4"
    couleur = "#A21D37" if urgente else "#475569"
    return (
        f'<span style="display:inline-block;padding:5px 10px;border-radius:8px;'
        f'background:{fond};color:{couleur};font-size:13px;font-weight:700;">'
        f'{libelle}</span>'
    )


@st.dialog("Détails de la demande", width="medium")
def details_demande(c, rdv_id):
    """Consulte la demande et permet son traitement."""
    try:
        r = c.base.rendez_vous.find_one({"_id": rdv_id})
        if not r:
            st.error("Demande introuvable.")
            return
        patient = c.patient(r["patient"]["_id"]) or {}
    except PyMongoError:
        st.error("Impossible de consulter cette demande.")
        return

    def lignes(paires):
        return "".join(
            f'<div class="sec-dem-mini-ligne"><span>{e(libelle)}</span>'
            f'<strong>{e(str(valeur))}</strong></div>'
            for libelle, valeur in paires
        )

    infos_patient = lignes([
        ("Nom", patient.get("nom") or r["patient"]["nom"]),
        ("Identifiant", r["patient"]["_id"]),
        ("Âge", f"{age(patient)} ans" if patient.get("date_naissance") else "Non renseigné"),
        ("Téléphone", patient.get("telephone") or "Non renseigné"),
        ("Ville", patient.get("ville") or "Non renseignée"),
    ])
    infos_rdv = lignes([
        ("Médecin", r["medecin"]["nom"]),
        ("Spécialité", r["medecin"]["specialite"]),
        ("Date", ui.date_fr(r["date"], True)),
        ("Heure", r["heure"]),
        ("Motif", r.get("motif") or "Non précisé"),
    ] + ([("Motif du rejet", r.get("motif_rejet") or "Non renseigné")]
         if r["statut"] == "REJETE" else []))

    st.html(f"""
    <style>
      .sec-dem-mini {{ font-size: 13px; color: #142238; }}
      .sec-dem-mini-entete {{
          display: flex; align-items: center; justify-content: space-between;
          gap: 8px; margin-bottom: 12px; color: #64748b;
      }}
      .sec-dem-mini-grille {{
          display: grid; grid-template-columns: repeat(2, minmax(0, 1fr));
          gap: 10px;
      }}
      .sec-dem-mini-bloc {{
          border: 1px solid #e1ece7; border-radius: 10px;
          padding: 10px 12px; background: #fff; min-width: 0;
      }}
      .sec-dem-mini-titre {{
          font-size: 14px; font-weight: 750; color: #087f5b;
          margin-bottom: 5px; padding-bottom: 5px;
          border-bottom: 1px solid #e8efec;
      }}
      .sec-dem-mini-ligne {{
          display: grid; grid-template-columns: minmax(65px, 0.8fr) minmax(0, 1.6fr);
          gap: 5px; align-items: baseline; padding: 5px 0;
          border-bottom: 1px solid #edf2f4; line-height: 1.35;
      }}
      .sec-dem-mini-ligne:last-child {{ border-bottom: none; }}
      .sec-dem-mini-ligne span {{ color: #64748b; }}
      .sec-dem-mini-ligne strong {{
          color: #142238; font-weight: 650; text-align: right;
          overflow-wrap: anywhere;
      }}
      @media (max-width: 560px) {{
          .sec-dem-mini-grille {{ grid-template-columns: 1fr; }}
      }}
    </style>
    <div class="sec-dem-mini">
      <div class="sec-dem-mini-entete">
        <span>Demande {e(str(rdv_id))}</span><span>{_badge_priorite(r)} &nbsp; {ui.badge(r["statut"])}</span>
      </div>
      <div class="sec-dem-mini-grille">
        <div class="sec-dem-mini-bloc">
          <div class="sec-dem-mini-titre">Patient</div>{infos_patient}
        </div>
        <div class="sec-dem-mini-bloc">
          <div class="sec-dem-mini-titre">Rendez-vous</div>{infos_rdv}
        </div>
      </div>
    </div>
    """)

    debut = datetime.combine(
        r["date"].date(), datetime.strptime(r["heure"], "%H:%M").time()
    )
    if r["statut"] != "EN_ATTENTE":
        st.info("Cette demande a déjà été traitée.")
    elif debut <= datetime.now():
        st.warning("Le créneau de cette demande est déjà passé.")
    else:
        confirmer_refus = st.checkbox(
            "Je confirme le refus et la libération du créneau.",
            key=f"dem_confirmer_refus_{rdv_id}",
        )
        motif_rejet = ""
        if confirmer_refus:
            motif_rejet = st.text_input(
                "Motif du rejet *", max_chars=500,
                placeholder="Précisez la raison du refus",
                key=f"dem_motif_rejet_{rdv_id}",
            )
        a, b = st.columns(2)
        try:
            if a.button(
                "Confirmer", type="primary", icon=":material/check:",
                key=f"dialog_dem_ok_{rdv_id}", width="stretch",
                disabled=confirmer_refus,
            ):
                if datetime.now() >= debut:
                    raise ErreurMetier("Le créneau de cette demande est déjà passé.")
                c.confirmer_rdv(rdv_id)
                ui.message("Rendez-vous confirmé.")
                st.rerun()

            if b.button(
                "Refuser", icon=":material/close:",
                key=f"dialog_dem_non_{rdv_id}", width="stretch",
                disabled=not confirmer_refus or not motif_rejet.strip(),
            ) and confirmer_refus:
                if datetime.now() >= debut:
                    raise ErreurMetier("Le créneau de cette demande est déjà passé.")
                c.rejeter_rdv(rdv_id, motif_rejet)
                ui.message("Demande refusée, créneau libéré.")
                st.rerun()
        except ErreurMetier as err:
            st.error(str(err))
        except PyMongoError:
            st.error("Erreur lors de l'opération MongoDB.")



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
            for col, titre in zip(st.columns([2,2,1.6,1.1,1.2]), ["Patient", "Médecin", "Date et heure", "Priorité", "Action"]):
                col.markdown(f"**{titre}**")
            st.divider()
        for r in liste:
            a,b,d,prio,f = st.columns([2,2,1.6,1.1,1.2], vertical_alignment="center")
            a.html(ui.personne(r["patient"]["nom"], r["patient"]["_id"], 38))
            b.html(f'<b>{e(r["medecin"]["nom"])}</b><br>{e(r["medecin"]["specialite"])}')
            d.html(f'{ui.date_fr(r["date"], True)}<br><b>{e(r["heure"])}</b>')
            prio.html(_badge_priorite(r))
            if f.button(
                "Voir détails", icon=":material/visibility:",
                key=f"dem_details_{r['_id']}", width="stretch",
            ):
                details_demande(c, r["_id"])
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
    """A1 / A2 : réserver un créneau libre pour un patient, avec la transaction existante."""
    # Traiter les changements avant la création des widgets Streamlit.
    nouveau_patient_id = st.session_state.pop("nr_nouveau_patient", None)
    if nouveau_patient_id:
        st.session_state["nr_recherche"] = str(nouveau_patient_id)
        st.session_state["nr_patient"] = nouveau_patient_id

    if st.session_state.pop("nr_reinitialiser", False):
        st.session_state["nr_patient"] = None
        st.session_state["nr_motif"] = ""
        st.session_state["nr_heure"] = None

    st.html("""
    <style>
      .st-key-nr_banniere .cf-hero { min-height: 122px; padding: 0.7rem 0.4rem; }
      .st-key-nr_banniere .cf-hero .t { font-size: 1.85rem; }
      .sec-nr-patient {
          display:flex; align-items:center; gap:10px; background:#e5f5ee;
          border:1px solid #d6ebe1; border-radius:12px; padding:10px;
          color:#087f5b; font-size:13px;
      }
      .sec-nr-patient b { color:#075b43; font-size:14px; }
      .sec-nr-resume {
          border:1px solid #dcebe5; border-radius:12px; padding:12px;
          background:#f9fcfb; color:#142238;
      }
      .sec-nr-resume-titre { font-size:15px; font-weight:750; margin-bottom:6px; }
      .sec-nr-resume .cf-d { padding:4px 0; font-size:13px; line-height:1.35; }
      .sec-nr-resume .cf-d b { overflow-wrap:anywhere; }
    </style>
    """)
    with st.container(key="nr_banniere"):
        ui.hero("Nouveau rendez-vous", "Planifiez une consultation pour un patient de la clinique.", "reservation")

    # Création rapide d'un patient sans quitter le formulaire de réservation.
    @st.dialog("Nouveau patient", width="medium")
    def creer_patient_rapide():
        with st.form("nr_form_patient"):
            nom = st.text_input("Nom complet *")
            a, b = st.columns(2)
            sexe = a.radio("Sexe", ["F", "M"], horizontal=True)
            naissance = b.date_input(
                "Date de naissance", date(1995, 1, 1),
                min_value=date(1915, 1, 1), max_value=date.today(),
                format="DD/MM/YYYY",
            )
            telephone = st.text_input("Téléphone *", placeholder="+212 6 ...")
            ville = st.selectbox("Ville", VILLES)
            allergies = st.multiselect("Allergies", ALLERGIES)
            if st.form_submit_button("Enregistrer le patient", type="primary", width="stretch"):
                if not nom.strip() or not telephone.strip():
                    st.error("Le nom et le téléphone sont obligatoires.")
                else:
                    try:
                        patient_id = c.ajouter_patient(nom, sexe, naissance, telephone, ville, allergies)
                        # La sélection sera effectuée au prochain rerun, avant les widgets.
                        st.session_state["nr_nouveau_patient"] = patient_id
                        ui.message(f"Patient {patient_id} ajouté.")
                        st.rerun()
                    except ErreurMetier as err:
                        st.error(str(err))
                    except PyMongoError:
                        st.error("Impossible d'enregistrer le patient. Vérifiez MongoDB.")

    def changer_recherche_patient():
        st.session_state["nr_patient"] = None

    gauche, droite = st.columns([1, 1], gap="medium")
    patient_id = None
    patient = None
    medecin_id = None
    medecin = None
    motif = ""

    with gauche, st.container(key="carte_qui"):
        ui.titre("Patient et médecin")

        recherche = st.text_input(
            "Rechercher un patient", placeholder="Nom ou numéro (ex. P00001)",
            key="nr_recherche", on_change=changer_recherche_patient,
        )
        if recherche.strip():
            trouves, total = c.chercher_patients(recherche, taille=30)
            par_id = {p["_id"]: p for p in trouves}
            if par_id:
                patient_id = st.selectbox(
                    f"Patient ({ui.nombre(total)} trouvé(s))", list(par_id), index=None,
                    format_func=lambda identifiant: f"{par_id[identifiant]['nom']} · {identifiant}",
                    placeholder="Sélectionnez le patient", key="nr_patient",
                )
                patient = par_id.get(patient_id)
            else:
                st.info("Aucun patient trouvé. Vous pouvez créer sa fiche.")
        else:
            st.caption("Saisissez un nom ou un identifiant pour rechercher le patient.")

        if patient:
            telephone = patient.get("telephone") or "Téléphone non renseigné"
            st.html(
                f'<div class="sec-nr-patient"><div><b>{e(patient["nom"])}</b><br>'
                f'{e(str(patient["_id"]))} · {e(str(telephone))}</div></div>'
            )

        if st.button("Ajouter un nouveau patient", icon=":material/person_add:", width="stretch", key="nr_ajouter"):
            creer_patient_rapide()

        specialite = st.selectbox("Spécialité", list(SPECIALITES), index=None,
                                  placeholder="Choisissez une spécialité", key="nr_specialite")
        if specialite:
            medecins = {m["_id"]: m for m in c.medecins(specialite)}
            medecin_id = st.selectbox(
                "Médecin", list(medecins), index=None,
                format_func=lambda identifiant: medecins[identifiant]["nom"],
                placeholder="Choisissez un médecin" if medecins else "Aucun médecin actif",
                key=f"nr_medecin_{specialite}", disabled=not medecins,
            )
            medecin = medecins.get(medecin_id)
        else:
            st.selectbox("Médecin", [], index=None, placeholder="Choisissez une spécialité d'abord", disabled=True, key="nr_medecin_vide")

        motif = st.text_input("Motif de consultation", max_chars=200, key="nr_motif", placeholder="Ex. Consultation de contrôle")

    with droite, st.container(key="carte_quand"):
        ui.titre("Date et créneau")
        d, heure = (None, None)
        if medecin_id:
            d = st.date_input(
                "Choisissez une date",
                value=date.today() + timedelta(days=1),
                min_value=date.today(),
                max_value=date.today() + timedelta(days=60),
                format="DD/MM/YYYY",
                key="date_nr",
            )

            # Horaires de la clinique : samedi matin uniquement, dimanche fermé.
            if d.weekday() == 6:
                tous_creneaux = []
            elif d.weekday() == 5:
                tous_creneaux = MATIN
            else:
                tous_creneaux = MATIN + APRES_MIDI

            # A1 : seuls les créneaux réellement libres dans MongoDB sont activés.
            libres = set(c.creneaux_libres(medecin_id, d)) if tous_creneaux else set()
            libres.intersection_update(tous_creneaux)
            contexte = (medecin_id, d)

            if st.session_state.get("nr_contexte") != contexte:
                st.session_state["nr_contexte"] = contexte
                st.session_state["nr_heure"] = None

            # Une réservation concurrente peut rendre l'ancienne sélection indisponible.
            if st.session_state.get("nr_heure") not in libres:
                st.session_state["nr_heure"] = None

            if not tous_creneaux:
                st.info("La clinique est fermée le dimanche.")
            else:
                st.markdown(f"**Créneaux disponibles ({len(libres)})**")
                colonnes = st.columns(4)
                for i, h in enumerate(tous_creneaux):
                    disponible = h in libres
                    selectionne = st.session_state.get("nr_heure") == h
                    with colonnes[i % 4]:
                        if st.button(
                            h,
                            key=f"nr_creneau_{medecin_id}_{d}_{h}",
                            type="primary" if selectionne else "secondary",
                            disabled=not disponible,
                            width="stretch",
                            help=("Créneau disponible" if disponible
                                  else "Créneau occupé ou indisponible"),
                        ) and disponible:
                            st.session_state["nr_heure"] = h
                            st.rerun()

                st.caption("Créneaux grisés : occupés ou indisponibles.")
                if not libres:
                    st.warning("Aucun créneau disponible pour cette date.")
                heure = st.session_state.get("nr_heure")
        else:
            st.session_state["nr_contexte"] = None
            st.session_state["nr_heure"] = None
            st.info("Sélectionnez un médecin pour voir ses créneaux disponibles.")

        def resume_ligne(libelle, valeur):
            return f'<div class="cf-d"><span>{e(libelle)}</span><b>{e(str(valeur))}</b></div>'

        resume = [
            ("Patient", patient["nom"] if patient else "À sélectionner"),
            ("Médecin", medecin["nom"] if medecin else "À sélectionner"),
            ("Date", ui.date_fr(d, True) if d else "À sélectionner"),
            ("Heure", heure or "À sélectionner"),
            ("Durée", "30 minutes"),
        ]
        st.html(
            '<div class="sec-nr-resume"><div class="sec-nr-resume-titre">Récapitulatif</div>'
            + ''.join(resume_ligne(k, v) for k, v in resume)
            + '<div style="margin-top:6px">' + ui.badge("CONFIRME")
            + ' <small>après enregistrement</small></div></div>'
        )

        pret = bool(patient_id and medecin_id and d and heure)
        if st.button(
            "Enregistrer le rendez-vous", type="primary", icon=":material/check:",
            width="stretch", disabled=not pret, key="nr_enregistrer",
        ) and pret:
            try:
                # A2 / E5 : réservation et création dans une seule transaction.
                # Le service vérifie de nouveau la disponibilité du créneau.
                rdv = c.prendre_rdv(patient_id, medecin_id, d, heure, motif, statut="CONFIRME")
                st.session_state["nr_reinitialiser"] = True
                ui.message(
                    f"Rendez-vous {rdv['_id']} confirmé : {rdv['patient']['nom']}, "
                    f"{ui.date_fr(d, True)} à {heure}."
                )
                st.rerun()
            except ErreurMetier as err:
                st.error(str(err))
            except PyMongoError:
                st.error("Impossible d'enregistrer le rendez-vous. Vérifiez MongoDB.")


# ==========================================
# PAGE PATIENTS
# ==========================================

@st.dialog("Fiche patient", width="medium")
def details_patient(c, patient_id):
    """Fiche administrative et historique des rendez-vous, sans données de consultation."""
    try:
        patient = c.patient(patient_id)
    except PyMongoError:
        st.error("Impossible de consulter la fiche du patient.")
        return
    if not patient:
        st.error("Patient introuvable.")
        return

    st.html(ui.personne(patient["nom"], str(patient_id), 46))
    onglet = st.segmented_control(
        "Fiche patient", ["Informations", "Historique RDV", "Modifier"],
        default="Informations", label_visibility="collapsed",
        key=f"fiche_patient_onglet_{patient_id}",
    )

    if onglet == "Modifier":
        naissance_actuelle = patient.get("date_naissance")
        if isinstance(naissance_actuelle, datetime):
            naissance_actuelle = naissance_actuelle.date()
        if not isinstance(naissance_actuelle, date):
            naissance_actuelle = None

        with st.form(key=f"fiche_patient_modif_{patient_id}"):
            gauche, droite = st.columns(2)
            with gauche:
                nom = st.text_input("Nom complet *", value=patient.get("nom") or "")
                telephone = st.text_input("Téléphone *", value=patient.get("telephone") or "")
                ville = st.text_input("Ville", value=patient.get("ville") or "")
            with droite:
                email = st.text_input("Email", value=patient.get("email") or "")
                naissance = st.date_input(
                    "Date de naissance *", value=naissance_actuelle,
                    min_value=min(date(1900, 1, 1), naissance_actuelle or date.today()),
                    max_value=date.today(), format="DD/MM/YYYY",
                )
            st.caption("L’identifiant et les données médicales ne sont pas modifiables ici.")
            enregistrer = st.form_submit_button(
                "Enregistrer les modifications", type="primary", width="stretch"
            )
        if enregistrer:
            try:
                c.modifier_patient(
                    patient_id, nom=nom, telephone=telephone, ville=ville,
                    email=email, naissance=naissance,
                )
                ui.message("Informations du patient mises à jour.")
                st.rerun()
            except ErreurMetier as err:
                st.error(str(err))
            except PyMongoError:
                st.error("Impossible d’enregistrer les modifications dans MongoDB.")
        return

    if onglet != "Historique RDV":
        def lignes(paires):
            return "".join(
                f'<div class="sec-fiche-ligne"><span>{e(libelle)}</span>'
                f'<strong>{e(str(valeur))}</strong></div>'
                for libelle, valeur in paires
            )

        infos = lignes([
            ("Nom complet", patient["nom"]),
            ("Identifiant", patient_id),
            ("Sexe", {"F": "Féminin", "M": "Masculin"}.get(patient.get("sexe"), "Non renseigné")),
            ("Âge", f"{age(patient)} ans" if patient.get("date_naissance") else "Non renseigné"),
        ])
        contact = lignes([
            ("Naissance", ui.date_fr(patient["date_naissance"], True) if patient.get("date_naissance") else "Non renseignée"),
            ("Téléphone", patient.get("telephone") or "Non renseigné"),
            ("Ville", patient.get("ville") or "Non renseignée"),
            ("Email", patient.get("email") or "Non renseigné"),
        ])
        st.html(f"""
        <style>
          .sec-fiche-grille {{ display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:10px; }}
          .sec-fiche-bloc {{ border:1px solid #e1ece7; border-radius:12px; padding:10px 12px; background:#fff; min-width:0; }}
          .sec-fiche-titre {{ color:#087f5b; font-size:14px; font-weight:750; padding-bottom:5px; border-bottom:1px solid #e8efec; }}
          .sec-fiche-ligne {{ display:grid; grid-template-columns:minmax(65px,.8fr) minmax(0,1.4fr); gap:6px; font-size:13px; line-height:1.35; padding:5px 0; border-bottom:1px solid #edf2f4; }}
          .sec-fiche-ligne:last-child {{ border-bottom:none; }}
          .sec-fiche-ligne span {{ color:#64748b; }}
          .sec-fiche-ligne strong {{ color:#142238; text-align:right; overflow-wrap:anywhere; }}
          .sec-fiche-allergies {{ margin-top:10px; padding:9px 12px; border:1px solid #e1ece7; border-radius:10px; color:#142238; font-size:13px; }}
          @media(max-width:560px) {{ .sec-fiche-grille {{ grid-template-columns:1fr; }} }}
        </style>
        <div class="sec-fiche-grille">
          <div class="sec-fiche-bloc"><div class="sec-fiche-titre">Identité</div>{infos}</div>
          <div class="sec-fiche-bloc"><div class="sec-fiche-titre">Coordonnées</div>{contact}</div>
        </div>
        <div class="sec-fiche-allergies"><b>Allergies déclarées :</b> {ui.etiquettes(patient.get("allergies") or [], "rouge")}</div>
        """)
        if st.button("Nouveau rendez-vous", type="primary", icon=":material/calendar_add_on:",
                     width="stretch", key=f"fiche_patient_rdv_{patient_id}"):
            # La page Nouveau rendez-vous sélectionne ce patient avant ses widgets.
            ui.aller("Nouveau rendez-vous", nr_nouveau_patient=patient_id,
                     nr_reinitialiser=False, nr_heure=None, nr_motif="")
        return

    # Historique administratif : limiter la projection aux données utiles.
    # Ne jamais lire les diagnostics, prescriptions ou comptes rendus médicaux.
    cle_page = f"fiche_patient_page_{patient_id}"
    taille = 5
    filtre = {"patient._id": patient_id}
    try:
        collection = c.base.rendez_vous
        total = collection.count_documents(filtre)
        nb_pages = max(1, (total + taille - 1) // taille)
        page = max(0, min(st.session_state.get(cle_page, 0), nb_pages - 1))
        st.session_state[cle_page] = page
        rdvs = list(collection.find(filtre, {
            "_id": 0, "date": 1, "heure": 1, "medecin.nom": 1,
            "medecin.specialite": 1, "statut": 1,
        }).sort([("date", -1), ("heure", -1), ("_id", -1)]).skip(page * taille).limit(taille))
    except PyMongoError:
        st.error("Impossible de charger les rendez-vous du patient.")
        return

    st.caption(f"{ui.nombre(total)} rendez-vous enregistrés · du plus récent au plus ancien")
    if not rdvs:
        st.info("Ce patient n'a aucun rendez-vous enregistré.")
        return

    def statut_html(statut):
        return ui.badge(statut) if statut in ui.STATUTS else e(str(statut))

    ui.tableau(["Date et heure", "Médecin / spécialité", "Statut"], [
        [
            f'{ui.date_fr(r["date"], True)}<br><b>{e(str(r["heure"]))}</b>',
            f'<b>{e(r["medecin"]["nom"])}</b><br>{e(r["medecin"].get("specialite", ""))}',
            statut_html(r["statut"]),
        ] for r in rdvs
    ])
    if nb_pages > 1:
        def changer_page(delta):
            st.session_state[cle_page] = max(0, min(page + delta, nb_pages - 1))
        a, b, d = st.columns([1, 1, 1], vertical_alignment="center")
        a.button("Précédent", key=f"fiche_patient_prev_{patient_id}", disabled=page == 0,
                 on_click=changer_page, args=(-1,), width="stretch")
        b.markdown(f"**{page + 1} / {nb_pages}**")
        d.button("Suivant", key=f"fiche_patient_next_{patient_id}", disabled=page + 1 >= nb_pages,
                 on_click=changer_page, args=(1,), width="stretch")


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

    nb_pages = max(1, (total + 7) // 8)
    if page >= nb_pages:
        st.session_state.page_patients = nb_pages - 1
        st.rerun()

    with st.container(key="carte_patients"):

        if liste:
            st.html("""
            <style>
              .st-key-patients_entete {
                background:#f3f7f9; border-radius:10px;
                padding:10px 12px; color:#142238; font-weight:650;
              }
              .sec-patient-sep { border-bottom:1px solid #edf2f4; margin:2px 0; }
            </style>
            """)
            largeurs = [2.1, 0.8, 1.7, 1.1, 1.1]
            with st.container(key="patients_entete"):
                for col, titre in zip(st.columns(largeurs),
                                      ["Patient", "Âge", "Téléphone", "Ville", "Action"]):
                    col.markdown(f"**{titre}**")
            for patient in liste:
                a, b, d, f, g = st.columns(largeurs, vertical_alignment="center")
                identifiant = patient["_id"]
                a.html(ui.personne(patient["nom"], str(identifiant), 38))
                b.html(f"{age(patient)} ans" if patient.get("date_naissance") else "—")
                d.html(e(str(patient.get("telephone") or "—")))
                f.html(e(str(patient.get("ville") or "—")))
                if g.button("Détails", icon=":material/visibility:",
                            key=f"patient_details_{identifiant}", width="stretch"):
                    st.session_state[f"fiche_patient_page_{identifiant}"] = 0
                    details_patient(c, identifiant)
                st.html('<div class="sec-patient-sep"></div>')
        else:
            st.info("Aucun patient trouvé.")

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
