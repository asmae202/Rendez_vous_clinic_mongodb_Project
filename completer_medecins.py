"""Facultatif : ajoute un email FICTIF aux medecins qui n'en ont pas.  Lancement : python completer_medecins.py"""
import unicodedata

from services import Clinique

base = Clinique().base
n = 0
for m in base.medecins.find({"email": {"$in": [None, ""]}}):
    nom = unicodedata.normalize("NFKD", m["nom"].removeprefix("Dr.")).encode("ascii", "ignore").decode().lower().split()
    email = f"{nom[0][0]}.{''.join(nom[1:]) or nom[0]}@cliniqueflow.ma"
    base.medecins.update_one({"_id": m["_id"]}, {"$set": {"email": email}})
    n += 1
print(n, "médecins complétés.")
