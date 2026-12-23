"""E4 : explain() avant et apres chaque index, sur rendez_vous.
Lancement : python index_perf.py
"""
from datetime import date

from connexion import exiger_3_serveurs, jour, ouvrir_base
from outils_mesure import afficher_et_enregistrer, duree_moyenne
from schema import INDEX_RDV, creer_index


def etapes(plan):
    """Liste les etapes du plan, de la derniere a la premiere (ex : FETCH < IXSCAN)."""
    noms = []
    while plan:
        noms.append(plan["stage"])
        plan = plan.get("inputStage")
    return " < ".join(noms)


def mesurer(base, filtre, tri):
    commande = {"find": "rendez_vous", "filter": filtre, "sort": tri}
    s = base.command("explain", commande, verbosity="executionStats")["executionStats"]
    ms = duree_moyenne(lambda: list(base.rendez_vous.find(filtre).sort(list(tri.items()))))
    return etapes(s["executionStages"]), s["totalDocsExamined"], s["nReturned"], round(ms, 2)


def main():
    base = ouvrir_base()
    exiger_3_serveurs(base.client)
    aujourd_hui = jour(date.today())
    patient = base.rendez_vous.find_one()["patient"]["_id"]
    requetes = {
        "idx_medecin_date_heure": ("A3 agenda du jour", {"medecin._id": "M01", "date": aujourd_hui}, {"heure": 1}),
        "idx_patient_date": ("RDV d'un patient", {"patient._id": patient}, {"date": -1}),
        "idx_statut_date": ("RDV en attente", {"statut": "EN_ATTENTE", "date": {"$gte": aujourd_hui}}, {"date": 1, "heure": 1}),
    }
    lignes = []
    creer_index(base)                                 # au cas ou un index manque
    try:
        for index in INDEX_RDV:                       # AVANT : aucun de nos index
            base.rendez_vous.drop_index(index)
        avant = {i: mesurer(base, f, t) for i, (_, f, t) in requetes.items()}
        for index, (nom, filtre, tri) in requetes.items():     # APRES : un index a la fois
            base.rendez_vous.create_index(INDEX_RDV[index], name=index)
            apres = mesurer(base, filtre, tri)
            for quand, m in (("avant", avant[index]), ("apres", apres)):
                lignes.append([nom, index, quand, *m])
    finally:
        creer_index(base)                             # les index sont toujours remis
    afficher_et_enregistrer("E4_index.csv", ["requete", "index", "quand", "etapes", "docs lus", "docs rendus", "duree ms"], lignes)


if __name__ == "__main__":
    main()
