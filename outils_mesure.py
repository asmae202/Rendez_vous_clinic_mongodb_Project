"""Fonctions communes aux scripts de mesure (E4, E6, E8)."""
import csv
import os
import statistics
import time


def duree_moyenne(fonction, repetitions=10):
    """Duree moyenne en millisecondes. Le 1er appel sert a chauffer le cache et n'est pas compte."""
    fonction()
    durees = []
    for _ in range(repetitions):
        t = time.perf_counter()
        fonction()
        durees.append((time.perf_counter() - t) * 1000)
    return statistics.mean(durees)


def afficher_et_enregistrer(nom_fichier, entetes, lignes):
    """Affiche un tableau et l'enregistre dans resultats/ (s'ouvre avec Excel)."""
    textes = [[str(x) for x in l] for l in [entetes] + lignes]
    largeurs = [max(len(l[i]) for l in textes) for i in range(len(entetes))]
    print()
    for i, l in enumerate(textes):
        print("  ".join(x.ljust(w) for x, w in zip(l, largeurs)))
        if i == 0:
            print("  ".join("-" * w for w in largeurs))
    os.makedirs("resultats", exist_ok=True)
    with open(os.path.join("resultats", nom_fichier), "w", newline="", encoding="utf-8-sig") as f:
        csv.writer(f, delimiter=";").writerows([entetes] + lignes)
    print(f"\nEnregistre dans resultats/{nom_fichier}")
