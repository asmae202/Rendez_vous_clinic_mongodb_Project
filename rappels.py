"""A lancer chaque jour (Planificateur de taches Windows)."""
from connexion import ouvrir_base
from sms import rappels_de_demain

base = ouvrir_base()
if (base.parametres.find_one({"_id": "canaux"}) or {}).get("rappels", True) is False:
    raise SystemExit("Rappels automatiques desactives dans les parametres.")
res = rappels_de_demain(base)
print("\n".join(res) or "Aucun rappel a envoyer.")
