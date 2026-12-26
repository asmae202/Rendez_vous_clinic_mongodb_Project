"""Tableau de bord de l'administrateur."""
from datetime import date
from html import escape as e

import pandas as pd
import streamlit as st

import ui
from connexion import jour
from services import ErreurMetier

MOIS = ["Janv", "Févr", "Mars", "Avr", "Mai", "Juin", "Juil", "Août", "Sep", "Oct", "Nov", "Déc"]
VERTS = ["#046a2f", "#0a8f43", "#12c05e", "#52e08c", "#c4f3d6"]

CSS = """<style>
[data-testid="stAppViewContainer"]{background:#f6f9fc}
[data-testid="stAppViewContainer"]::after,.cf-feuille{display:none}
.stMainBlockContainer{padding:0 2rem 2rem}
.st-key-carte_evolution,.st-key-carte_repartition,.st-key-carte_rdv,.st-key-carte_taches{border-radius:18px;padding:1rem 1.4rem}
.st-key-carte_evolution,.st-key-carte_repartition{height:276px}
.st-key-carte_rdv,.st-key-carte_taches{height:210px}
.db-hero{position:relative;height:120px;margin-top:.2rem;background:#fff;border-radius:18px;overflow:hidden;display:flex;align-items:center;padding-left:2rem}
.db-hero img{position:absolute;right:0;top:0;width:66%;height:100%;object-fit:cover;object-position:right;-webkit-mask-image:linear-gradient(90deg,transparent,#000 20%);mask-image:linear-gradient(90deg,transparent,#000 20%)}
.db-hero div{position:relative;border-left:6px solid #067a35;padding-left:1.5rem}
.db-hero b{display:block;font-size:2.2rem;line-height:1.15;color:#0b1446}
.db-hero span{color:#56617a;font-size:1.05rem}
.db-kpis{display:grid;grid-template-columns:repeat(4,1fr);gap:1.2rem}
.db-kpi{display:flex;align-items:center;gap:1.5rem;background:#fff;border-radius:18px;height:98px;padding:0 1.8rem;box-shadow:0 6px 24px rgba(16,40,80,.06)}
.db-kpi i{width:66px;height:66px;border-radius:50%;background:#e3f8eb;display:flex;align-items:center;justify-content:center;flex:none}
.db-kpi b{display:block;font-size:2rem;line-height:1.1;color:#0b1446}
.db-kpi span{color:#1c2756;font-size:1.05rem}
.db-t{display:flex;align-items:center;gap:.7rem;font-weight:800;font-size:1.3rem;color:#0b1446}
.db-rep{display:flex;align-items:center;gap:2.5rem;padding-top:.6rem}
.db-donut{position:relative;width:190px;height:190px;border-radius:50%;flex:none}
.db-donut div{position:absolute;inset:30px;border-radius:50%;background:#fff;display:flex;flex-direction:column;align-items:center;justify-content:center;color:#0b1446}
.db-donut b{font-size:1.55rem}
.db-leg{flex:1}.db-leg p{display:flex;align-items:center;gap:1rem;margin:.55rem 0;color:#0b1446}
.db-leg i{width:21px;height:21px;border-radius:6px;flex:none}.db-leg b{margin-left:auto}
.db-rdv{display:grid;grid-template-columns:110px 1.5fr 1.2fr 120px;align-items:center;min-height:62px;border-top:1px solid #e8edf3;color:#0b1446}
.db-h{justify-self:start;background:#e3f8eb;border-radius:12px;padding:.35rem 1.1rem;font-weight:800;text-align:center;line-height:1.2}
.db-h small{display:block;font-weight:600}
.db-rdv em{font-style:normal;color:#56617a}
.db-s{justify-self:center;border-radius:12px;padding:.35rem .9rem;font-weight:700}
.db-tache{display:flex;align-items:center;gap:1.4rem;height:44px;color:#0b1446}
.db-box{width:28px;height:28px;border-radius:6px;border:2px solid #c3cbe0;display:flex;align-items:center;justify-content:center;flex:none;color:#fff;font-weight:900}
.db-tache span{flex:1}
.db-tache .db-n{background:#eef0f7;border-radius:999px;padding:.2rem 0;width:86px;text-align:center;font-weight:700}
.db-tache.ok .db-box{background:#0a8f43;border-color:#0a8f43}
.db-tache.ok span{text-decoration:line-through;color:#7a84a3}
.db-tache.ok .db-n{background:#e3f8eb;color:#046a2f}
[class*="st-key-clic_"]{position:relative;gap:0!important}
[class*="st-key-clic_"] .stElementContainer:has(button){position:absolute;inset:0;z-index:2;opacity:0;height:100%}
[class*="st-key-clic_"] .stButton,[class*="st-key-clic_"] .stButton div,[class*="st-key-clic_"] button{width:100%;height:100%}
[class*="st-key-clic_"]:hover{background:#f1faf5;border-radius:14px}
[class*="st-key-clic_"]:hover .db-kpi{box-shadow:0 8px 28px rgba(6,122,53,.2)}
[class*="st-key-clic_"]:focus-within{outline:2px solid #067a35;border-radius:14px}
</style>"""

