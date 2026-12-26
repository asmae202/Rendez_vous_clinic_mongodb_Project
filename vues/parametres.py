"""Page Parametres, et les elements communs (banniere, cartes chiffres)."""
import base64
import hmac
import os
import re
from html import escape as e
from io import BytesIO

import streamlit as st
from PIL import Image

import audit
import permissions
import ui
from vues import historique, notif_prefs, roles, sauvegarde, securite
from vues.login import hacher

HERO_CSS = """<style>
.cf-hero{min-height:150px;border-radius:0;padding:0}
.cf-hero>div{border-left:6px solid #008F3D;padding-left:1.3rem;margin-left:.8rem}
.cf-hero .t{font-size:2.6rem}.cf-hero .s{margin-top:.1rem}
.cf-hero img{width:64%;right:0;object-fit:cover;-webkit-mask-image:linear-gradient(90deg,transparent,#000 18%);mask-image:linear-gradient(90deg,transparent,#000 18%)}
.cf-kp{display:flex;align-items:center;gap:1rem;font-size:1rem;color:#33415c}
.cf-kp i{width:62px;height:62px;border-radius:50%;background:#e1f6e9;display:flex;align-items:center;justify-content:center}
.cf-kp b{display:block;font-size:1.8rem;color:#101a33;line-height:1.1}
</style>"""
IC = {"cloche": '<path d="M6 16V11a6 6 0 0 1 12 0v5l2 2H4zM10 21h4"/>',
      "rdv": '<rect x="3" y="4" width="18" height="17" rx="2"/><path d="M8 2v4M16 2v4M3 10h18"/>',
      "patient": '<circle cx="12" cy="8" r="4"/><path d="M4 21a8 8 0 0 1 16 0"/>',
      "reglage": '<circle cx="12" cy="12" r="3"/><circle cx="12" cy="12" r="8" stroke-dasharray="4 2.3"/>'}


def cartes(valeurs):
    for col, (i, (ic, n, texte)) in zip(st.columns(4, gap="medium"), enumerate(valeurs)):
        image = ui.image_svg(f'<g fill="none" stroke="#008F3D" stroke-width="2">{IC[ic]}</g>', "0 0 24 24", 32, 32)
        with col, st.container(key=f"carte_p{i}"):
            st.html(f'<div class="cf-kp"><i>{image}</i><div><b>{n}</b>{texte}</div></div>')


def menu(prefixe, choix, defaut):
    """Menu vertical : retourne l'entree choisie."""
    actuel = st.session_state.setdefault(prefixe, defaut)
    if actuel not in choix:
        actuel = st.session_state[prefixe] = defaut
    for nom, icone in choix.items():
        if st.button(nom, key=f"menu_{prefixe}_{nom}", icon=f":material/{icone}:", width="stretch",
                     type="primary" if nom == actuel else "tertiary"):
            st.session_state[prefixe] = nom
            st.rerun()
    return actuel


