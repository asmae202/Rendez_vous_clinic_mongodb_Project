"""E2 : genere des donnees realistes, dont 100 000 rendez-vous.
Lancement : python generation.py
ATTENTION : efface puis recree toute la base clinique_m115 (et seulement elle).
"""
import random
import time
from collections import defaultdict
from datetime import date, timedelta

from faker import Faker

from connexion import NOM_BASE, exiger_3_serveurs, jour, ouvrir_client
from donnees_reference import (ALLERGIES, MOTIFS, NOMS, PRENOMS_F, PRENOMS_H, SPECIALITES, VILLES)
from schema import VALIDATEUR_RDV, creer_index, creneaux_du_jour

NB_RDV, NB_PATIENTS = 100_000, 5_000
JOURS_PASSES, JOURS_FUTURS = 730, 60
TAILLE_LOT = 1_000

random.seed(115)          # meme graine = memes tirages sur tous les PC le meme jour
Faker.seed(115)
faker = Faker("fr_FR")


def inserer_par_lots(collection, documents):
    """insert_many par lots de 1 000, comme conseille dans le sujet."""
    for i in range(0, len(documents), TAILLE_LOT):
        collection.insert_many(documents[i:i + TAILLE_LOT], ordered=False)
    print(f"  {collection.name:<15} {len(documents):>8} documents")


def telephone():
    return "+212 6 " + " ".join(f"{random.randint(0, 99):02d}" for _ in range(4))


def generer_medecins():
    medecins, noms = [], random.sample(NOMS, 20)
    for i in range(20):                                  # 10 specialites x 2 medecins
        femme = i % 2 == 0
        medecins.append({
            "_id": f"M{i + 1:02d}",
            "nom": f"Dr. {random.choice(PRENOMS_F if femme else PRENOMS_H)} {noms[i]}",
            "specialite": list(SPECIALITES)[i % 10],
            "telephone": telephone(),
            "experience": random.randint(3, 30),
            "actif": True,
            "cin": random.choice("ABCDEJKM") + random.choice("ABCDEFGH") + f"{random.randint(0, 999999):06d}",
            "email": f"m{i + 1:02d}@example.com",
        })
    return medecins


def generer_patients():
    patients = []
    for i in range(1, NB_PATIENTS + 1):
        femme = random.random() < 0.52
        prenom, nom = random.choice(PRENOMS_F if femme else PRENOMS_H), random.choice(NOMS)
        enfant = random.random() < 0.15
        naissance = faker.date_of_birth(minimum_age=0 if enfant else 18, maximum_age=14 if enfant else 88)
        patients.append({
            "_id": f"P{i:05d}",
            "nom": f"{prenom} {nom}",
            "sexe": "F" if femme else "M",
            "date_naissance": jour(naissance),
            "telephone": telephone(),
            "email": f"patient{i}@example.com",
            "adresse": faker.street_address(),
            "ville": random.choice(VILLES),
            "allergies": random.sample(ALLERGIES, random.choice([0, 0, 0, 1, 2])),   # tableau imbrique
            "cin": random.choice("ABCDEJKM") + random.choice("ABCDEFGH") + f"{random.randint(0, 999999):06d}",
            "date_ajout": __import__("datetime").datetime.now() - __import__("datetime").timedelta(days=random.randint(0, 730)),
        })
    return patients


def choisir_places(medecins, aujourd_hui):
    """Choisit 100 000 creneaux differents : un medecin n'est jamais reserve deux fois a la meme heure."""
    popularite = {m["_id"]: random.uniform(0.6, 1.4) for m in medecins}
    candidats = []
    for ecart in range(-JOURS_PASSES, JOURS_FUTURS + 1):
        d = aujourd_hui + timedelta(days=ecart)
        remplissage = 1.0 if ecart <= 2 else 0.35        # les jours lointains sont moins remplis
        for m in medecins:
            for heure in creneaux_du_jour(d):
                # Tirage sans remise avec poids : on garde les plus grands scores
                score = random.random() ** (1 / (popularite[m["_id"]] * remplissage))
                candidats.append((score, m["_id"], d, heure))
    candidats.sort(reverse=True)
    return candidats[:NB_RDV]