DESSINS = {
    "patients": ui.ICONES["patients"],
    "medecins": ui.ICONES["medecins"],
    "agenda": '<rect x="3" y="5" width="18" height="16" rx="3"/><path d="M3 10h18M8 3v4M16 3v4"/>',
    "dossier": '<rect x="5" y="4" width="14" height="17" rx="2"/><path d="M9 4V3h6v1M9 10h6M9 14h6"/>',
    "taches": '<rect x="5" y="4" width="14" height="17" rx="2"/><path d="M9 4V3h6v1M8 10l1.500 1.500L12 9M8 16l1.500 1.500L12 15M14 11h2M14 17h2"/>',
}


def _ic(nom, taille=32):
    return ui.image_svg(f'<g fill="none" stroke="#067a35" stroke-width="1.9" stroke-linecap="round" '
                        f'stroke-linejoin="round">{DESSINS[nom]}</g>', "0 0 24 24", taille, taille)


def _cliquable(cle, html, aide):
    """Bloc HTML entierement cliquable : un bouton transparent le recouvre."""
    with st.container(key=f"clic_{cle}"):
        st.html(html)
        return st.button(aide, key=f"btn_{cle}")


def _agir(action, rdv_id, texte):
    try:
        action(rdv_id)
    except ErreurMetier as err:
        st.error(str(err))
        return
    st.cache_data.clear()
    ui.message(texte)
    st.rerun()


@st.dialog("Rendez-vous")
def _fiche(c, r):
    st.markdown(f"**{r['patient']['nom']}** avec **{r['medecin']['nom']}**")
    st.write(f"{r['medecin']['specialite']}, le {r['date']:%d/%m/%Y} à {r['heure']}")
    st.write(f"Statut : {ui.STATUTS[r['statut']][0]}")
    st.caption("Le patient et le médecin seront notifiés (site, email, SMS).")
    if r["statut"] == "EN_ATTENTE" and st.button("Confirmer", type="primary", width="stretch"):
        _agir(c.confirmer_rdv, r["_id"], "Rendez-vous confirmé")
    sur = st.checkbox("Je veux annuler ce rendez-vous")
    if st.button("Annuler le rendez-vous", disabled=not sur, width="stretch"):
        _agir(c.annuler_rdv, r["_id"], "Rendez-vous annulé")