CSS = """<style>
[class*="st-key-q_"] button{justify-content:flex-start;text-align:left;border-radius:14px;min-height:68px;line-height:1.3}
[class*="st-key-q_"] button [data-testid="stIconMaterial"]{color:#008F3D;font-size:2rem}
[class*="st-key-pa_champ"] input{border-radius:20px}
.st-key-pa_save button{background:#008F3D;border-color:#008F3D;border-radius:24px}.st-key-pa_reset button{border-radius:24px}
.cf-logo-p{background:#e1f6e9;border-radius:18px;height:140px;display:flex;align-items:center;justify-content:center}
.cf-logo-p img{max-width:80%;max-height:110px}
.cf-profil{display:flex;align-items:center;gap:1.4rem;padding:1.1rem;border-radius:16px;background:linear-gradient(120deg,#e9f8ef,#c4ebd2)}
.cf-profil i{width:104px;height:104px;border-radius:50%;background:#008F3D;color:#fff;font:800 3rem sans-serif;display:flex;align-items:center;justify-content:center;overflow:hidden}
.cf-profil i img{width:100%;height:100%;object-fit:cover}
.cf-profil b{display:block;font-size:1.6rem;color:#101a33}.cf-profil span{color:#008F3D;font-weight:600}
[class*="st-key-role_"]:not(button){border-radius:14px;padding:1rem}
.st-key-role_0{background:#eaf8ee;border:1px solid #9bdcae}.st-key-role_1{background:#eaf2fe;border:1px solid #b5cef5}
.st-key-role_2{background:#f4ecfd;border:1px solid #d6bdf2}
[class*="st-key-role_edit"]{background:none!important;border:none!important;padding:0!important}
.cf-feuille{display:none}
.cf-titre{border-left:6px solid #008F3D;padding-left:1.2rem}.cf-titre b{display:block;font-size:2.2rem;color:#101a33;line-height:1.2}.cf-titre span{color:#56617a}
.cf-photo{width:150px;height:150px;border-radius:50%;background:#c4f2cc;color:#008F3D;font:800 4rem sans-serif;display:flex;align-items:center;justify-content:center;margin:0 auto;overflow:hidden}
.cf-photo img{width:100%;height:100%;object-fit:cover}
.st-key-mc_changer button{background:#d9fbe0;border:none;color:#008F3D}
.cf-info{display:grid;grid-template-columns:1fr 1.4fr;overflow-wrap:anywhere;color:#101a33;padding:.35rem 0}.cf-info em{font-style:normal;font-weight:700;background:#d3f8d9;border-radius:10px;padding:.2rem .8rem}
.cf-sous{border-left:5px solid #008F3D;padding-left:.8rem;font-weight:800;font-size:1.3rem;color:#101a33}
.st-key-carte_mdp button[kind="primaryFormSubmit"]{background:#008F3D;border:none;border-radius:12px;min-height:46px}
.stApp,[data-testid="stAppViewContainer"],[data-testid="stMain"]{background:#F4F7FB!important}
[class*="st-key-carte_"]{box-shadow:none!important;border:1px solid #e6ebf2!important;border-radius:12px!important;background:#fff!important}
.cf-titre b{font-size:30px!important}.cf-titre span{font-size:16px!important}
.cf-info{font-size:17px}.cf-sous{font-size:20px}
.st-key-mc_changer button p{font-size:17px!important}
.st-key-carte_mdp label p,.st-key-carte_mdp input{font-size:18px!important}
.st-key-carte_mdp button p{font-size:17px!important}
.st-key-carte_mdp [data-testid="stTextInput"] input{background:#f5f7fc}
</style>"""
SECTIONS = {"Mon compte": "person", "Paramètres généraux": "settings", "Rôles et permissions": "group",
            "Notifications": "notifications", "Sécurité": "verified_user",
            "Sauvegarde & Restauration": "database", "Historique des activités": "history"}
ENTETES = {"Historique des activités": "Consultez les actions effectuées sur la plateforme.",
           "Sauvegarde & Restauration": "Protégez vos données et restaurez-les en cas de besoin.",
           "Notifications": "Gérez vos préférences de notification.",
           "Sécurité": "Gérez l’accès et la sécurité de votre compte.",
           "Mon compte": "Gérez vos informations personnelles",
           "Rôles et permissions": "Gérez les rôles et contrôlez les accès aux fonctionnalités de la clinique."}
ROLES = {"Admin": ("Administrateur", "crown", "Accès complet à toutes les fonctionnalités."),
         "Médecin": ("Médecin", "stethoscope", "Gestion des consultations et des rendez-vous."),
         "Secrétaire": ("Secrétaire", "person", "Gestion des patients et des rendez-vous.")}
MODULES = ["Patients", "Médecins", "Spécialités", "Rendez-vous", "Consultations", "Rapports", "Paramètres"]
OPTIONS = [("actives", "notifications", "Activer les notifications", "Recevoir des alertes et rappels"),
           ("email", "mail", "Notifications par email", "Envoyer des notifications par courrier électronique"),
           ("rappels", "event_available", "Rappels automatiques", "Envoyer des rappels de rendez-vous"),
           ("sms", "sms", "Notifications par SMS", "Envoyer des rappels par SMS (téléphone)")]
MODELE = "CliniqueFlow : rappel, rendez-vous demain {date} a {heure} avec {medecin}."
JOURS = ["Lundi", "Mardi", "Mercredi", "Jeudi", "Vendredi", "Samedi", "Dimanche"]


