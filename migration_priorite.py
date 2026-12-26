from connexion import ouvrir_base

base = ouvrir_base()

rdvs = base.rendez_vous

resultat = rdvs.update_many(
    {"priorite": {"$exists": False}},
    {"$set": {"priorite": "NORMALE"}}
)

print("Migration terminée avec succès !")
print("Rendez-vous modifiés :", resultat.modified_count)

print("Demandes normales :", rdvs.count_documents(
    {"priorite": "NORMALE"}
))

print("Demandes urgentes :", rdvs.count_documents(
    {"priorite": "URGENTE"}
))