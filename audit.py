"""Journal d'audit (collection historique_activites). L'application ne fait qu'y AJOUTER des lignes.

L'utilisateur, son nom et son role sont toujours relus dans MongoDB. Aucun mot de passe, code,
jeton ou contenu medical n'est enregistre. Hors de l'application, rien n'est journalise,
sauf si user_id est donne (sauvegarde automatique).
"""
import re
from datetime import datetime, timedelta

COLLECTION = "historique_activites"
ACTIONS = {"CONNEXION": "Connexion", "DECONNEXION": "Déconnexion", "CREATION": "Création",
           "MODIFICATION": "Modification", "SUPPRESSION": "Suppression", "CONSULTATION": "Consultation",
           "SAUVEGARDE": "Sauvegarde", "RESTAURATION": "Restauration", "NOTIFICATION": "Notification"}
STATUTS = {"SUCCESS": "Réussie", "FAILED": "Échouée"}
MODULES = {"AUTHENTIFICATION": "Authentification", "PATIENTS": "Patients", "MEDECINS": "Médecins",
           "SPECIALITES": "Spécialités", "RENDEZ_VOUS": "Rendez-vous", "CONSULTATIONS": "Consultations",
           "RAPPORTS": "Rapports", "UTILISATEURS": "Utilisateurs", "ROLES": "Rôles", "SECURITE": "Sécurité",
           "SAUVEGARDE": "Sauvegarde", "PARAMETRES": "Paramètres", "NOTIFICATIONS": "Notifications"}
_base = None


def initialiser(base):
    """Garde la connexion existante et cree les index."""
    global _base
    _base = base
    col = base[COLLECTION]
    col.create_index([("created_at", -1)])
    for champ in ("user_id", "user_role", "action"):
        col.create_index([(champ, 1), ("created_at", -1)])


def _session():
    """(dans_l_application, session_state)"""
    try:
        import streamlit as st
        from streamlit.runtime.scriptrunner import get_script_run_ctx
    except ImportError:
        return False, {}
    return (True, st.session_state) if get_script_run_ctx() is not None else (False, {})


def _ip():
    try:
        import streamlit as st
        return getattr(st.context, "ip_address", None) or "localhost"
    except Exception:
        return None


def log_activity(action, module, description, status="SUCCESS", entity_id=None, details=None, user_id=None):
    """Point d'entree unique. Une panne du journal n'annule jamais l'operation de l'utilisateur."""
    dans_app, session = _session()
    if _base is None or (not dans_app and user_id is None):
        return
    try:
        moi = user_id or session.get("compte_id")
        compte = (_base["comptes"].find_one({"_id": moi}) if moi else None) or {}
        role = compte.get("role", "Patient") if compte else ("Système" if moi == "systeme" else "Inconnu")
        nom = compte.get("nom")
        if not nom and role in ("Médecin", "Patient"):
            fiche = _base["medecins" if role == "Médecin" else "patients"].find_one({"_id": moi}) or {}
            nom = fiche.get("nom")
        nom = nom or (moi.capitalize() if compte or moi == "systeme" else "Identifiant inconnu")
        _base[COLLECTION].insert_one({
            "user_id": moi if compte or moi == "systeme" else None, "user_name": nom, "user_role": role,
            "action": action, "module": module, "description": description,
            "entity_id": None if entity_id is None else str(entity_id), "status": status,
            "created_at": datetime.now(), "ip_address": _ip() if dans_app else None, "details": details or {}})
    except Exception as err:
        print("Activite non journalisee :", type(err).__name__)