def _lire(base, cle):
    document = base.parametres.find_one({"_id": cle}) or {}
    document.pop("_id", None)  # Ne jamais renvoyer _id dans un $set MongoDB.
    return document


def _ecrire(base, cle, valeurs):
    base.parametres.update_one({"_id": cle}, {"$set": valeurs}, upsert=True)


def roles_personnalises(base):
    """Retourne les rôles personnalisés (collection roles)."""
    return {r["_id"]: {"nom": r["name"], "description": r["description"],
                       "modules": [permissions.MODULES[m] for m, d in r["permissions"].items() if d["view"]]}
            for r in base.roles.find({"systeme": False})}


def libelle_role(base, role):
    return (base.roles.find_one({"_id": role}) or {}).get("name", role)


def _type_image(octets):
    """Type MIME si les octets sont une vraie image PNG ou JPEG, sinon None."""
    try:
        with Image.open(BytesIO(octets)) as image:
            image.verify()
            return {"PNG": "image/png", "JPEG": "image/jpeg"}.get(image.format)
    except Exception:  # fichier illisible : PIL leve plusieurs types d'erreurs
        return None


def _photo_valide(photo):
    if not isinstance(photo, str) or not photo.startswith("data:image/"):
        return False
    try:
        return _type_image(base64.b64decode(photo.split(",", 1)[1], validate=True)) is not None
    except (IndexError, ValueError):
        return False


def _mon_compte(c):
    base, moi = c.base, st.session_state.compte_id
    u = base.comptes.find_one({"_id": moi}) or {}
    nom = u.get("nom") or moi.capitalize()
    role = libelle_role(base, u.get("role", "Admin"))
    mois = ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."]
    d = u.get("date_ajout")
    depuis = f"{d.day} {mois[d.month - 1]} {d.year}" if d else "Non renseigné"

    with st.container(key="carte_profil"):
        gauche, droite = st.columns([1, 2], gap="large")
        with gauche:
            photo = u.get("photo")
            avatar = f'<img src="{photo}" alt="">' if _photo_valide(photo) else e(nom[:1].upper())
            st.html(f'<div class="cf-photo">{avatar}</div>')
            with st.container(key="mc_changer", horizontal=True, horizontal_alignment="center"):
                with st.popover("Changer la photo", icon=":material/edit:"):
                    f = st.file_uploader("Photo (PNG ou JPG, 500 Ko max)", ["png", "jpg", "jpeg"], key="mc_photo")
                    if f and st.button("Utiliser cette photo"):
                        type_image = _type_image(f.getvalue())
                        if f.size > 500_000:
                            st.error("Image trop grande.")
                        elif not type_image:
                            st.error("Ce fichier n’est pas une image PNG ou JPG valide.")
                        else:
                            image = f"data:{type_image};base64," + base64.b64encode(f.getvalue()).decode()
                            base.comptes.update_one({"_id": moi}, {"$set": {"photo": image}})
                            audit.log_activity("MODIFICATION", "PARAMETRES", "Modification de la photo de profil.")
                            st.rerun()
            if photo and st.button("Supprimer la photo", key="mc_supprimer", type="tertiary", width="stretch"):
                base.comptes.update_one({"_id": moi}, {"$unset": {"photo": ""}})
                audit.log_activity("MODIFICATION", "PARAMETRES", "Suppression de la photo de profil.")
                st.rerun()
        with droite:
            for titre, valeur in (("Nom d’utilisateur", e(moi.capitalize())),
                                  ("Email", e(u.get("email") or "Non renseigné")),
                                  ("Rôle", f"<em>{e(role)}</em>"), ("Membre depuis", depuis)):
                st.html(f'<div class="cf-info"><b>{titre}</b><span>{valeur}</span></div>')

    with st.container(key="carte_mdp"), st.form("mc_form", border=False):
        st.html('<div class="cf-sous">Informations du compte</div>')
        g, dr = st.columns(2, gap="large")
        n = g.text_input("Nom complet", nom, icon=":material/person:")
        mail = g.text_input("Adresse email", u.get("email", ""), icon=":material/mail:")
        nouveau = dr.text_input("Nouveau mot de passe", type="password", icon=":material/lock:")
        confirme = dr.text_input("Confirmer le mot de passe", type="password", icon=":material/lock:")
        actuel = dr.text_input("Mot de passe actuel (pour changer le mot de passe)", type="password",
                               icon=":material/key:")
        with st.container(horizontal=True, horizontal_alignment="right"):
            envoi = st.form_submit_button("Enregistrer les modifications", type="primary", icon=":material/save:")
        if envoi:
            champs = {"nom": n.strip(), "email": mail.strip()}
            erreur = None
            if not n.strip() or (mail.strip() and "@" not in mail):
                erreur = "Saisissez un nom et un email valide."
            elif nouveau or confirme:
                if "sel" not in u or not hmac.compare_digest(hacher(actuel, u["sel"]), u["hash"]):
                    erreur = "Le mot de passe actuel est incorrect."
                elif not (len(nouveau) >= 8 and re.search("[A-Z]", nouveau) and re.search("[a-z]", nouveau)
                          and re.search(r"\d", nouveau)):
                    erreur = "Au moins 8 caractères, avec une majuscule, une minuscule et un chiffre."
                elif nouveau != confirme:
                    erreur = "Les deux nouveaux mots de passe sont différents."
                else:
                    sel = os.urandom(16)
                    champs.update(sel=sel, hash=hacher(nouveau, sel))
            texte = "Modification du mot de passe." if nouveau or confirme else "Modification de son compte."
            module = "SECURITE" if nouveau or confirme else "PARAMETRES"
            if erreur:
                audit.log_activity("MODIFICATION", module, texte, "FAILED")
                st.error(erreur)
            else:
                base.comptes.update_one({"_id": moi}, {"$set": champs})
                audit.log_activity("MODIFICATION", module, texte)
                c.journaliser(f"Compte modifié : {moi}", "settings")
                ui.message("Modifications enregistrées")
                st.rerun()


