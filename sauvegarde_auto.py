"""Lance chaque heure par le Planificateur de taches Windows."""
from connexion import ouvrir_base
from copies import automatique

print(automatique(ouvrir_base()) or "Aucune sauvegarde a faire.")
