"""Connexion au replica set (exigence E6). Tous les autres fichiers utilisent ce module."""
from datetime import date, datetime

from pymongo import MongoClient

URI = "mongodb://localhost:27018,localhost:27019,localhost:27020/?replicaSet=rsClinique"
NOM_BASE = "clinique_m115"


def ouvrir_client():
    """Ouvre la connexion. w=majority : une ecriture est confirmee par 2 serveurs sur 3."""
    return MongoClient(URI, w="majority", serverSelectionTimeoutMS=8000)


def ouvrir_base():
    return ouvrir_client()[NOM_BASE]


def jour(d: date) -> datetime:
    """MongoDB ne stocke pas de date seule : on enregistre le jour a minuit."""
    return datetime(d.year, d.month, d.day)


def exiger_3_serveurs(client):
    """Arrete le script si un serveur manque : les mesures seraient fausses."""
    etats = [m["stateStr"] for m in client.admin.command("replSetGetStatus")["members"]]
    if sorted(etats) != ["PRIMARY", "SECONDARY", "SECONDARY"]:
        raise SystemExit(f"Il faut 1 PRIMARY et 2 SECONDARY. Etat actuel : {etats}. Lancez demarrer_serveurs.bat.")
