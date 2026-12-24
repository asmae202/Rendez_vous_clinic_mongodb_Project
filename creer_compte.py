"""Cree ou remplace un compte du personnel : M01, secretaire ou admin."""
import os
from getpass import getpass

from services import Clinique
from vues.login import hacher, normaliser

c = Clinique()
while True:
    identifiant = normaliser(input("Identifiant (M01, secretaire, admin ; Entrée pour finir) : "))
    if not identifiant:
        break
    role = {"secretaire": "Secrétaire", "admin": "Admin"}.get(identifiant)
    if not role and c.medecin(identifiant):
        role = "Médecin"
    if not role:
        print("Identifiant inconnu.")
        continue
    mdp = getpass("Mot de passe (rien ne s'affiche pendant la saisie) : ")
    if len(mdp) < 8:
        print("8 caractères minimum.")
        continue
    sel = os.urandom(16)
    c.base.comptes.replace_one({"_id": identifiant}, {"role": role, "sel": sel, "hash": hacher(mdp, sel)}, upsert=True)
    print("Compte créé :", identifiant, "->", role)
