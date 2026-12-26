"""Lance chaque heure par le Planificateur de taches Windows."""
import audit
from connexion import ouvrir_base
from copies import automatique

base = ouvrir_base()
audit.initialiser(base)
print(automatique(base) or "Aucune sauvegarde a faire.")
