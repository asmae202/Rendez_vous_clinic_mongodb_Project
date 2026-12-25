"""Page Parametres, et les elements communs (banniere, cartes chiffres)."""
import base64
import hmac
import os
import re
from html import escape as e

import streamlit as st

import ui
from vues.login import hacher

HERO_CSS = """<style>
.cf-hero{min-height:150px;border-radius:0;padding:0}
.cf-hero>div{border-left:6px solid #0b8a5c;padding-left:1.3rem;margin-left:.8rem}
.cf-hero .t{font-size:2.6rem}.cf-hero .s{margin-top:.1rem}
.cf-hero img{width:64%;right:0;object-fit:cover;-webkit-mask-image:linear-gradient(90deg,transparent,#000 18%);mask-image:linear-gradient(90deg,transparent,#000 18%)}
.cf-kp{display:flex;align-items:center;gap:1rem;font-size:1rem;color:#33415c}
.cf-kp i{width:62px;height:62px;border-radius:50%;background:#e1f6e9;display:flex;align-items:center;justify-content:center}
.cf-kp b{display:block;font-size:1.8rem;color:#101a33;line-height:1.1}
[class*="st-key-menu_p"] button,[class*="st-key-menu_n"] button{justify-content:flex-start;min-height:46px;border-radius:10px}
</style>"""
IC = {"cloche": '<path d="M6 16V11a6 6 0 0 1 12 0v5l2 2H4zM10 21h4"/>',
      "rdv": '<rect x="3" y="4" width="18" height="17" rx="2"/><path d="M8 2v4M16 2v4M3 10h18"/>',
      "patient": '<circle cx="12" cy="8" r="4"/><path d="M4 21a8 8 0 0 1 16 0"/>',
      "reglage": '<circle cx="12" cy="12" r="3"/><circle cx="12" cy="12" r="8" stroke-dasharray="4 2.3"/>'}


