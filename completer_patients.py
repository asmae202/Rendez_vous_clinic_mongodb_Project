"""Donnees de demonstration : ajoute un CIN et une date d'inscription FICTIFS aux patients qui n'en ont pas.
Ne supprime rien et ne remplace aucune valeur existante.  Lancement : python completer_patients.py
"""
import random
from datetime import datetime, timedelta

from pymongo import UpdateOne

from services import Clinique

base = Clinique().base
vide = [None, ""]
lot, n = [], 0
for p in base.patients.find({"$or": [{"cin": {"$in": vide}}, {"date_ajout": None}]}, {"cin": 1, "date_ajout": 1}):
    champs = {}
    if not p.get("cin"):
        champs["cin"] = random.choice("ABCDEJKM") + random.choice("ABCDEFGH") + f"{random.randint(0, 999999):06d}"
    if not p.get("date_ajout"):
        champs["date_ajout"] = datetime.now() - timedelta(days=random.randint(0, 730))
    lot.append(UpdateOne({"_id": p["_id"]}, {"$set": champs}))
    if len(lot) == 1000:
        base.patients.bulk_write(lot, ordered=False)
        n, lot = n + 1000, []
        print(n, "patients complétés...")
if lot:
    base.patients.bulk_write(lot, ordered=False)
base.patients.create_index("cin", name="idx_cin")
base.patients.create_index("date_ajout", name="idx_date_ajout")
print("Terminé :", n + len(lot), "patients complétés.")

# Médecins : CIN et email fictifs s'ils manquent
m = 0
for d in base.medecins.find({"$or": [{"cin": {"$in": vide}}, {"email": {"$in": vide}}]}):
    champs = {}
    if not d.get("cin"):
        champs["cin"] = random.choice("ABCDEJKM") + random.choice("ABCDEFGH") + f"{random.randint(0, 999999):06d}"
    if not d.get("email"):
        champs["email"] = f"{d['_id'].lower()}@example.com"
    base.medecins.update_one({"_id": d["_id"]}, {"$set": champs})
    m += 1
print(m, "médecins complétés.")
