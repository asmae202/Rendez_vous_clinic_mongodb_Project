"""BACKEND de la page Parametres : compte, permissions, connexions, sauvegardes, historique."""
import gzip
import hmac
import os
import re
import uuid
from datetime import datetime, timedelta
from pathlib import Path

from bson import json_util

from services import Clinique, ErreurMetier
from vues.login import hacher

DOSSIER = Path(__file__).parent / "sauvegardes"
MODULES = ["Patients", "Médecins", "Spécialités", "Rendez-vous", "Consultations", "Rapports", "Paramètres"]
ROLES = ["Admin", "Médecin", "Secrétaire"]
DEFAUT_PERMISSIONS = {"Admin": MODULES, "Médecin": ["Rendez-vous", "Consultations"],
                      "Secrétaire": ["Patients", "Rendez-vous"]}
# role : {page : module exige}. Une page absente de cette table reste toujours accessible.
PAGES_MODULES = {
    "Médecin": {"Agenda du jour": "Rendez-vous", "Dossier patient": "Consultations"},
    "Secrétaire": {"Planning": "Rendez-vous", "Nouveau rendez-vous": "Rendez-vous", "Patients": "Patients"},
}
DESCRIPTIONS = {"Admin": "Accès complet à toutes les fonctionnalités.",
                "Médecin": "Gestion des consultations et des rendez-vous.",
                "Secrétaire": "Gestion des patients et des rendez-vous."}
# type de notification : debut du texte dans la collection activites
TYPES_NOTIF = {"nouveau_rdv": ("Nouveau rendez-vous", "Nouveau rendez-vous"),
               "modif_rdv": ("Modification de rendez-vous", "Rendez-vous déplacé"),
               "annulation_rdv": ("Annulation de rendez-vous", "Rendez-vous annulé"),
               "consultation": ("Nouvelle consultation", "Consultation enregistrée"),
               "patient": ("Ajout d’un patient", "Nouveau patient"),
               "rapport": ("Rapport disponible", "Rapport généré")}


def lire(base, cle):
    return base.parametres.find_one({"_id": cle}) or {}


def ecrire(base, cle, valeurs):
    base.parametres.update_one({"_id": cle}, {"$set": valeurs}, upsert=True)


# ---------- permissions ----------
def permissions(base):
    enregistre = lire(base, "permissions")
    droits = {r: list(enregistre.get(r, DEFAUT_PERMISSIONS[r])) for r in ROLES}
    droits["Admin"] = list(MODULES)          # l'admin ne peut pas se bloquer lui-meme
    return droits


def pages_autorisees(base, role, pages):
    exige = PAGES_MODULES.get(role)
    if not exige:
        return pages
    droits = permissions(base)[role]
    return {nom: f for nom, f in pages.items() if nom not in exige or exige[nom] in droits}


# ---------- mot de passe ----------
REGLES = [("Au moins 8 caractères", r".{8,}"), ("Une lettre majuscule", r"[A-Z]"), ("Une lettre minuscule", r"[a-z]"),
          ("Un chiffre", r"\d"), ("Un caractère spécial", r"[^A-Za-z0-9]")]


def changer_mot_de_passe(c, compte_id, actuel, nouveau, confirmation):
    u = c.base.comptes.find_one({"_id": compte_id})
    if not u or not hmac.compare_digest(hacher(actuel, u["sel"]), u["hash"]):
        raise ErreurMetier("Le mot de passe actuel est incorrect.")
    manque = [texte for texte, motif in REGLES if not re.search(motif, nouveau)]
    if manque:
        raise ErreurMetier("Mot de passe trop faible. Il manque : " + ", ".join(manque).lower() + ".")
    if nouveau != confirmation:
        raise ErreurMetier("La confirmation ne correspond pas.")
    sel = os.urandom(16)
    c.base.comptes.update_one({"_id": compte_id}, {"$set": {"sel": sel, "hash": hacher(nouveau, sel)}})
    c.journaliser(f"Mot de passe modifié : {compte_id}", "settings")


# ---------- connexions et sessions ----------
def appareil(agent):
    for mot in ("Android", "iPhone", "iPad", "Windows", "Mac", "Linux"):
        if mot in (agent or ""):
            return mot
    return "Inconnu"


def noter_connexion(base, compte_id, agent, ip, reussie):
    session_id = uuid.uuid4().hex
    base.connexions.insert_one({"_id": session_id, "compte_id": compte_id, "appareil": appareil(agent),
                                "ip": ip or "locale", "reussie": reussie, "active": reussie,
                                "date": datetime.now(), "vu_le": datetime.now()})
    return session_id


def session_valide(base, session_id):
    """False seulement si la session a ete fermee a distance."""
    s = base.connexions.find_one_and_update({"_id": session_id}, {"$set": {"vu_le": datetime.now()}})
    return not s or s.get("active", True)


def fermer_session(base, session_id):
    base.connexions.update_one({"_id": session_id}, {"$set": {"active": False}})


def sessions_actives(base, compte_id):
    limite = datetime.now() - timedelta(hours=12)
    return list(base.connexions.find({"compte_id": compte_id, "active": True, "vu_le": {"$gte": limite}})
                .sort("date", -1).limit(5))


def historique_connexions(base, compte_id, limite=4):
    return list(base.connexions.find({"compte_id": compte_id}).sort("date", -1).limit(limite))


