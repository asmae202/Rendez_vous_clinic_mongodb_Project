"""Preferences de notification du compte connecte et cloche du header."""
import streamlit as st

import audit
import ui
from sms import EVENEMENTS, expedier_email, expedier_sms, preferences

TEXTES = {
    "rdv_nouveau": ("Nouveaux rendez-vous", "Lorsqu’un rendez-vous est créé."),
    "rdv_annule": ("Annulations de rendez-vous", "Lorsqu’un rendez-vous est annulé."),
    "patient_nouveau": ("Nouveaux patients", "Lorsqu’un patient est ajouté."),
    "demande": ("Demandes en attente", "Lorsqu’une demande nécessite une validation."),
    "email": ("Email", "Recevoir les notifications par email."),
    "sms": ("SMS", "Recevoir les notifications par SMS."),
    "app": ("Dans l’application", "Recevoir les notifications directement dans CliniqueFlow.")}
CSS = """<style>
[class*="st-key-np_carte_"]{background:#fff;border:1px solid #e6ebf2;border-radius:18px;box-shadow:0 4px 16px rgba(16,40,80,.05);min-height:480px;overflow:hidden;gap:0}
.np-t{font-size:25px;font-weight:800;color:#0b1446;background:#fafbfd;padding:1.4rem 2rem}
[class*="st-key-np_ligne_"]{margin:0 2rem;width:calc(100% - 4rem)!important;border-bottom:1px solid #e6ebf2;padding:1rem 0}
.np-l{color:#56617a;font-size:17px}.np-l b{display:block;color:#0b1446;font-size:20px}
[class*="st-key-np_ligne_"] [data-testid="stCheckbox"]{display:flex;justify-content:flex-end;zoom:1.6}
.st-key-np_save button{background:#008F3D;border:none;border-radius:14px;min-height:60px;padding:0 3.5rem}
.st-key-np_save button p{font-size:19px;font-weight:700}
</style>"""


def _carte(cle, titre, valeurs):
    choix = {}
    with st.container(key=f"np_carte_{cle}"):
        st.html(f'<div class="np-t">{titre}</div>')
        for nom, actif in valeurs.items():
            with st.container(key=f"np_ligne_{nom}"):
                g, d = st.columns([5, 1], vertical_alignment="center")
                libelle, texte = TEXTES[nom]
                g.html(f'<div class="np-l"><b>{libelle}</b>{texte}</div>')
                choix[nom] = d.toggle(libelle, actif, key=f"tg_{nom}", label_visibility="collapsed")
    return choix


def page(c, rappels):
    base, moi = c.base, st.session_state.compte_id
    st.html(CSS)
    evenements, canaux = preferences(base, moi)
    g, d = st.columns(2, gap="medium")
    with g:
        evenements = _carte("evenements", "Notifications à recevoir", evenements)
    with d:
        canaux = _carte("canaux", "Canaux de notification", canaux)
    with st.container(horizontal=True, horizontal_alignment="right"):
        if st.button("Enregistrer les préférences", key="np_save", type="primary"):
            base.preferences_notif.update_one({"_id": moi}, {"$set": {"evenements": evenements, "canaux": canaux}},
                                              upsert=True)
            audit.log_activity("MODIFICATION", "PARAMETRES", "Modification des préférences de notification.")
            ui.message("Préférences enregistrées")
            st.rerun()
    with st.popover("Plus d’options", type="tertiary"):
        u = base.comptes.find_one({"_id": moi}) or {}
        coord, envois, patients = st.tabs(["Mes coordonnées", "Derniers envois", "Rappels patients"])
        with coord:
            mail = st.text_input("Email", u.get("email", ""))
            tel = st.text_input("Téléphone (+212 6…)", u.get("telephone", ""))
            if st.button("Enregistrer mes coordonnées"):
                base.comptes.update_one({"_id": moi}, {"$set": {"email": mail.strip(), "telephone": tel.strip()}})
                audit.log_activity("MODIFICATION", "PARAMETRES", "Modification de ses coordonnées.")
                ui.message("Coordonnées enregistrées")
                st.rerun()
            if st.button("Envoyer un test"):
                for nom, (statut, erreur) in (
                        ("Email", expedier_email(u.get("email"), "Ceci est un test CliniqueFlow.")),
                        ("SMS", expedier_sms(u.get("telephone"), "CliniqueFlow : message de test."))):
                    if statut == "ENVOYE":
                        st.success(f"{nom} : accepté par le fournisseur.")
                    else:
                        st.error(f"{nom} : {erreur}")
        with envois:
            lignes = list(base.notifications.find({"compte_id": moi, "type": {"$exists": True}}).sort("date", -1).limit(10))
            for x in lignes:
                etats = ", ".join(f"{k} : {v}" + (f" ({x['erreurs'][k]})" if k in x.get("erreurs", {}) else "")
                                  for k, v in x.get("statuts", {}).items())
                st.text(f"{x['date']:%d/%m %H:%M}  {EVENEMENTS[x['type']]}  {etats or 'application seulement'}")
            if not lignes:
                st.caption("Aucun envoi pour le moment.")
        with patients:
            rappels()


def cloche(c):
    col, moi = c.base.notifications, st.session_state.compte_id
    filtre = {"compte_id": moi, "in_app": True}
    n = col.count_documents({**filtre, "lu": False})
    with st.popover(f":red-badge[{min(n, 99)}]" if n else "", icon=":material/notifications:"):
        liste = list(col.find(filtre).sort("date", -1).limit(10))
        for x in liste:
            st.markdown(f"**{EVENEMENTS.get(x.get('type'), 'Notification')}**" + ("" if x["lu"] else " :green[●]"))
            st.text(x["message"].partition(" : ")[2] or x["message"])
            st.caption(f"{x['date']:%d/%m/%Y %H:%M}")
            with st.container(horizontal=True, gap="small"):
                if not x["lu"] and st.button("Marquer comme lue", key=f"nlu_{x['_id']}"):
                    col.update_one({"_id": x["_id"]}, {"$set": {"lu": True}})
                    st.rerun()
                if st.button("Supprimer", key=f"nsup_{x['_id']}"):
                    # masquee plutot qu'effacee : l'historique d'envoi et l'anti-doublon restent
                    col.update_one({"_id": x["_id"]}, {"$set": {"in_app": False, "lu": True}})
                    st.rerun()
        if not liste:
            st.caption("Aucune notification.")
