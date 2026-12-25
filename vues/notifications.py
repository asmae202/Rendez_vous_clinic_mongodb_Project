"""Page Notifications : liste, canaux et envoi de SMS."""
from datetime import datetime
from html import escape as e

import streamlit as st

import ui
from sms import notifier, rappels_de_demain
from vues.parametres import HERO_CSS, cartes, menu

TYPES = {"stethoscope": ("Médecins", "stethoscope", "green"), "event": ("Rendez-vous", "calendar_month", "green"), "person_add": ("Patients", "person", "blue"),
         "sms": ("Système", "sms", "violet")}


def _type(a):
    return TYPES.get(a.get("icone"), ("Système", "settings", "gray"))


def _depuis(d):
    m = int((datetime.now() - d).total_seconds() // 60)
    return f"Il y a {m} min" if m < 60 else f"Il y a {m // 60} h" if m < 1440 else f"{d:%d/%m/%Y}"


CSS = """<style>
[class*="st-key-nl"]{border:1px solid #e3e9f2;border-radius:14px;padding:.45rem .9rem}
[class*="st-key-nlv_"]{background:#e6f8ee;border-color:#e6f8ee}
.cf-n{display:flex;gap:1rem;align-items:center;color:#56617a}.cf-n b{display:block;color:#101a33;font-size:1.05rem}
.cf-ic{width:52px;height:52px;flex:none;border-radius:50%;display:flex;align-items:center;justify-content:center}
.st-key-carte_notifs [data-testid="stButtonGroup"] button{border-radius:10px;padding:.55rem 1rem}
.st-key-carte_notifs [data-testid="stButtonGroup"] button[kind$="Active"]{background:#07794a;color:#fff}
.st-key-tout_lu button{border:1px solid #07794a;color:#07794a;border-radius:8px}
.st-key-envoyer button{background:#07794a;border-color:#07794a;border-radius:10px}
.st-key-carte_notifs [data-testid="stPopover"] button{border:none;background:transparent}
</style>"""
STYLES = {"event": ("#dcf5e5", "#08702f", '<rect x="3" y="4" width="18" height="17" rx="2"/><path d="M8 2v4M16 2v4M3 10h18"/>'),
          "person_add": ("#dff1fd", "#0a86c9", '<circle cx="12" cy="8" r="4"/><path d="M4 21a8 8 0 0 1 16 0"/>'),
          "sms": ("#ede4fd", "#6a1fd0", '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="m3 7 9 7 9-7"/>'),
          "autre": ("#eceef2", "#3b4252", '<circle cx="12" cy="12" r="3"/><circle cx="12" cy="12" r="8" stroke-dasharray="4 2.3"/>')}


def _ligne(a):
    fond, trait, dessin = STYLES.get(a.get("icone"), STYLES["autre"])
    titre, _, texte = a["texte"].partition(" : ")
    if not texte:
        titre, texte = _type(a)[0], titre
    image = ui.image_svg(f'<g fill="none" stroke="{trait}" stroke-width="2" stroke-linecap="round">{dessin}</g>', "0 0 24 24", 28, 28)
    return (f'<div class="cf-n"><div class="cf-ic" style="background:{fond}">{image}</div>'
            f'<div><b>{e(titre)}</b>{e(texte)}</div></div>')


def page(c):
    base, moi = c.base, st.session_state.compte_id
    st.html(CSS)
    st.html(HERO_CSS)
    ui.hero("Notifications", "Gestion des notifications et des alertes", "clinique")
    liste = c.activites(200)
    vu = (base.comptes.find_one({"_id": moi}) or {}).get("vu_le")
    canaux = base.parametres.find_one({"_id": "canaux"}) or {}
    nb = lambda t: sum(_type(a)[0] == t for a in liste)
    cartes([("cloche", len(liste), "Notifications"), ("rdv", nb("Rendez-vous"), "Rendez-vous"),
            ("patient", nb("Patients"), "Patients"), ("reglage", nb("Système"), "Système")])
    lateral, gauche, droite = st.columns([1.05, 2.8, 1.15], gap="small")
    with lateral, st.container(key="carte_nmenu"):
        sujet = menu("nsec", {"Toutes les notifications": "notifications", "Rendez-vous": "calendar_month",
                              "Patients": "person", "Médecins": "stethoscope", "Système": "settings"},
                     "Toutes les notifications")
    with gauche, st.container(key="carte_notifs"):
        if sujet != "Toutes les notifications":
            liste = [a for a in liste if _type(a)[0] == sujet]
        neuve = lambda a: not vu or a["date"] > vu
        n = sum(neuve(a) for a in liste)
        compte = {"Toutes": len(liste), "Non lues": n, "Lues": len(liste) - n}
        f, m = st.columns([2.4, 1.3], vertical_alignment="center")
        etat = f.segmented_control("Filtre", list(compte), default="Toutes", label_visibility="collapsed",
                                   format_func=lambda x: f"{x} ({compte[x]})") or "Toutes"
        if m.button("Tout marquer comme lu", key="tout_lu", icon=":material/check:", width="stretch"):
            c.marquer_lu(moi)
            st.rerun()
        visibles = [a for a in liste if etat == "Toutes" or neuve(a) == (etat == "Non lues")]
        for i, a in enumerate(visibles[:6]):
            with st.container(key=f"{'nlv' if neuve(a) else 'nl'}_{i}"):
                x, y, z = st.columns([6, 2, .8], vertical_alignment="center")
                x.html(_ligne(a))
                y.markdown(f"{_depuis(a['date'])} &nbsp; {':green[●]' if neuve(a) else ':gray[●]'}")
                with z.popover("⋯"):
                    if st.button("Supprimer", key=f"sup_{a['_id']}"):
                        base.activites.delete_one({"_id": a["_id"]})
                        st.rerun()
        if not visibles:
            st.info("Aucune notification.")
    with droite:
        with st.container(key="carte_canaux"):
            ui.titre("Canaux de notification")
            st.toggle(":green[:material/desktop_windows:] **Notification in-app**  \nDans la plateforme", value=True, disabled=True)
            for cle, libelle in (("email", ":green[:material/mail:] **Email**  \nEnvoyer par courrier électronique"),
                                 ("sms", ":green[:material/sms:] **SMS**  \nEnvoyer par message texte (téléphone)")):
                actif = st.toggle(libelle, value=canaux.get(cle, True))
                if actif != canaux.get(cle, True):
                    base.parametres.update_one({"_id": "canaux"}, {"$set": {cle: actif}}, upsert=True)
        with st.container(key="carte_envoi"):
            ui.titre("Envoyer une notification")
            genre = st.selectbox("Destinataire", ["Patient", "Médecin"])
            if genre == "Patient":
                q = st.text_input("Nom du patient")
                gens = c.chercher_patients(q, taille=10)[0] if q.strip() else []
            else:
                gens = c.medecins(actifs=False)
            noms_ = {p["_id"]: f"{p['nom']} · {p.get('telephone', 'sans numéro')}" for p in gens}
            qui = st.selectbox("Personne", list(noms_), format_func=noms_.get)
            p = next((x for x in gens if x["_id"] == qui), None)
            email = st.text_input("Email", value=(p or {}).get("email") or "", key=f"mail_{qui}")
            message = st.text_area("Message", max_chars=160)
            if st.button("Envoyer (Site / Email / SMS)", key="envoyer", type="primary", icon=":material/send:",
                         width="stretch", disabled=not (p and message.strip())):
                collection = base.patients if genre == "Patient" else base.medecins
                if email.strip() != (p.get("email") or ""):
                    collection.update_one({"_id": qui}, {"$set": {"email": email.strip()}})
                res = notifier(base, f"manuel-{datetime.now():%Y%m%d%H%M%S%f}", {**p, "email": email}, message.strip())
                ui.message(res or "Notifications désactivées dans les paramètres")
                st.rerun()
            if st.button("Envoyer les rappels de demain", width="stretch"):
                res = rappels_de_demain(base)
                ui.message(f"{len(res)} rappel(s) traité(s)" if res else "Aucun rappel à envoyer")
                st.rerun()


def cloche_compte(c):
    """Notifications recues sur le site par un patient ou un medecin."""
    col, moi = c.base.notifications, st.session_state.compte_id
    liste = list(col.find({"compte_id": moi}).sort("date", -1).limit(8))
    n = col.count_documents({"compte_id": moi, "lu": False})
    with st.popover(f"Notifications ({n})" if n else "Notifications", icon=":material/notifications:"):
        for x in liste:
            st.write(("🟢 " if not x.get("lu") else "") + x["message"])
            st.caption(_depuis(x["date"]))
        if not liste:
            st.caption("Aucune notification.")
        if n and st.button("Marquer comme lu", key="lu_compte"):
            col.update_many({"compte_id": moi}, {"$set": {"lu": True}})
            st.rerun()