# ---------- notifications ----------
def filtre_types(base):
    """Filtre MongoDB qui retire de la cloche les types decoches."""
    choix = lire(base, "types_notifications")
    coupes = [debut for cle, (_, debut) in TYPES_NOTIF.items() if not choix.get(cle, True)]
    return {"texte": {"$not": re.compile("^(" + "|".join(map(re.escape, coupes)) + ")")}} if coupes else {}


# ---------- sauvegardes ----------
def sauvegarder(base, genre="Manuelle"):
    DOSSIER.mkdir(exist_ok=True)
    nom = f"clinique_backup_{datetime.now():%Y%m%d_%H%M%S_%f}.gz"
    provisoire = DOSSIER / (nom + ".tmp")
    with gzip.open(provisoire, "wt", encoding="utf-8") as f:
        for col in sorted(base.list_collection_names()):
            if col.startswith("system.") or col == "sauvegardes":
                continue
            for doc in base[col].find():
                f.write(json_util.dumps({"c": col, "d": doc}) + "\n")
    provisoire.replace(DOSSIER / nom)
    base.sauvegardes.insert_one({"_id": nom, "date": datetime.now(), "taille": (DOSSIER / nom).stat().st_size,
                                 "type": genre})
    return nom


def _lire_fichier(source):
    """Lit tout le fichier AVANT de toucher a la base : un fichier abime ne detruit rien."""
    collections = {}
    try:
        with gzip.open(source, "rt", encoding="utf-8") as f:
            for ligne in f:
                x = json_util.loads(ligne)
                collections.setdefault(x["c"], []).append(x["d"])
    except (OSError, EOFError, ValueError, KeyError, TypeError) as err:
        raise ErreurMetier("Ce fichier n'est pas une sauvegarde CliniqueFlow valide.") from err
    if "comptes" not in collections:
        raise ErreurMetier("Cette sauvegarde ne contient aucun compte : restauration refusée.")
    return collections


def _remplacer(base, collections):
    for col, docs in collections.items():
        if col.startswith("system.") or col == "sauvegardes":
            continue
        base[col].delete_many({})
        for i in range(0, len(docs), 1000):
            base[col].insert_many(docs[i:i + 1000])


def restaurer(c, source):
    collections = _lire_fichier(source)
    securite = sauvegarder(c.base, "Avant restauration")
    try:
        _remplacer(c.base, collections)
    except Exception as err:
        _remplacer(c.base, _lire_fichier(DOSSIER / securite))   # retour a l'etat precedent
        raise ErreurMetier("Restauration échouée : les données précédentes ont été remises.") from err
    c.journaliser("Base de données restaurée", "settings")


def liste_sauvegardes(base):
    return list(base.sauvegardes.find().sort("date", -1).limit(8))


def supprimer_sauvegarde(base, nom):
    (DOSSIER / Path(nom).name).unlink(missing_ok=True)
    base.sauvegardes.delete_one({"_id": nom})


def sauvegarde_due(base, maintenant):
    """Vrai si la sauvegarde planifiee n'a pas encore ete faite."""
    plan = lire(base, "sauvegarde_auto")
    if not plan.get("active"):
        return False
    h, m = map(int, plan.get("heure", "02:00").split(":"))
    prevue = maintenant.replace(hour=h, minute=m, second=0, microsecond=0)
    if prevue > maintenant:
        prevue -= timedelta(days=1)
    dernieres = list(base.sauvegardes.find({"type": "Automatique"}).sort("date", -1).limit(1))
    if not dernieres:
        return True
    ecart = {"Quotidienne": 0, "Hebdomadaire": 6, "Mensuelle": 29}[plan.get("frequence", "Quotidienne")]
    return dernieres[0]["date"] < prevue - timedelta(days=ecart)


# ---------- historique ----------
def classer(texte):
    """(action, module) deduits du texte d'une activite."""
    t = texte.lower()
    action = next((a for mot, a in (("supprim", "Suppression"), ("modifi", "Modification"), ("déplacé", "Modification"),
                                    ("désactivé", "Modification"), ("réactivé", "Modification"), ("annulé", "Annulation"),
                                    ("notification", "Notification"), ("consultation enregistrée", "Consultation"),
                                    ("restaurée", "Restauration")) if mot in t), "Ajout")
    module = next((m for mot, m in (("notification", "Notifications"), ("consultation", "Consultations"),
                                    ("rendez-vous", "Rendez-vous"), ("patient", "Patients"), ("médecin", "Médecins"),
                                    ("spécialité", "Spécialités"), ("rapport", "Rapports"), ("compte", "Comptes"),
                                    ("mot de passe", "Comptes")) if mot in t), "Paramètres")
    if t.startswith("compte"):
        module = "Comptes"
    return action, module


def historique(c, utilisateur=None, module=None, action=None, du=None, au=None):
    filtre = {}
    if du and au:
        filtre["date"] = {"$gte": datetime.combine(du, datetime.min.time()),
                          "$lt": datetime.combine(au, datetime.min.time()) + timedelta(days=1)}
    if utilisateur:
        filtre["utilisateur"] = utilisateur
    lignes = []
    for a in c.base.activites.find(filtre).sort("date", -1).limit(2000):
        acte, mod = classer(a["texte"])
        if module in (None, mod) and action in (None, acte):
            lignes.append({**a, "action": acte, "module": mod})
    return lignes
