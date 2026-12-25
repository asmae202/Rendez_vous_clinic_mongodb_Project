"""Sauvegarde et restauration de la base (fichiers .gz dans le dossier sauvegardes/)."""
import gzip
from datetime import datetime
from pathlib import Path

from bson import json_util

DOSSIER = Path(__file__).parent / "sauvegardes"


def creer(base, genre="manuelle"):
    DOSSIER.mkdir(exist_ok=True)
    chemin = DOSSIER / f"clinique_backup_{datetime.now():%Y%m%d_%H%M%S}_{genre}.gz"
    temporaire = chemin.with_suffix(".tmp")
    with gzip.open(temporaire, "wt", encoding="utf-8") as f:
        for nom in sorted(base.list_collection_names()):
            if not nom.startswith("system."):
                for doc in base[nom].find():
                    f.write(json_util.dumps({"c": nom, "d": doc}) + "\n")
    temporaire.replace(chemin)
    return chemin


def _lignes(contenu):
    for ligne in gzip.decompress(contenu).decode("utf-8").split("\n"):
        if ligne:
            x = json_util.loads(ligne)
            yield x["c"], x["d"]


def restaurer(base, contenu):
    """Verifie tout le fichier, sauvegarde l'etat actuel, puis remplace les collections du fichier."""
    try:
        noms = {c for c, _ in _lignes(contenu)}
    except Exception as err:
        raise ValueError("Fichier illisible : ce n’est pas une sauvegarde CliniqueFlow.") from err
    if not {"comptes", "patients"} <= noms:
        raise ValueError("Fichier incomplet : comptes ou patients absents.")
    creer(base, "avant_restauration")
    for nom in noms:
        base[nom].delete_many({})      # les index et les validateurs restent en place
    lots = {}
    for nom, doc in _lignes(contenu):
        lot = lots.setdefault(nom, [])
        lot.append(doc)
        if len(lot) == 1000:
            base[nom].insert_many(lot, bypass_document_validation=True)
            lot.clear()
    for nom, lot in lots.items():
        if lot:
            base[nom].insert_many(lot, bypass_document_validation=True)


def automatique(base):
    """Cree la sauvegarde du jour si elle est activee et que l'heure est passee. Garde les 14 dernieres."""
    reglage = base.parametres.find_one({"_id": "sauvegarde"}) or {}
    maintenant = datetime.now()
    if not reglage.get("auto") or f"{maintenant:%H:%M}" < reglage.get("heure", "23:00"):
        return None
    if list(DOSSIER.glob(f"clinique_backup_{maintenant:%Y%m%d}_*_automatique.gz")):
        return None
    chemin = creer(base, "automatique")
    for vieux in sorted(DOSSIER.glob("*_automatique.gz"))[:-14]:
        vieux.unlink()
    return chemin