def generer_tout(medecins, patients, aujourd_hui):
    par_id = {m["_id"]: m for m in medecins}
    limite_enfant = jour(aujourd_hui - timedelta(days=15 * 365))
    enfants = [p for p in patients if p["date_naissance"] > limite_enfant]
    adultes = [p for p in patients if p["date_naissance"] <= limite_enfant]
    femmes = [p for p in adultes if p["sexe"] == "F"]

    rdvs, consultations, occupes = [], [], defaultdict(set)
    for _, id_medecin, d, heure in choisir_places(medecins, aujourd_hui):
        medecin = par_id[id_medecin]
        specialite = medecin["specialite"]
        groupe = {"Pédiatrie": enfants, "Gynécologie": femmes}.get(specialite, adultes)
        patient = random.choice(groupe)

        if d < aujourd_hui:
            statut = random.choices(["TERMINE", "ANNULE", "ABSENT"], [78, 12, 10])[0]
        else:
            statut = random.choices(["CONFIRME", "EN_ATTENTE", "ANNULE"], [84, 11, 5])[0]
        if statut != "ANNULE":
            occupes[(id_medecin, d)].add(heure)          # un rendez-vous annule libere le creneau

        id_rdv = f"R{len(rdvs) + 1:06d}"
        rdvs.append({
            "_id": id_rdv,
            "medecin": {"_id": id_medecin, "nom": medecin["nom"], "specialite": specialite},  # reference etendue
            "patient": {"_id": patient["_id"], "nom": patient["nom"]},
            "date": jour(d),
            "heure": heure,
            "motif": random.choice(MOTIFS),
            "statut": statut,
        })
        if statut == "TERMINE":
            _, diagnostics, medicaments = SPECIALITES[specialite]
            consultations.append({
                "rdv_id": id_rdv,
                "patient_id": patient["_id"],
                "medecin": {"_id": id_medecin, "nom": medecin["nom"]},
                "specialite": specialite,
                "date": jour(d),
                "diagnostic": random.choice(diagnostics),
                "medicaments": [{"nom": n, "duree_jours": random.choice([5, 7, 10, 30])}
                                for n in random.sample(medicaments, random.randint(1, 3))],
                "notes": "Contrôle conseillé dans " + random.choice(["1 mois.", "3 mois.", "6 mois."]),
            })
    return rdvs, consultations, occupes


def generer_agendas(medecins, occupes, aujourd_hui):
    """Patron bucket : 1 document par medecin et par jour, avec tous ses creneaux."""
    agendas = []
    for ecart in range(-JOURS_PASSES, JOURS_FUTURS + 1):
        d = aujourd_hui + timedelta(days=ecart)
        for m in medecins:
            heures = creneaux_du_jour(d)
            if heures:
                pris = occupes[(m["_id"], d)]
                agendas.append({
                    "_id": f"{m['_id']}_{d.isoformat()}",
                    "medecin_id": m["_id"],
                    "date": jour(d),
                    "creneaux": [{"heure": h, "libre": h not in pris} for h in heures],
                })
    return agendas


def main():
    debut = time.perf_counter()
    client = ouvrir_client()
    exiger_3_serveurs(client)
    client.drop_database(NOM_BASE)
    base = client[NOM_BASE]
    base.create_collection("rendez_vous", validator=VALIDATEUR_RDV)

    aujourd_hui = date.today()
    print(f"Generation des donnees autour du {aujourd_hui}...")
    medecins, patients = generer_medecins(), generer_patients()
    rdvs, consultations, occupes = generer_tout(medecins, patients, aujourd_hui)
    agendas = generer_agendas(medecins, occupes, aujourd_hui)

    inserer_par_lots(base.medecins, medecins)
    inserer_par_lots(base.patients, patients)
    inserer_par_lots(base.agendas, agendas)
    inserer_par_lots(base.rendez_vous, rdvs)
    inserer_par_lots(base.consultations, consultations)
    # Compteurs pour numeroter les nouveaux documents crees par l'application
    base.compteurs.insert_many([{"_id": "patients", "valeur": NB_PATIENTS},
                                {"_id": "rendez_vous", "valeur": len(rdvs)},
                                {"_id": "medecins", "valeur": len(medecins)}])
    creer_index(base)
    print(f"Termine en {time.perf_counter() - debut:.0f} secondes.")


if __name__ == "__main__":
    main()
