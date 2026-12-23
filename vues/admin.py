"""Interface ADMIN : statistiques (A5 et agregations), medecins, etat de la base."""
from html import escape as e

import altair as alt
import pandas as pd
import streamlit as st

import ui
from donnees_reference import SPECIALITES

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


def dashboard(c):
    ui.hero("Dashboard", "Vue globale de l'activité de la clinique.", "dashboard")
    t = c.totaux()
    for col, (cle, ic, v, l) in zip(st.columns(4), [
            ("p", "patients", t["patients"], "Patients"), ("m", "medecins", t["medecins"], "Médecins actifs"),
            ("r", "calendrier", t["rdv_jour"], "Rendez-vous aujourd'hui"), ("c", "coeur", t["consultations"], "Consultations")]):
        with col:
            ui.chiffre(cle, ic, ui.nombre(v), l)

    a5 = pd.DataFrame(_stats(c, "consultations_par_specialite_et_mois", 12))
    gauche, droite = st.columns([1.5, 1], gap="medium")
    with gauche, st.container(key="carte_evolution"):
        ui.titre("Évolution des consultations")
        if a5.empty:
            st.info("Aucune consultation sur 12 mois.")
        else:
            m = a5.groupby("mois", as_index=False)["nombre"].sum()
            m["libelle"] = m["mois"].map(_mois)
            base = alt.Chart(m).encode(x=alt.X("libelle:N", sort=None, title=None, axis=alt.Axis(labelAngle=0, labelOverlap=True)),
                                       y=alt.Y("nombre:Q", title=None), tooltip=[alt.Tooltip("libelle", title="Mois"), alt.Tooltip("nombre", title="Consultations")])
            aire = base.mark_area(color={"gradient": "linear", "x1": 0, "x2": 0, "y1": 0, "y2": 1, "stops": [
                {"offset": 0, "color": "#8fdcc0"}, {"offset": 1, "color": "#f3fbf8"}]})
            ligne = base.mark_line(color="#0b8a5c", strokeWidth=2.5, point=alt.OverlayMarkDef(filled=False, fill="white", size=55, color="#0b8a5c"))
            st.altair_chart(_style(aire + ligne, 250), width="stretch")
            st.caption("Le mois en cours n'est pas terminé.")
    with droite, st.container(key="carte_jour"):
        ui.titre("Prochains rendez-vous du jour")
        jour = c.rdv_du_jour()
        if jour:
            ui.tableau(["Heure", "Patient", "Statut"], [[f"<b>{r['heure']}</b>", ui.personne(r["patient"]["nom"], r["medecin"]["specialite"], 34),
                                                         ui.badge(r["statut"])] for r in jour])
        else:
            st.info("Plus aucun rendez-vous aujourd'hui.")

    gauche, droite = st.columns([1.5, 1], gap="medium")
    with gauche, st.container(key="carte_repartition"):
        ui.titre("Répartition des consultations sur 12 mois")
        if not a5.empty:
            s = a5.groupby("specialite", as_index=False)["nombre"].sum().sort_values("nombre", ascending=False)
            tete = s.head(4)
            r = pd.concat([tete, pd.DataFrame([{"specialite": "Autres", "nombre": s["nombre"][4:].sum()}])], ignore_index=True)
            r = r[r["nombre"] > 0]
            r["libelle"] = [f"{x} · {100 * n / r['nombre'].sum():.0f} %" for x, n in zip(r["specialite"], r["nombre"])]
            donut = alt.Chart(r).mark_arc(innerRadius=62, outerRadius=100, stroke="white", strokeWidth=2).encode(
                theta=alt.Theta("nombre:Q"), order=alt.Order("nombre:Q", sort="descending"),
                color=alt.Color("libelle:N", sort=list(r["libelle"]), scale=alt.Scale(domain=list(r["libelle"]), range=VERTS[:len(r)]),
                                legend=alt.Legend(orient="right", labelLimit=260, rowPadding=8, symbolType="circle")),
                tooltip=["specialite", "nombre"])
            st.altair_chart(_style(donut, 230), width="stretch")
    with droite, st.container(key="carte_rappels"):
        ui.titre("Rappels")
        ui.details([("Rendez-vous à confirmer", ui.nombre(c.nb_en_attente())), ("Rendez-vous aujourd'hui", t["rdv_jour"])])


def medecins(c):
    ui.hero("Médecins", "Gestion de l'équipe médicale.", "medecins")
    a, b = st.columns([3, 1.2], vertical_alignment="bottom")
    filtre = a.selectbox("Spécialité", ["Toutes"] + list(SPECIALITES), key="adm_spe")
    with b.popover("Nouveau médecin", icon=":material/add:", type="primary", width="stretch"), st.form("form_medecin", clear_on_submit=True):
        nom = st.text_input("Nom complet *")
        specialite = st.selectbox("Spécialité", list(SPECIALITES))
        tel = st.text_input("Téléphone")
        exp = st.number_input("Années d'expérience", 0, 60, 5)
        if st.form_submit_button("Enregistrer", type="primary", width="stretch"):
            id_ = c.ajouter_medecin(nom, specialite, tel, int(exp))
            ui.message(f"Médecin {id_} ajouté, avec 60 jours d'agenda")
            st.rerun()
    liste = c.medecins(None if filtre == "Toutes" else filtre, actifs=False)
    with st.container(key="carte_medecins"):
        for m in liste:
            x, y, z, s, t = st.columns([2.2, 1.7, 1.7, .9, 1.2], vertical_alignment="center")
            x.html(ui.personne(m["nom"], f"{m['_id']} · {m['experience']} ans d'expérience", 38))
            y.html(ui.etiquettes([m["specialite"]]))
            z.html(e(m["telephone"]) or "Non renseigné")
            s.html('<span class="cf-b vert">Actif</span>' if m["actif"] else '<span class="cf-b jaune">Inactif</span>')
            if t.button("Désactiver" if m["actif"] else "Réactiver", key=f"act_{m['_id']}", width="stretch"):
                c.changer_activite(m["_id"], not m["actif"])
                st.rerun()
        st.caption(f"{len(liste)} médecins. Un médecin inactif n'apparaît plus à la réservation.")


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
