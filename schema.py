"""Modele de donnees : validateur $jsonSchema (E5) et index (E4)."""

from pymongo import ASCENDING, DESCENDING

STATUTS = [
    "EN_ATTENTE",
    "CONFIRME",
    "TERMINE",
    "ABSENT",
    "ANNULE",
    "REJETE"
]

PRIORITES = ["NORMALE", "URGENTE"]

MATIN = [
    "09:00", "09:30", "10:00", "10:30",
    "11:00", "11:30", "12:00", "12:30"
]

APRES_MIDI = [
    "14:00", "14:30", "15:00", "15:30",
    "16:00", "16:30", "17:00", "17:30"
]

# VALIDATEUR MONGODB

VALIDATEUR_RDV = {
    "$jsonSchema": {
        "bsonType": "object",

        "required": [
            "medecin",
            "patient",
            "date",
            "heure",
            "statut"
        ],

        "properties": {
            "medecin": {
                "bsonType": "object",
                "required": ["_id", "nom", "specialite"],
                "properties": {
                    "_id": {
                        "bsonType": "string",
                        "pattern": "^M[0-9]{2,}$"
                    },
                    "nom": {"bsonType": "string"},
                    "specialite": {"bsonType": "string"}
                }
            },

            "patient": {
                "bsonType": "object",
                "required": ["_id", "nom"],
                "properties": {
                    "_id": {
                        "bsonType": "string",
                        "pattern": "^P[0-9]{5,}$"
                    },
                    "nom": {"bsonType": "string"}
                }
            },

            "date": {
                "bsonType": "date"
            },

            "heure": {
                "bsonType": "string",
                "pattern": "^([01][0-9]|2[0-3]):[0-5][0-9]$"
            },

            "statut": {
                "enum": STATUTS
            },

            "motif": {
                "bsonType": "string",
                "maxLength": 200
            },

            "priorite": {
                "enum": PRIORITES
            },

            "motif_rejet": {
                "bsonType": "string",
                "minLength": 1,
                "maxLength": 500,
                "pattern": r"\S"
            }
        },

        "anyOf": [
            {
                "properties": {
                    "statut": {
                        "enum": [
                            s for s in STATUTS
                            if s != "REJETE"
                        ]
                    }
                }
            },
            {
                "required": ["motif_rejet"],
                "properties": {
                    "statut": {
                        "enum": ["REJETE"]
                    }
                }
            }
        ]
    }
}

# INDEX MONGODB

INDEX_RDV = {
    "idx_medecin_date_heure": [
        ("medecin._id", ASCENDING),
        ("date", ASCENDING),
        ("heure", ASCENDING)
    ],

    "idx_patient_date": [
        ("patient._id", ASCENDING),
        ("date", DESCENDING)
    ],

    "idx_statut_date": [
        ("statut", ASCENDING),
        ("date", ASCENDING),
        ("heure", ASCENDING)
    ]
}


def creer_index(base):

    for nom, cles in INDEX_RDV.items():

        base.rendez_vous.create_index(
            cles,
            name=nom
        )

    base.consultations.create_index(
        [
            ("patient_id", ASCENDING),
            ("date", DESCENDING)
        ],
        name="idx_patient_date"
    )

    base.patients.create_index(
        "nom",
        name="idx_nom"
    )


def creneaux_du_jour(d):

    if d.weekday() == 6:
        return []

    return MATIN if d.weekday() == 5 else MATIN + APRES_MIDI