@st.dialog("Demandes de rendez-vous", width="large")
def _demandes(c):
    liste = list(c.base.rendez_vous.find({"statut": "EN_ATTENTE", "date": {"$gte": jour(date.today())}})
                 .sort([("date", 1), ("heure", 1)]).limit(8))
    if not liste:
        st.info("Aucune demande en attente.")
    for r in liste:
        x, y, z = st.columns([4, 1.2, 1.2], vertical_alignment="center")
        x.write(f"{r['date']:%d/%m} à {r['heure']} : {r['patient']['nom']} avec {r['medecin']['nom']}")
        if y.button("Confirmer", key=f"ok_{r['_id']}", type="primary"):
            _agir(c.confirmer_rdv, r["_id"], "Rendez-vous confirmé")
        if z.button("Refuser", key=f"non_{r['_id']}"):
            _agir(c.annuler_rdv, r["_id"], "Demande refusée")


def _courbe(libelles, valeurs):
    """Courbe lissee en SVG."""
    brut = max(valeurs) / 5
    base = 10 ** (len(str(max(int(brut), 1))) - 1)
    pas = next(k * base for k in (1, 2, 5, 10) if k * base >= brut)
    haut = pas * 5
    x = [125 + i * 635 / max(len(valeurs) - 1, 1) for i in range(len(valeurs))]
    y = [170 - 155 * v / haut for v in valeurs]
    g = '<g font-family="Segoe UI,Arial" font-size="14" fill="#1c2756">'
    for i in range(6):
        h = 170 - 31 * i
        g += f'<path d="M85 {h}H775" stroke="#e8edf3"/><text x="70" y="{h + 5}" text-anchor="end">{ui.nombre(pas * i)}</text>'
    ligne = f"M{x[0]:.0f} {y[0]:.0f}"
    for i in range(1, len(x)):
        m = (x[i - 1] + x[i]) / 2
        ligne += f" C{m:.0f} {y[i - 1]:.0f} {m:.0f} {y[i]:.0f} {x[i]:.0f} {y[i]:.0f}"
    g += ('<defs><linearGradient id="d" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#b9efd0"/>'
          '<stop offset="1" stop-color="#ffffff"/></linearGradient></defs>'
          f'<path d="{ligne} L{x[-1]:.0f} 170 L{x[0]:.0f} 170Z" fill="url(#d)"/>'
          f'<path d="{ligne}" fill="none" stroke="#067a35" stroke-width="4"/>')
    for a, b, texte in zip(x, y, libelles):
        g += (f'<circle cx="{a:.0f}" cy="{b:.0f}" r="7" fill="#fff" stroke="#067a35" stroke-width="4"/>'
              f'<text x="{a:.0f}" y="198" text-anchor="middle">{texte}</text>')
    st.html(ui.image_svg(g + "</g>", "0 0 790 204", "100%", 200))


def _evolution(c):
    x, y = st.columns([3.6, 1.2], vertical_alignment="center")
    x.html('<div class="db-t">Évolution des rendez-vous</div>')
    mensuel = y.container(key="p_periode").selectbox("Période", ["Mensuel", "Hebdomadaire"],
                                                     label_visibility="collapsed") == "Mensuel"
    auj = pd.Timestamp(date.today())
    debut = ((auj.replace(day=1) - pd.DateOffset(months=5)) if mensuel
             else auj - pd.Timedelta(days=auj.weekday() + 35)).date()
    jours = c.rdv_par_jour(debut)
    if not jours:
        st.info("Aucun rendez-vous sur la période.")
        return
    d = pd.DataFrame(jours)
    d["p"] = d["_id"].dt.to_period("M" if mensuel else "W")
    d = d.groupby("p", as_index=False)["nombre"].sum()
    _courbe([MOIS[p.month - 1] if mensuel else p.start_time.strftime("%d/%m") for p in d["p"]],
            [int(n) for n in d["nombre"]])


