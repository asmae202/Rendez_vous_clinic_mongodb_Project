"""Listes utilisees par generation.py et par les formulaires de l'application."""
PRENOMS_F = ["Salma", "Nora", "Fatima Zahra", "Imane", "Khadija", "Hajar", "Meryem", "Sanae", "Zineb", "Loubna",
             "Ghita", "Samira", "Houria", "Yasmine", "Rania", "Dounia", "Ikram", "Nadia", "Siham", "Btissam"]
PRENOMS_H = ["Ahmed", "Youssef", "Mehdi", "Omar", "Karim", "Hamza", "Rachid", "Amine", "Ayoub", "Khalid",
             "Hassan", "Driss", "Said", "Anas", "Mustapha", "Bilal", "Reda", "Ilyas", "Nabil", "Tarik"]
NOMS = ["Benali", "Naciri", "El Alaoui", "Idrissi", "Bennani", "Tazi", "Berrada", "Chraibi", "El Fassi", "Lahlou",
        "Amrani", "Ouazzani", "Benjelloun", "Sefrioui", "Kettani", "El Khattabi", "Bouzidi", "Saidi", "Mansouri",
        "Zerouali", "Haddad", "Belkadi", "Rami", "Tahiri", "Filali", "Skalli", "Cherkaoui", "Hilali", "Lamrani", "Ziani"]
VILLES = ["Marrakech", "Casablanca", "Rabat", "El Jadida", "Safi", "Essaouira", "Agadir", "Settat"]
ALLERGIES = ["Pénicilline", "Aspirine", "Arachide", "Latex", "Pollen", "Iode"]

# specialite : (description, diagnostics possibles, medicaments possibles)
SPECIALITES = {
    "Cardiologie": ("Cœur et vaisseaux", ["Hypertension", "Arythmie", "Angine de poitrine", "Insuffisance cardiaque"],
                    ["Amlodipine", "Bisoprolol", "Ramipril", "Atorvastatine"]),
    "Dermatologie": ("Peau, cheveux et ongles", ["Eczéma", "Acné", "Psoriasis", "Mycose"],
                     ["Hydrocortisone crème", "Kétoconazole", "Doxycycline", "Émollient"]),
    "Gynécologie": ("Santé de la femme", ["Suivi annuel", "Kyste ovarien", "Endométriose", "Infection urinaire"],
                    ["Fer", "Acide folique", "Paracétamol", "Fosfomycine"]),
    "Pédiatrie": ("Santé de l'enfant", ["Rhinopharyngite", "Otite", "Bronchiolite", "Vaccination"],
                  ["Paracétamol", "Sérum physiologique", "Amoxicilline", "Vitamine D"]),
    "Orthopédie": ("Os et articulations", ["Entorse", "Lombalgie", "Tendinite", "Arthrose"],
                   ["Ibuprofène", "Paracétamol", "Diclofénac gel", "Kinésithérapie"]),
    "Ophtalmologie": ("Yeux et vision", ["Myopie", "Conjonctivite", "Glaucome", "Cataracte"],
                      ["Larmes artificielles", "Tobramycine collyre", "Timolol collyre", "Lunettes"]),
    "ORL": ("Oreilles, nez et gorge", ["Sinusite", "Angine", "Vertiges", "Rhinite allergique"],
            ["Amoxicilline", "Cétirizine", "Bétahistine", "Spray nasal"]),
    "Gastro-entérologie": ("Appareil digestif", ["Gastrite", "Reflux gastrique", "Colopathie", "Ulcère"],
                           ["Oméprazole", "Phloroglucinol", "Alginate", "Probiotiques"]),
    "Neurologie": ("Système nerveux", ["Migraine", "Épilepsie", "Névralgie", "Céphalée de tension"],
                   ["Sumatriptan", "Paracétamol", "Gabapentine", "Magnésium"]),
    "Médecine générale": ("Soins de premier recours", ["Grippe", "Fatigue", "Diabète", "Bilan de santé"],
                          ["Paracétamol", "Vitamine D", "Metformine", "Vitamine C"]),
}
MOTIFS = ["Première consultation", "Contrôle", "Suivi de traitement", "Douleur", "Résultats d'analyses"]
