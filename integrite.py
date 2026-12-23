"""E5 : validateur (essai refuse) et transaction (essai valide, refuse, annule).
Lancement : python integrite.py     La base est remise en etat a la fin.
"""
from datetime import date, timedelta

from pymongo.errors import WriteError

from connexion import jour
from services import Clinique, ErreurMetier

clinique = Clinique()
base = clinique.base


def premier_creneau_libre(medecin_id):
    for i in range(1, 60):
        d = date.today() + timedelta(days=i)
        libres = clinique.creneaux_libres(medecin_id, d)
        if libres:
            return d, libres[0]
    raise SystemExit("Aucun creneau libre : relancez generation.py")


def est_libre(medecin_id, d, heure):
    return heure in clinique.creneaux_libres(medecin_id, d)


def essai_validateur():
    print("=== 1. VALIDATEUR : un document invalide ===")
    mauvais = {"_id": "R_MAUVAIS", "medecin": {"_id": "M01", "nom": "Dr. Test", "specialite": "ORL"},
               "patient": {"_id": "P00001", "nom": "Test"}, "date": jour(date.today()),
               "heure": "25:99", "statut": "PEUT-ETRE"}        # heure et statut impossibles
    try:
        base.rendez_vous.insert_one(mauvais)
        base.rendez_vous.delete_one({"_id": "R_MAUVAIS"})
        print("PROBLEME : le document a ete accepte")
    except WriteError as e:
        print("REFUSE par MongoDB, code", e.code, ":", e.details["errmsg"])
        for regle in e.details["errInfo"]["details"]["schemaRulesNotSatisfied"]:
            for p in regle.get("propertiesNotSatisfied", []):
                print("   champ invalide :", p["propertyName"])


def essai_transaction():
    d, heure = premier_creneau_libre("M01")
    print(f"\n=== 2. TRANSACTION : M01, le {d} a {heure} ===")
    total = base.rendez_vous.count_documents({})

    print("\na) Panne entre les deux ecritures")
    try:
        clinique.prendre_rdv("P00001", "M01", d, heure, panne=True)
    except ErreurMetier as e:
        print("   ANNULEE :", e)
    print("   creneau toujours libre :", est_libre("M01", d, heure))
    print("   rendez-vous ajoutes    :", base.rendez_vous.count_documents({}) - total)

    print("\nb) Reservation normale")
    rdv = clinique.prendre_rdv("P00001", "M01", d, heure, "Essai E5")
    print("   VALIDEE :", rdv["_id"])
    print("   creneau toujours libre :", est_libre("M01", d, heure))
    print("   rendez-vous ajoutes    :", base.rendez_vous.count_documents({}) - total)

    print("\nc) Un deuxieme patient veut le meme creneau")
    try:
        clinique.prendre_rdv("P00002", "M01", d, heure)
    except ErreurMetier as e:
        print("   ANNULEE :", e)
    print("   rendez-vous ajoutes    :", base.rendez_vous.count_documents({}) - total)

    clinique.annuler_rdv(rdv["_id"])
    base.rendez_vous.delete_one({"_id": rdv["_id"]})
    print("\nBase remise en etat.")


if __name__ == "__main__":
    essai_validateur()
    essai_transaction()