def _options(base):
    canaux = _lire(base, "canaux")
    valeurs, cols = {}, st.columns(2, gap="medium")
    for i, (cle, icone, titre, texte) in enumerate(OPTIONS):
        valeurs[cle] = cols[i % 2].toggle(f":green[:material/{icone}:] **{titre}**  \n{texte}",
                                          canaux.get(cle, True), key=f"pa_{cle}")
    return valeurs


def _reinitialiser():
    for k in [k for k in st.session_state if k.startswith("pa_")]:
        del st.session_state[k]


@st.dialog("Horaires de la clinique")
def _horaires(base):
    v = _lire(base, "horaires")
    jours = st.multiselect("Jours d’ouverture", JOURS, v.get("jours", JOURS[:6]))
    a, b = st.columns(2)
    debut = a.text_input("Ouverture", v.get("debut", "08:00"))
    fin = b.text_input("Fermeture", v.get("fin", "18:00"))
    if st.button("Enregistrer", type="primary"):
        permissions.exiger(base, "parametres", "edit")
        _ecrire(base, "horaires", {"jours": jours, "debut": debut, "fin": fin})
        audit.log_activity("MODIFICATION", "PARAMETRES", "Modification des horaires de la clinique.")
        ui.message("Horaires enregistrés")
        st.rerun()


