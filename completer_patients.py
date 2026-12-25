"""Facultatif, pour la demonstration : ajoute un CIN et une date d'inscription FICTIFS
aux patients qui n'en ont pas. Ne supprime et ne remplace rien.  Lancement : python completer_patients.py
"""
import random
from datetime import datetime, timedelta

from services import Clinique

base = Clinique().base
n = 0
for p in base.patients.find({"$or": [{"cin": {"$exists": False}}, {"date_ajout": {"$exists": False}}]}):
    champs = {}
    if "cin" not in p:
        champs["cin"] = random.choice("ABCDEJKM") + random.choice("ABCDEFGH") + f"{random.randint(0, 999999):06d}"
    if "date_ajout" not in p:
        champs["date_ajout"] = datetime.now() - timedelta(days=random.randint(0, 730))
    base.patients.update_one({"_id": p["_id"]}, {"$set": champs})
    n += 1
print(n, "patients complétés.")