def rechercher(base, filtres=None, page=1, taille=10):
    """Recherche reservee a l'administrateur, paginee par MongoDB, la plus recente d'abord."""
    dans_app, session = _session()
    if dans_app:
        compte = base["comptes"].find_one({"_id": session.get("compte_id")}) or {}
        if compte.get("role") != "Admin" or not compte.get("actif", True):
            from permissions import AccesRefuse
            raise AccesRefuse("L’historique est réservé à l’administrateur.")
    requete = _requete(filtres)
    col, taille = base[COLLECTION], taille if taille in (5, 10, 20, 50) else 10
    total = col.count_documents(requete)
    page = max(1, min(page, -(-total // taille) or 1))
    liste = list(col.find(requete).sort([("created_at", -1), ("_id", -1)]).skip((page - 1) * taille).limit(taille))
    return liste, total, page


def statistiques(base, filtres=None):
    """(total, reussies, echouees) des activites qui correspondent aux filtres."""
    requete, col = _requete(filtres), base[COLLECTION]
    compte = lambda statut: col.count_documents({"$and": [requete, {"status": statut}]})
    return col.count_documents(requete), compte("SUCCESS"), compte("FAILED")


def _requete(filtres):
    f, requete = filtres or {}, {}
    for champ in ("user_name", "user_role", "user_id", "action", "module", "status"):
        if f.get(champ):
            requete[champ] = f[champ]
    periode = f.get("periode")
    if periode:
        debut, fin = periode[0], periode[-1]
        requete["created_at"] = {"$gte": datetime(debut.year, debut.month, debut.day),
                                 "$lt": datetime(fin.year, fin.month, fin.day) + timedelta(days=1)}
    if f.get("mot", "").strip():
        motif = {"$regex": re.escape(f["mot"].strip()), "$options": "i"}
        requete["$or"] = [{"description": motif}, {"user_name": motif}, {"entity_id": motif}]
    return requete


# ------------- operations de services.Clinique (appele par controle.py) -------------
# nom : (action, module, description, argument qui identifie l'element ; None = valeur retournee)
OPERATIONS = {
    "ajouter_patient": ("CREATION", "PATIENTS", "Création d’un patient", None),
    "modifier_patient": ("MODIFICATION", "PATIENTS", "Modification d’un patient", "id_"),
    "supprimer_patient": ("SUPPRESSION", "PATIENTS", "Suppression d’un patient", "id_"),
    "ajouter_medecin": ("CREATION", "MEDECINS", "Ajout d’un médecin", None),
    "modifier_medecin": ("MODIFICATION", "MEDECINS", "Modification d’un médecin", "id_"),
    "changer_activite": ("MODIFICATION", "MEDECINS", "Changement d’activité d’un médecin", "medecin_id"),
    "supprimer_medecin": ("SUPPRESSION", "MEDECINS", "Suppression d’un médecin", "id_"),
    "prendre_rdv": ("CREATION", "RENDEZ_VOUS", "Ajout d’un rendez-vous", None),
    "annuler_rdv": ("MODIFICATION", "RENDEZ_VOUS", "Annulation d’un rendez-vous", "rdv_id"),
    "confirmer_rdv": ("MODIFICATION", "RENDEZ_VOUS", "Confirmation d’un rendez-vous", "rdv_id"),
    "marquer_absent": ("MODIFICATION", "RENDEZ_VOUS", "Patient marqué absent", "rdv_id"),
    "deplacer_rdv": ("MODIFICATION", "RENDEZ_VOUS", "Modification d’un rendez-vous", "rdv_id"),
    "supprimer_rdv": ("SUPPRESSION", "RENDEZ_VOUS", "Suppression d’un rendez-vous", "rdv_id"),
    "terminer_consultation": ("CREATION", "CONSULTATIONS", "Création d’une consultation", "rdv_id"),
    "enregistrer_consultation": ("CREATION", "CONSULTATIONS", "Création d’une consultation", "rdv_id"),
    "supprimer_consultation": ("SUPPRESSION", "CONSULTATIONS", "Suppression d’une consultation", "id_"),
    "historique_patient": ("CONSULTATION", "CONSULTATIONS", "Consultation du dossier patient", "patient_id"),
    "creer_utilisateur": ("CREATION", "UTILISATEURS", "Création d’un utilisateur", "identifiant"),
    "modifier_utilisateur": ("MODIFICATION", "UTILISATEURS", "Modification d’un compte", "identifiant"),
    "supprimer_utilisateur": ("SUPPRESSION", "UTILISATEURS", "Suppression d’un compte", "identifiant"),
    "enregistrer_rapport": ("CREATION", "RAPPORTS", "Génération d’un rapport", "genre"),
}


def preparer(base, nom, args):
    """Avant l'operation : ce qu'il faudra ecrire (None si elle n'est pas suivie)."""
    if nom not in OPERATIONS:
        return None
    action, module, texte, cle = OPERATIONS[nom]
    entite, details = args.get(cle) if cle else None, {}
    dans_app, session = _session()
    if nom == "historique_patient" and session.get("audit_dossier") == entite:
        return None                              # deja note pour cette ouverture du dossier
    try:
        if nom == "enregistrer_consultation" and base.consultations.find_one({"rdv_id": entite}):
            action, texte = "MODIFICATION", "Mise à jour d’une consultation"
        if nom == "changer_activite":
            texte = "Réactivation d’un médecin" if args.get("actif") else "Désactivation d’un médecin"
        if nom == "prendre_rdv":
            details["patient_id"] = args.get("patient_id")
            texte += f" (Patient : {args.get('patient_id')})"
        if nom == "modifier_utilisateur":
            avant = base.comptes.find_one({"_id": entite}) or {}
            changements = []
            if args.get("role") and args["role"] != avant.get("role"):
                changements.append(f"rôle : {avant.get('role')} → {args['role']}")
            if "actif" in args and args["actif"] != avant.get("actif", True):
                changements.append("compte réactivé" if args["actif"] else "compte désactivé")
            if args.get("mdp"):
                changements.append("mot de passe réinitialisé")
            if changements:
                texte += " : " + ", ".join(changements)
    except Exception:
        pass                                     # le detail est facultatif
    return {"nom": nom, "action": action, "module": module, "texte": texte, "entite": entite, "details": details}


def terminer(op, resultat=None, erreur=None):
    if not op:
        return
    entite, texte, details = op["entite"], op["texte"], dict(op["details"])
    if entite is None and erreur is None:
        entite = resultat.get("_id") if isinstance(resultat, dict) else resultat
    if entite is not None and op["nom"] != "prendre_rdv":
        texte += f" (ID : {entite})"
    if erreur is not None:
        details["erreur"] = type(erreur).__name__
    elif op["nom"] == "historique_patient":
        _session()[1]["audit_dossier"] = op["entite"]
    log_activity(op["action"], op["module"], texte + ".", "FAILED" if erreur else "SUCCESS", entite, details)
