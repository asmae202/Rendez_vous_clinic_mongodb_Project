"""E8 : consultations IMBRIQUEES dans le patient ou dans une collection SEPAREE.
Lancement : python comparaison.py
Travaille sur des copies (e8_...) : les donnees de l'application ne changent pas.
"""
import random
from datetime import date

from connexion import exiger_3_serveurs, jour, ouvrir_base
from outils_mesure import afficher_et_enregistrer, duree_moyenne

base = ouvrir_base()


def preparer():
    print("Creation des deux modeles avec les memes donnees...")
    # Modele SEPARE : deux collections
    base.patients.aggregate([{"$out": "e8_sep_patients"}])
    base.consultations.aggregate([{"$out": "e8_sep_consultations"}])
    base.e8_sep_consultations.create_index([("patient_id", 1), ("date", -1)])
    # Modele IMBRIQUE : un tableau de consultations dans chaque patient
    base.patients.aggregate([
        {"$lookup": {"from": "consultations", "localField": "_id", "foreignField": "patient_id",
                     "pipeline": [{"$sort": {"date": -1}}, {"$unset": "patient_id"}], "as": "consultations"}},
        {"$out": "e8_imb_patients"}])
    n_sep = base.e8_sep_consultations.count_documents({})
    n_imb = next(base.e8_imb_patients.aggregate([
        {"$group": {"_id": None, "n": {"$sum": {"$size": "$consultations"}}}}]))["n"]
    assert n_sep == n_imb, "Les deux modeles n'ont pas les memes donnees"
    print(f"  {n_sep} consultations dans chaque modele")


def docs_lus(collection, commande):
    """Nombre de documents lus, donne par explain()."""
    r = base.command("explain", {**commande}, verbosity="executionStats")
    s = r.get("executionStats") or r["stages"][0]["$cursor"]["executionStats"]
    return s["totalDocsExamined"]


def groupe_a5(prefixe=""):
    return {"$group": {"_id": {"specialite": f"${prefixe}specialite",
                               "mois": {"$dateToString": {"format": "%Y-%m", "date": f"${prefixe}date"}}},
                       "nombre": {"$sum": 1}}}


def main():
    exiger_3_serveurs(base.client)
    preparer()
    random.seed(8)
    ids = random.sample([p["_id"] for p in base.patients.find({}, {"_id": 1})], 200)
    sep, imb, pat = base.e8_sep_consultations, base.e8_imb_patients, base.e8_sep_patients
    a5_sep = [groupe_a5()]
    a5_imb = [{"$unwind": "$consultations"}, groupe_a5("consultations.")]

    # Meme resultat dans les deux modeles ?
    cle = lambda x: str(sorted(x["_id"].items()))
    assert sorted(sep.aggregate(a5_sep), key=cle) == sorted(imb.aggregate(a5_imb), key=cle)

    def historique_sep():
        for i in ids:
            list(sep.find({"patient_id": i}).sort("date", -1))

    def historique_imb():
        for i in ids:
            imb.find_one({"_id": i}, {"consultations": 1})

    def fiche(collection):
        for i in ids:
            collection.find_one({"_id": i})

    def nouvelle():
        return {"medecin": {"_id": "M01", "nom": "Dr. Mesure"}, "specialite": "ORL", "date": jour(date.today()),
                "diagnostic": "MESURE_E8", "medicaments": [], "notes": ""}

    def ajout_sep():
        for i in ids:
            sep.insert_one({**nouvelle(), "patient_id": i})

    def ajout_imb():
        for i in ids:
            imb.update_one({"_id": i}, {"$push": {"consultations": {"$each": [nouvelle()], "$position": 0}}})

    par_op = lambda f: round(duree_moyenne(f, 5) / len(ids), 3)
    ex = ids[0]
    base.client.admin.command("fsync")               # ecrit tout sur disque avant de mesurer la taille
    taille = lambda *cs: round(sum(base.command("collStats", c.name)["size"] for c in cs) / 1048576, 1)
    disque = lambda *cs: round(sum(base.command("collStats", c.name)["totalSize"] for c in cs) / 1048576, 1)
    doc_moyen = lambda c: round(base.command("collStats", c.name)["avgObjSize"] / 1024, 2)
    tailles = [["Taille des donnees (Mo)", taille(imb), taille(pat, sep)],
               ["Taille sur disque avec index (Mo)", disque(imb), disque(pat, sep)],
               ["Taille moyenne d'un patient (Ko)", doc_moyen(imb), doc_moyen(pat)]]

    print("Mesures en cours...")
    lignes = [
        ["A4 historique d'un patient (ms)", par_op(historique_imb), par_op(historique_sep)],
        ["A4 documents lus", docs_lus(imb, {"find": imb.name, "filter": {"_id": ex}}),
         docs_lus(sep, {"find": sep.name, "filter": {"patient_id": ex}})],
        ["Fiche du patient seule (ms)", par_op(lambda: fiche(imb)), par_op(lambda: fiche(pat))],
        ["A5 consultations par mois (ms)", round(duree_moyenne(lambda: list(imb.aggregate(a5_imb)), 5), 1),
         round(duree_moyenne(lambda: list(sep.aggregate(a5_sep)), 5), 1)],
        ["A5 documents lus", docs_lus(imb, {"aggregate": imb.name, "pipeline": a5_imb, "cursor": {}}),
         docs_lus(sep, {"aggregate": sep.name, "pipeline": a5_sep, "cursor": {}})],
        ["Ajout d'une consultation (ms)", par_op(ajout_imb), par_op(ajout_sep)],
    ]
    # On retire les ajouts de mesure
    sep.delete_many({"diagnostic": "MESURE_E8"})
    imb.update_many({}, {"$pull": {"consultations": {"diagnostic": "MESURE_E8"}}})
    afficher_et_enregistrer("E8_comparaison.csv", ["mesure", "imbrique", "separe"], lignes + tailles)


if __name__ == "__main__":
    main()
