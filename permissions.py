"""Roles et permissions (RBAC), stockes dans la collection `roles`.

Le role est toujours relu dans `comptes` : on ne fait jamais confiance a l'interface.
Hors de l'application Streamlit (generation.py, creer_compte.py...), aucun controle.
"""
from datetime import datetime
from functools import wraps

import audit

MODULES = {"patients": "Patients", "medecins": "Médecins", "rendez_vous": "Rendez-vous",
           "consultations": "Consultations", "rapports": "Rapports", "utilisateurs": "Utilisateurs",
           "parametres": "Paramètres"}
ACTIONS = ("view", "create", "edit", "delete")
VCE = ("view", "create", "edit")
# role systeme : (nom affiche, description, droits par defaut = ce que l'application permettait deja)
SYSTEME = {
    "Admin": ("Administrateur", "Accès complet.", {m: ACTIONS for m in MODULES}),
    "Médecin": ("Médecin", "Gestion des consultations.",
                {"patients": ("view",), "rendez_vous": ("view", "edit"), "consultations": VCE}),
    "Secrétaire": ("Secrétaire", "Gestion administrative.", {"patients": VCE, "rendez_vous": VCE}),
    "Patient": ("Patient", "Accès à son espace personnel.", {"rendez_vous": VCE, "consultations": ("view",)}),
}


class ErreurMetier(Exception):
    """Erreur a afficher telle quelle a l'utilisateur."""


class AccesRefuse(ErreurMetier):
    pass


def _grille(droits):
    return {m: {a: a in droits.get(m, ()) for a in ACTIONS} for m in MODULES}


def modifiables(role):
    """Modules qu'un administrateur peut changer (evite blocage et elevation de privileges)."""
    if role == "Admin":
        return []
    if role == "Patient":
        return ["rendez_vous", "consultations"]
    return [m for m in MODULES if m != "utilisateurs"]


def initialiser(base):
    """Cree les roles manquants sans jamais ecraser ; reprend une seule fois l'ancien reglage."""
    lire = lambda cle: {k: v for k, v in (base.parametres.find_one({"_id": cle}) or {}).items() if k != "_id"}
    anciens, textes, maintenant = lire("permissions"), lire("roles"), datetime.now()

    def inserer(cle, nom, description, permissions, systeme):
        base.roles.update_one({"_id": cle}, {"$setOnInsert": {
            "name": nom, "description": description, "permissions": permissions, "systeme": systeme,
            "created_at": maintenant, "updated_at": maintenant}}, upsert=True)

    # anciens reglages : seuls ces modules etaient modifiables pour ces deux roles
    reglables = {"Médecin": ["rendez_vous", "consultations"], "Secrétaire": ["patients", "rendez_vous"]}
    for cle, (nom, description, defaut) in SYSTEME.items():
        grille = _grille(defaut)
        if cle in anciens and cle in reglables:
            for m in reglables[cle]:
                if MODULES[m] not in anciens[cle]:
                    grille[m] = dict.fromkeys(ACTIONS, False)
        inserer(cle, nom, textes.get(cle, description), grille, True)

    if not base.parametres.find_one({"_id": "rbac_migre"}):
        for cle, r in lire("roles_personnalises").items():
            modules = anciens.get(cle, r.get("modules", []))
            modules = ["Médecins" if x == "Spécialités" else x for x in modules]
            droits = {m: ACTIONS for m, libelle in MODULES.items() if libelle in modules and m != "utilisateurs"}
            inserer(cle, r.get("nom", cle), r.get("description", "Rôle personnalisé."), _grille(droits), False)
        base.parametres.update_one({"_id": "rbac_migre"}, {"$set": {"date": maintenant}}, upsert=True)


def peut(base, role, module, action="view"):
    if role == "Admin":
        return True
    if module not in modifiables(role):
        return False
    doc = base.roles.find_one({"_id": role}) or {}
    return bool(doc.get("permissions", {}).get(module, {}).get(action))


def compte_courant(base):
    """None hors application ; sinon le compte connecte relu dans MongoDB ({} si aucun)."""
    import streamlit as st
    from streamlit.runtime.scriptrunner import get_script_run_ctx
    if get_script_run_ctx() is None:
        return None
    identifiant = st.session_state.get("compte_id")
    compte = base.comptes.find_one({"_id": identifiant}) if identifiant else None
    if not compte or not compte.get("actif", True):
        return {}
    compte.setdefault("role", "Patient")
    return compte


