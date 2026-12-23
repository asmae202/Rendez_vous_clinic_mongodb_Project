"""E6 : duree de 1 000 ecritures avec w: 1, puis avec w: "majority".
Lancement : python write_concern.py
"""
import statistics
import time

from pymongo import WriteConcern

from connexion import exiger_3_serveurs, ouvrir_base
from outils_mesure import afficher_et_enregistrer

NB_ECRITURES, ESSAIS = 1_000, 5


def mille_ecritures(collection):
    debut = time.perf_counter()
    for i in range(NB_ECRITURES):
        collection.insert_one({"numero": i, "texte": "mesure du write concern"})
    return time.perf_counter() - debut


def main():
    base = ouvrir_base()
    exiger_3_serveurs(base.client)
    durees = {"1": [], "majority": []}
    try:
        for essai in range(ESSAIS):
            for w in durees:                      # on alterne pour ne favoriser aucun des deux
                collection = base.get_collection("mesure_wc", write_concern=WriteConcern(1 if w == "1" else w))
                durees[w].append(mille_ecritures(collection))
            print(f"Essai {essai + 1}/{ESSAIS} termine")
    finally:
        base.drop_collection("mesure_wc")
    lignes = [[f"w: {w}", round(statistics.mean(d), 3), round(min(d), 3), round(max(d), 3),
               round(statistics.mean(d) * 1000 / NB_ECRITURES, 3)] for w, d in durees.items()]
    afficher_et_enregistrer("E6_write_concern.csv",
                            ["write concern", "moyenne s", "min s", "max s", "ms par ecriture"], lignes)
    rapport = statistics.mean(durees["majority"]) / statistics.mean(durees["1"])
    print(f'w: "majority" prend {rapport:.1f} fois le temps de w: 1.')


if __name__ == "__main__":
    main()