def cartes(valeurs):
    for col, (i, (ic, n, texte)) in zip(st.columns(4, gap="medium"), enumerate(valeurs)):
        image = ui.image_svg(f'<g fill="none" stroke="#08804f" stroke-width="2">{IC[ic]}</g>', "0 0 24 24", 32, 32)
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
[class*="st-key-q_"] button [data-testid="stIconMaterial"]{color:#08804f;font-size:2rem}
[class*="st-key-pa_champ"] input{border-radius:20px}
.st-key-pa_save button{background:#08804a;border-color:#08804a;border-radius:24px}.st-key-pa_reset button{border-radius:24px}
.cf-logo-p{background:#e1f6e9;border-radius:18px;height:140px;display:flex;align-items:center;justify-content:center}
.cf-logo-p img{max-width:80%;max-height:110px}
.cf-profil{display:flex;align-items:center;gap:1.4rem;padding:1.1rem;border-radius:16px;background:linear-gradient(120deg,#e9f8ef,#c4ebd2)}
.cf-profil i{width:104px;height:104px;border-radius:50%;background:#08804a;color:#fff;font:800 3rem sans-serif;display:flex;align-items:center;justify-content:center;overflow:hidden}
.cf-profil i img{width:100%;height:100%;object-fit:cover}
.cf-profil b{display:block;font-size:1.6rem;color:#101a33}.cf-profil span{color:#087a50;font-weight:600}
[class*="st-key-role_"]:not(button){border-radius:14px;padding:1rem}
.st-key-role_0{background:#eaf8ee;border:1px solid #9bdcae}.st-key-role_1{background:#eaf2fe;border:1px solid #b5cef5}
.st-key-role_2{background:#f4ecfd;border:1px solid #d6bdf2}
[class*="st-key-role_edit"]{background:none!important;border:none!important;padding:0!important}
</style>"""
SECTIONS = {"Mon compte": "person", "Paramètres généraux": "settings", "Rôles et permissions": "group",
            "Notifications": "notifications", "Sécurité": "verified_user",
            "Sauvegarde & Restauration": "database", "Historique des activités": "history"}
ENTETES = {"Mon compte": "Gérez vos informations personnelles et la sécurité de votre compte.",
           "Rôles et permissions": "Gérez les rôles des utilisateurs et définissez leurs permissions d’accès."}
ROLES = {"Admin": ("Administrateur", "crown", "Accès complet à toutes les fonctionnalités."),
         "Médecin": ("Médecin", "stethoscope", "Gestion des consultations et des rendez-vous."),
         "Secrétaire": ("Secrétaire", "person", "Gestion des patients et des rendez-vous.")}
MODULES = ["Patients", "Médecins", "Spécialités", "Rendez-vous", "Consultations", "Rapports", "Paramètres"]
# modules modifiables : role -> {module : pages de l'application concernées}
PAGES_MODULES = {"Médecin": {"Rendez-vous": ["Agenda du jour"], "Consultations": ["Dossier patient"]},
                 "Secrétaire": {"Patients": ["Patients"], "Rendez-vous": ["Planning", "Nouveau rendez-vous"]}}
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
    """Retourne les rôles personnalisés enregistrés dans MongoDB."""
    doc = _lire(base, "roles_personnalises")
    return {k: v for k, v in doc.items() if k != "_id" and isinstance(v, dict)}


def libelle_role(base, role):
    if role in ROLES:
        return ROLES[role][0]
    perso = roles_personnalises(base).get(role, {})
    return perso.get("nom", role)


def menu_autorise(base, role, pages):
    """Filtre les pages selon les permissions persistées du rôle."""
    if role == "Admin":
        return pages
    if role in PAGES_MODULES:
        document = _lire(base, "permissions")
        autorises = document.get(role, list(PAGES_MODULES[role]))
        bloquees = {p for m, liste in PAGES_MODULES[role].items() if m not in autorises for p in liste}
        return {nom: f for nom, f in pages.items() if nom not in bloquees}
    perso = roles_personnalises(base).get(role)
    if perso is None:
        return {}
    autorises = _lire(base, "permissions").get(role, perso.get("modules", []))
    return {nom: f for nom, f in pages.items() if nom in autorises}


def _mon_compte(c):
    base, moi = c.base, st.session_state.compte_id
    u = base.comptes.find_one({"_id": moi}) or {}
    nom = u.get("nom") or moi.capitalize()
    gauche, droite = st.columns(2, gap="medium")
    with gauche, st.container(key="carte_profil"):
        photo = u.get("photo")
        avatar = f'<img src="{photo}" alt="">' if photo else e(nom[:1].upper())
        st.html(f'<div class="cf-profil"><i>{avatar}</i><div><b>{e(nom)}</b><span>Administrateur</span></div></div>')
        with st.popover("Changer la photo", icon=":material/photo_camera:"):
            f = st.file_uploader("Photo (PNG ou JPG, 500 Ko max)", ["png", "jpg", "jpeg"], key="mc_photo")
            if f and st.button("Utiliser cette photo"):
                if f.size > 500_000:
                    st.error("Image trop grande.")
                else:
                    image = f"data:{f.type};base64," + base64.b64encode(f.getvalue()).decode()
                    base.comptes.update_one({"_id": moi}, {"$set": {"photo": image}})
                    st.rerun()
        with st.form("mc_infos", border=False):
            st.markdown("#### :green[:material/person:] Informations personnelles")
            n = st.text_input("Nom complet", nom, icon=":material/person:")
            mail = st.text_input("Email", u.get("email", ""), icon=":material/mail:")
            tel = st.text_input("Téléphone", u.get("telephone", ""), icon=":material/call:")
            if st.form_submit_button("Enregistrer les modifications", type="primary",
                                     icon=":material/save:", width="stretch"):
                if not n.strip() or (mail.strip() and "@" not in mail):
                    st.error("Saisissez un nom et un email valide.")
                else:
                    base.comptes.update_one({"_id": moi}, {"$set": {
                        "nom": n.strip(), "email": mail.strip(), "telephone": tel.strip()}})
                    ui.message("Informations enregistrées")
                    st.rerun()
    with droite, st.container(key="carte_mdp"), st.form("mc_mdp", border=False, clear_on_submit=True):
        st.markdown("#### :green[:material/lock:] Changer le mot de passe")
        actuel = st.text_input("Mot de passe actuel", type="password", icon=":material/key:")
        nouveau = st.text_input("Nouveau mot de passe", type="password", icon=":material/key:")
        confirme = st.text_input("Confirmer le nouveau mot de passe", type="password", icon=":material/key:")
        st.success("Le mot de passe doit contenir au moins 8 caractères, incluant une lettre majuscule, "
                   "une lettre minuscule et un chiffre.", icon=":material/info:")
        if st.form_submit_button("Mettre à jour le mot de passe", type="primary",
                                 icon=":material/verified_user:", width="stretch"):
            if "sel" not in u or not hmac.compare_digest(hacher(actuel, u["sel"]), u["hash"]):
                st.error("Le mot de passe actuel est incorrect.")
            elif not (len(nouveau) >= 8 and re.search("[A-Z]", nouveau) and re.search("[a-z]", nouveau)
                      and re.search(r"\d", nouveau)):
                st.error("Le nouveau mot de passe ne respecte pas les règles ci-dessus.")
            elif nouveau != confirme:
                st.error("Les deux nouveaux mots de passe sont différents.")
            else:
                sel = os.urandom(16)
                base.comptes.update_one({"_id": moi}, {"$set": {"sel": sel, "hash": hacher(nouveau, sel)}})
                c.journaliser(f"Mot de passe modifié : {moi}", "settings")
                st.success("Mot de passe mis à jour.")


@st.dialog("Ajouter un rôle")
def _ajouter_role(base):
    nom = st.text_input("Nom du rôle", placeholder="Ex. : Réceptionniste")
    description = st.text_area("Description", max_chars=120)
    modules = st.multiselect("Modules autorisés", MODULES, default=["Patients", "Rendez-vous"])
    if st.button("Créer le rôle", type="primary", width="stretch"):
        nom = nom.strip()
        existants = {**ROLES, **roles_personnalises(base)}
        if not nom:
            st.error("Saisissez le nom du rôle.")
        elif nom in existants:
            st.error("Ce rôle existe déjà.")
        elif len(nom) > 32:
            st.error("Le nom ne doit pas dépasser 32 caractères.")
        else:
            doc = roles_personnalises(base)
            doc[nom] = {"nom": nom, "description": description.strip() or "Rôle personnalisé.", "modules": modules}
            _ecrire(base, "roles_personnalises", doc)
            droits = _lire(base, "permissions")
            droits[nom] = modules
            _ecrire(base, "permissions", droits)
            st.session_state.pop("role_editing", None)
            st.rerun()


@st.dialog("Modifier la description du rôle")
def _modifier_role_builtin(base, role, texte):
    nouveau = st.text_area("Description", texte, max_chars=120)
    if st.button("Enregistrer", type="primary"):
        _ecrire(base, "roles", {role: nouveau.strip() or ROLES[role][2]})
        st.rerun()


@st.dialog("Modifier le rôle")
def _modifier_role(base, role, donnees):
    nom = st.text_input("Nom du rôle", donnees.get("nom", role), key="rp_nom_edit")
    description = st.text_area("Description", donnees.get("description", ""), max_chars=120, key="rp_desc_edit")
    modules = st.multiselect("Modules autorisés", MODULES, default=donnees.get("modules", []), key="rp_mod_edit")
    if st.button("Enregistrer les modifications", type="primary", width="stretch"):
        nom = nom.strip()
        doc = roles_personnalises(base)
        if not nom:
            st.error("Le nom du rôle est obligatoire.")
        elif nom != role and (nom in ROLES or nom in doc):
            st.error("Un rôle portant ce nom existe déjà.")
        else:
            droits = _lire(base, "permissions")
            if nom != role:
                doc.pop(role, None)
                droits.pop(role, None)
                base.comptes.update_many({"role": role}, {"$set": {"role": nom}})
            doc[nom] = {"nom": nom, "description": description.strip() or "Rôle personnalisé.", "modules": modules}
            droits[nom] = modules
            _ecrire(base, "roles_personnalises", doc)
            _ecrire(base, "permissions", droits)
            st.rerun()


@st.dialog("Supprimer le rôle")
def _supprimer_role(base, role):
    nb = base.comptes.count_documents({"role": role})
    st.warning(f"Le rôle « {role} » sera supprimé. Comptes associés : {nb}.")
    if nb:
        st.info("Réaffectez ou supprimez d'abord les comptes associés à ce rôle.")
    elif st.button("Confirmer la suppression", type="primary"):
        doc = roles_personnalises(base)
        doc.pop(role, None)
        droits = _lire(base, "permissions")
        droits.pop(role, None)
        _ecrire(base, "roles_personnalises", doc)
        _ecrire(base, "permissions", droits)
        st.rerun()


def _roles(c):
    """Gestion complète des rôles et de leurs permissions dans MongoDB."""
    base = c.base
    droits, textes = _lire(base, "permissions"), _lire(base, "roles")
    personnalises = roles_personnalises(base)
    st.markdown("#### :green[:material/group:] Liste des rôles")
    tous = {**ROLES, **{k: (v.get("nom", k), "person", v.get("description", "Rôle personnalisé."))
                         for k, v in personnalises.items()}}
    cols = st.columns(3, gap="medium")
    for i, (role, (titre, icone, defaut)) in enumerate(tous.items()):
        texte = textes.get(role, defaut) if role in ROLES else personnalises[role].get("description", defaut)
        nb = base.comptes.count_documents({"role": role})
        with cols[i % 3], st.container(key=f"role_{i}"):
            st.markdown(f"**:material/{icone}: {e(titre)}**  \n{e(texte)}")
            a, b, d = st.columns([2.5, 1, 1])
            a.caption(f":material/person: {nb} utilisateur(s)")
            if role in ROLES:
                if b.button("", key=f"role_edit_{i}", icon=":material/edit:", help="Modifier la description"):
                    _modifier_role_builtin(base, role, texte)
            else:
                if b.button("", key=f"role_edit_{i}", icon=":material/edit:", help="Modifier le rôle"):
                    _modifier_role(base, role, personnalises[role])
                if d.button("", key=f"role_del_{i}", icon=":material/delete:", help="Supprimer le rôle"):
                    _supprimer_role(base, role)
    a, b = st.columns([3, 1])
    a.caption("Les rôles personnalisés peuvent être attribués aux utilisateurs depuis Gestion des utilisateurs.")
    if b.button("Ajouter un rôle", icon=":material/add:", type="primary", width="stretch"):
        _ajouter_role(base)

    st.markdown("#### :green[:material/verified_user:] Permissions par rôle")
    roles_droits = ["Admin", "Médecin", "Secrétaire", *personnalises.keys()]
    largeurs = [2.0] + [1.25] * len(roles_droits)
    entetes = st.columns(largeurs)
    entetes[0].markdown("**Module**")
    for col, role in zip(entetes[1:], roles_droits):
        col.markdown(f"**{e(tous[role][0])}**")
    choix = {r: [] for r in roles_droits if r != "Admin"}
    icones_modules = {"Patients": "groups", "Médecins": "stethoscope", "Spécialités": "layers",
                      "Rendez-vous": "event", "Consultations": "clinical_notes", "Rapports": "query_stats",
                      "Paramètres": "settings"}
    for i, module in enumerate(MODULES):
        cols = st.columns(largeurs)
        cols[0].markdown(f":material/{icones_modules[module]}:  **{module}**")
        for col, role in zip(cols[1:], roles_droits):
            if role == "Admin":
                col.checkbox(f"Admin : {module}", value=True, key=f"perm_admin_{i}", disabled=True,
                             label_visibility="collapsed")
                continue
            if role in PAGES_MODULES:
                modifiable = module in PAGES_MODULES.get(role, {})
                defaut = module in PAGES_MODULES.get(role, {})
            else:
                modifiable = True
                defaut = module in personnalises[role].get("modules", [])
            actif = module in droits.get(role, list(personnalises.get(role, {}).get("modules", []))) if role in personnalises else module in droits.get(role, list(PAGES_MODULES.get(role, {})))
            coche = col.checkbox(f"{role} : {module}", value=actif if modifiable else defaut,
                                 key=f"perm_{role}_{i}", disabled=not modifiable,
                                 label_visibility="collapsed")
            if modifiable and coche:
                choix[role].append(module)
    st.caption("Les accès sont enregistrés dans MongoDB et appliqués au menu lors de la prochaine actualisation.")
    if st.button("Enregistrer les permissions", type="primary", icon=":material/save:"):
        _ecrire(base, "permissions", choix)
        for role in personnalises:
            personnalises[role]["modules"] = choix.get(role, [])
        _ecrire(base, "roles_personnalises", personnalises)
        c.journaliser("Permissions des rôles modifiées", "settings")
        ui.message("Permissions enregistrées")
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
        _ecrire(base, "horaires", {"jours": jours, "debut": debut, "fin": fin})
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
                if f.size > 500_000:
                    st.error("Image trop grande.")
                else:
                    _ecrire(base, "clinique", {"logo": f"data:{f.type};base64," + base64.b64encode(f.getvalue()).decode()})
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
            _ecrire(base, "clinique", {"nom": nom.strip(), "telephone": tel.strip(), "adresse": adresse.strip(),
                                       "email": email.strip()})
            _ecrire(base, "canaux", options)
            ui.message("Paramètres enregistrés")
            st.rerun()


def page(c):
    base = c.base
    st.html(HERO_CSS)
    st.html(CSS)
    actuel = st.session_state.get("psec", "Mon compte")
    g, d = st.columns([1, 3.6], gap="medium")
    with g, st.container(key="carte_pmenu"):
        ui.titre("Paramètres")
        choix = menu("psec", SECTIONS, "Mon compte")
    with d:
        ui.hero(actuel if actuel in SECTIONS else "Mon compte",
                ENTETES.get(actuel, "Configuration et gestion de la plateforme"), "clinique")
        if choix == "Mon compte":
            _mon_compte(c)
            return
    with d, st.container(key="carte_pcontenu"):
        if choix == "Paramètres généraux":
            st.caption("Informations de la clinique et configuration de base")
            _generaux(c)
        elif choix == "Rôles et permissions":
            if st.session_state.get("role") != "Admin":
                st.error("Seul un administrateur peut gérer les rôles et les permissions.")
            else:
                _roles(c)
        elif choix == "Notifications":
            options = _options(base)
            texte = st.text_area("Rappel envoyé au patient ({date}, {heure}, {medecin})",
                                 _lire(base, "modeles").get("rappel", MODELE), max_chars=160)
            if st.button("Enregistrer", type="primary"):
                _ecrire(base, "canaux", options)
                _ecrire(base, "modeles", {"rappel": texte.strip() or MODELE})
                ui.message("Paramètres enregistrés")
                st.rerun()
        elif choix == "Sécurité":
            st.write("Les comptes des utilisateurs se gèrent dans la page Utilisateurs.")
            if st.button("Ouvrir Utilisateurs"):
                ui.aller("Utilisateurs")
        elif choix == "Sauvegarde & Restauration":
            uri = "mongodb://localhost:27018,localhost:27019,localhost:27020/?replicaSet=rsClinique"
            st.caption("Sauvegarder")
            st.code(f'mongodump --uri "{uri}" --db clinique_m115 --out sauvegarde')
            st.caption("Restaurer (remplace les données actuelles)")
            st.code(f'mongorestore --uri "{uri}" --drop sauvegarde')
        elif choix == "Historique des activités":
            ui.tableau(["Date", "Activité"], [[f"{a['date']:%d/%m/%Y %H:%M}", e(a["texte"])]
                                              for a in c.activites(50)])