def exiger(base, module, action="view"):
    compte = compte_courant(base)
    if compte is not None and not (compte and peut(base, compte["role"], module, action)):
        raise AccesRefuse("Accès refusé : vous n’avez pas la permission nécessaire.")


def _exiger_admin(base):
    compte = compte_courant(base)
    if compte is not None and compte.get("role") != "Admin":
        raise AccesRefuse("Seul un administrateur peut gérer les rôles et les permissions.")
    return (compte or {}).get("_id", "script")


# ---------------- gestion des roles (administrateur uniquement) ----------------
def _suivi(action, texte):
    def decorer(fonction):
        @wraps(fonction)
        def suivie(c, cible, *args):
            nom = ", ".join(cible) if isinstance(cible, dict) else cible
            try:
                resultat = fonction(c, cible, *args)
            except Exception:
                audit.log_activity(action, "ROLES", f"{texte} ({nom}).", "FAILED", nom)
                raise
            audit.log_activity(action, "ROLES", f"{texte} ({nom}).", entity_id=nom)
            return resultat
        return suivie
    return decorer


def _verifier_textes(base, nom, description, sauf=None):
    nom, description = nom.strip(), description.strip()
    if not nom or len(nom) > 32 or nom.startswith("$") or "." in nom:
        raise ErreurMetier("Nom obligatoire, 32 caractères maximum, sans « . » ni « $ » au début.")
    if len(description) > 120:
        raise ErreurMetier("Description : 120 caractères maximum.")
    for r in base.roles.find():
        if r["_id"] != sauf and nom.lower() in (r["_id"].lower(), r["name"].lower()):
            raise ErreurMetier("Un rôle portant ce nom existe déjà.")
    return nom, description or "Rôle personnalisé."


@_suivi("CREATION", "Création d’un rôle")
def creer_role(c, nom, description):
    auteur = _exiger_admin(c.base)
    nom, description = _verifier_textes(c.base, nom, description)
    maintenant = datetime.now()
    c.base.roles.insert_one({"_id": nom, "name": nom, "description": description, "permissions": _grille({}),
                             "systeme": False, "created_at": maintenant, "updated_at": maintenant})
    c.journaliser(f"Rôle créé : {nom} (par {auteur})", "manage_accounts")
    return nom


@_suivi("MODIFICATION", "Modification d’un rôle")
def modifier_role(c, cle, nom, description):
    """L'identifiant (_id) ne change jamais : les comptes restent relies au role."""
    auteur = _exiger_admin(c.base)
    r = c.base.roles.find_one({"_id": cle})
    if not r:
        raise ErreurMetier("Rôle introuvable.")
    if r["systeme"]:
        nom = r["name"]
    nom, description = _verifier_textes(c.base, nom, description, sauf=cle)
    c.base.roles.update_one({"_id": cle}, {"$set": {"name": nom, "description": description,
                                                    "updated_at": datetime.now()}})
    c.journaliser(f"Rôle modifié : {nom} (par {auteur})", "settings")


@_suivi("SUPPRESSION", "Suppression d’un rôle")
def supprimer_role(c, cle):
    auteur = _exiger_admin(c.base)
    r = c.base.roles.find_one({"_id": cle})
    if not r or r["systeme"]:
        raise ErreurMetier("Ce rôle ne peut pas être supprimé.")
    if c.base.comptes.count_documents({"role": cle}):
        raise ErreurMetier("Des comptes utilisent ce rôle : changez d’abord leur rôle.")
    c.base.roles.delete_one({"_id": cle})
    c.journaliser(f"Rôle supprimé : {r['name']} (par {auteur})", "settings")


@_suivi("MODIFICATION", "Modification des permissions")
def enregistrer_permissions(c, changements):
    """changements = {role: {module: bool}} ; seuls les modules modifiables sont acceptes."""
    auteur = _exiger_admin(c.base)
    for cle, modules in changements.items():
        for module, valeur in modules.items():
            if module not in modifiables(cle) or not isinstance(valeur, bool):
                raise AccesRefuse("Cette permission ne peut pas être modifiée.")
    for cle, modules in changements.items():
        champs = {f"permissions.{m}": dict.fromkeys(ACTIONS, v) for m, v in modules.items()}
        if champs:
            c.base.roles.update_one({"_id": cle}, {"$set": {**champs, "updated_at": datetime.now()}})
            detail = ", ".join(f"{MODULES[m]} {'autorisé' if v else 'refusé'}" for m, v in modules.items())
            c.journaliser(f"Permissions de {cle} : {detail} (par {auteur})", "settings")