def _generaux(c):
    base, v = c.base, _lire(c.base, "clinique")
    logo, a, b = st.columns([1, 2.6, 2.6], gap="medium")
    with logo:
        st.html('<div class="cf-logo-p">' + (f'<img src="{v["logo"]}">' if v.get("logo") else ui.LOGO) + "</div>")
        with st.popover("Changer", icon=":material/photo_camera:", width="stretch"):
            f = st.file_uploader("Logo (PNG ou JPG, 500 Ko max)", ["png", "jpg", "jpeg"])
            if f and st.button("Utiliser ce logo"):
                permissions.exiger(base, "parametres", "edit")
                if f.size > 500_000:
                    st.error("Image trop grande.")
                else:
                    _ecrire(base, "clinique", {"logo": f"data:{f.type};base64," + base64.b64encode(f.getvalue()).decode()})
                    audit.log_activity("MODIFICATION", "PARAMETRES", "Modification du logo.")
                    st.rerun()
    nom = a.text_input("Nom de la clinique *", v.get("nom", "CliniqueFlow"), key="pa_champ_nom")
    adresse = a.text_input("Adresse", v.get("adresse", ""), key="pa_champ_adr", icon=":material/location_on:")
    tel = b.text_input("Téléphone *", v.get("telephone", ""), key="pa_champ_tel", icon=":material/call:")
    email = b.text_input("Email *", v.get("email", ""), key="pa_champ_mail", icon=":material/mail:")
    st.markdown("**Configuration rapide**")
    cartes_q = [("Horaires de la clinique", "Définir les jours et heures", "event_available", None),
                ("Spécialités", "Gérer les spécialités", "stethoscope", "Médecins"),
                ("Rendez-vous", "Paramètres et rappels", "calendar_month", "Rendez-vous"),
                ("Utilisateurs", "Rôles et permissions", "group", "Utilisateurs")]
    for i, (col, (titre, texte, icone, cible)) in enumerate(zip(st.columns(4), cartes_q)):
        if col.button(f"**{titre}**  \n{texte}", key=f"q_{i}", icon=f":material/{icone}:", width="stretch"):
            if cible:
                ui.aller(cible)
            else:
                _horaires(base)
    st.markdown("**Options générales**")
    options = _options(base)
    _, r, s = st.columns([2.6, 1.2, 1.8])
    r.button("Réinitialiser", key="pa_reset", icon=":material/refresh:", on_click=_reinitialiser, width="stretch")
    if s.button("Enregistrer les modifications", key="pa_save", type="primary", icon=":material/save:", width="stretch"):
        if not (nom.strip() and tel.strip() and "@" in email):
            st.error("Remplissez le nom, le téléphone et un email valide.")
        else:
            permissions.exiger(base, "parametres", "edit")
            _ecrire(base, "clinique", {"nom": nom.strip(), "telephone": tel.strip(), "adresse": adresse.strip(),
                                       "email": email.strip()})
            _ecrire(base, "canaux", options)
            audit.log_activity("MODIFICATION", "PARAMETRES", "Modification des paramètres généraux.")
            ui.message("Paramètres enregistrés")
            st.rerun()


def page(c):
    base = c.base
    st.html(HERO_CSS)
    st.html(CSS)
    st.html(ui.FOND_SIMPLE)
    actuel = st.session_state.get("psec", "Mon compte")
    if actuel == "Historique des activités":      # page en pleine largeur, sans menu lateral
        if st.button("Paramètres", key="hi_retour", type="tertiary", icon=":material/arrow_back:"):
            st.session_state.psec = "Mon compte"
            st.rerun()
        historique.section(c)
        return
    g, d = st.columns([1, 3.6], gap="medium")
    with g, st.container(key="carte_pmenu"):
        ui.titre("Paramètres")
        choix = menu("psec", SECTIONS, "Mon compte")
    with d:
        connu = actuel in SECTIONS
        st.html(f'<div class="cf-titre"><b>{actuel if connu else "Mon compte"}</b>'
                f'<span>{ENTETES.get(actuel, "Configuration et gestion de la plateforme")}</span></div>')
        if choix == "Notifications":
            def rappels():
                options = _options(base)
                texte = st.text_area("Rappel envoyé au patient ({date}, {heure}, {medecin})",
                                     _lire(base, "modeles").get("rappel", MODELE), max_chars=160)
                if st.button("Enregistrer les rappels"):
                    permissions.exiger(base, "parametres", "edit")
                    _ecrire(base, "canaux", options)
                    _ecrire(base, "modeles", {"rappel": texte.strip() or MODELE})
                    audit.log_activity("MODIFICATION", "PARAMETRES", "Modification des rappels aux patients.")
                    ui.message("Paramètres enregistrés")
                    st.rerun()
            notif_prefs.page(c, rappels)
            return
        if choix == "Sécurité":
            securite.page(c)
            return
        if choix == "Mon compte":
            _mon_compte(c)
            return
        if choix == "Rôles et permissions":
            if st.session_state.get("role") != "Admin":
                st.error("Seul un administrateur peut gérer les rôles et les permissions.")
            else:
                roles.section(c)
            return
        if choix == "Sauvegarde & Restauration":
            sauvegarde.section(c)
            return
    with d, st.container(key="carte_pcontenu"):
        if choix == "Paramètres généraux":
            st.caption("Informations de la clinique et configuration de base")
            _generaux(c)