def _repartition(specs, total):
    with st.container(horizontal=True, horizontal_alignment="distribute", vertical_alignment="center"):
        st.html('<div class="db-t">Répartition par spécialité</div>', width="stretch")
        if st.button("Détails", key="voir_rapports", type="tertiary"):
            ui.aller("Rapports")
    if not total:
        st.info("Aucun rendez-vous.")
        return
    parts = [(x["_id"], x["nombre"]) for x in specs[:4]]
    if len(specs) > 4:
        parts.append(("Autres", sum(x["nombre"] for x in specs[4:])))
    arcs, legende, cumul = [], [], 0
    for (nom, n), coul in zip(parts, VERTS):
        arcs.append(f"{coul} {100 * cumul / total:.2f}% {100 * (cumul + n) / total:.2f}%")
        cumul += n
        legende.append(f'<p><i style="background:{coul}"></i>{e(nom)}<b>{100 * n / total:.0f}%</b></p>')
    st.html(f'<div class="db-rep"><div class="db-donut" style="background:conic-gradient({",".join(arcs)})">'
            f'<div><b>{ui.nombre(total)}</b>RDV</div></div><div class="db-leg">{"".join(legende)}</div></div>')


def _prochains(c):
    with st.container(horizontal=True, horizontal_alignment="distribute", vertical_alignment="center"):
        st.html(f'<div class="db-t">{_ic("agenda")}Prochains rendez-vous</div>', width="stretch")
        if st.button("Voir tout", key="voir_rdv", type="tertiary", icon=":material/arrow_forward:"):
            ui.aller("Rendez-vous")
    liste = c.prochains_rdv(2)
    for r in liste:
        texte, couleur = ui.STATUTS[r["statut"]]
        jour = "" if r["date"].date() == date.today() else f'<small>{r["date"]:%d/%m}</small>'
        ligne = (f'<div class="db-rdv"><div class="db-h">{r["heure"]}{jour}</div><b>{e(r["patient"]["nom"])}</b>'
                   f'<em>{e(r["medecin"]["specialite"])}</em><span class="db-s {couleur}">{texte}</span></div>')
        if _cliquable(f"rdv_{r['_id']}", ligne, f"Ouvrir le rendez-vous de {r['patient']['nom']}"):
            _fiche(c, r)
    if not liste:
        st.info("Aucun rendez-vous à venir.")


def _taches(c):
    st.html(f'<div class="db-t">{_ic("taches")}Tâches du jour</div>')
    for i, (texte, fait, total) in enumerate(c.taches_du_jour()):
        ok = total > 0 and fait == total
        html = (f'<div class="db-tache{" ok" if ok else ""}"><i class="db-box">{"✓" if ok else ""}</i>'
                f'<span>{texte}</span><b class="db-n">{fait} / {total}</b></div>')
        if _cliquable(f"tache_{i}", html, texte):
            if i == 0:
                _demandes(c)
            else:
                ui.aller("Consultations" if i == 1 else "Patients")


def page(c):
    st.html(CSS)
    st.html('<div class="db-hero"><img src="app/static/clinique.jpg" alt=""><div><b>Tableau de bord</b>'
            '<span>Vue d’ensemble de l’activité de la clinique</span></div></div>')
    t = c.totaux()
    specs = c.rdv_par_specialite()
    total = sum(x["nombre"] for x in specs)
    cartes = (("patients", t["patients"], "Patients"), ("medecins", t["medecins"], "Médecins"),
              ("agenda", total, "Rendez-vous"), ("dossier", t["consultations"], "Consultations"))
    for colonne, (icone, v, nom) in zip(st.columns(4, gap="medium"), cartes):
        with colonne:
            if _cliquable(f"kpi_{icone}", f'<div class="db-kpi"><i>{_ic(icone, 36)}</i><div><b>{ui.nombre(v)}</b>'
                          f'<span>{nom}</span></div></div>', f"Ouvrir {nom}"):
                ui.aller(nom)

    gauche, droite = st.columns([1.18, 1], gap="medium")
    with gauche, st.container(key="carte_evolution"):
        _evolution(c)
    with droite, st.container(key="carte_repartition"):
        _repartition(specs, total)

    gauche, droite = st.columns([1.1, 1], gap="medium")
    with gauche, st.container(key="carte_rdv"):
        _prochains(c)
    with droite, st.container(key="carte_taches"):
        _taches(c)
