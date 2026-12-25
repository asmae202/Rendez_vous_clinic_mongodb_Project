"""BACKEND : toutes les operations MongoDB de l'application (E3, E5, E7).
L'interface (app.py et vues/) appelle ces fonctions et ne parle jamais directement a MongoDB.
"""
import re
from datetime import date, datetime, timedelta

import os

from bson import ObjectId
from gridfs import GridFS

from connexion import NOM_BASE, jour, ouvrir_client
from schema import creneaux_du_jour


class ErreurMetier(Exception):
    """Erreur a afficher telle quelle a l'utilisateur."""


TYPE_PRIVE = "Fiche de référence privée"              # visible par le medecin uniquement
TYPE_COMPTE_RENDU = "Compte rendu médical"
TYPES_DOCUMENT = [TYPE_PRIVE, "Carnet de suivi", TYPE_COMPTE_RENDU, "Ordonnance médicale"]
TAILLE_MAX = 10 * 1024 * 1024
SIGNATURES = {"pdf": (b"%PDF", "application/pdf"), "png": (b"\x89PNG", "image/png"),
              "jpg": (b"\xff\xd8\xff", "image/jpeg"), "jpeg": (b"\xff\xd8\xff", "image/jpeg")}


def verifier_fichier(nom, contenu):
    """Refuse un fichier trop gros ou qui n'est pas un PDF ou une image. Renvoie son type MIME."""
    signature = SIGNATURES.get(nom.rsplit(".", 1)[-1].lower())
    if not signature or not contenu.startswith(signature[0]):
        raise ErreurMetier("Fichier refusé : seuls les PDF et les images PNG ou JPG sont acceptés.")
    if len(contenu) > TAILLE_MAX:
        raise ErreurMetier("Fichier trop gros : 10 Mo au maximum.")
    return signature[1]


class Clinique:
    def __init__(self, client=None):
        self.client = client or ouvrir_client()
        self.base = self.client[NOM_BASE]

    # ------------------------------------------------------------------
    # Les 5 acces du sujet
    # ------------------------------------------------------------------
    def creneaux_libres(self, medecin_id, d: date):
        """A1. Creneaux libres d'un medecin pour une journee : UNE lecture par _id."""
        agenda = self.base.agendas.find_one({"_id": f"{medecin_id}_{d.isoformat()}"})
        if not agenda:
            return []
        libres = [c["heure"] for c in agenda["creneaux"] if c["libre"]]
        if d < date.today():
            return []
        if d == date.today():                      # on ne propose pas une heure deja passee
            maintenant = datetime.now().strftime("%H:%M")
            libres = [h for h in libres if h > maintenant]
        return libres

    def prendre_rdv(self, patient_id, medecin_id, d: date, heure, motif="", statut="CONFIRME", panne=False, priorite="NORMALE"):
        """A2. TRANSACTION : reserver le creneau ET creer le rendez-vous. Tout reussit ou rien.
        panne=True simule un arret entre les deux ecritures (essai d'annulation de l'E5).
        """
        if priorite not in ("NORMALE", "URGENTE"):
            raise ErreurMetier("Priorité invalide.")
        if datetime.strptime(f"{d} {heure}", "%Y-%m-%d %H:%M") < datetime.now():
            raise ErreurMetier("Ce créneau est déjà passé.")
        patient = self.base.patients.find_one({"_id": patient_id}, {"nom": 1})
        medecin = self.base.medecins.find_one({"_id": medecin_id, "actif": True}, {"nom": 1, "specialite": 1})
        if not patient or not medecin:
            raise ErreurMetier("Patient ou médecin introuvable.")

        rdv = {
            "_id": f"R{self._numero('rendez_vous'):06d}",
            "medecin": medecin,                    # reference etendue : _id + nom + specialite
            "patient": patient,
            "date": jour(d),
            "heure": heure,
            "motif": motif.strip()[:200],
            "statut": statut,
            "priorite": priorite,
        }

        def operations(session):
            # 1. Passer le creneau a "occupe", seulement s'il est encore libre
            resultat = self.base.agendas.update_one(
                {"_id": f"{medecin_id}_{d.isoformat()}",
                 "creneaux": {"$elemMatch": {"heure": heure, "libre": True}}},
                {"$set": {"creneaux.$.libre": False}}, session=session)
            if resultat.modified_count == 0:
                raise ErreurMetier("Ce créneau vient d'être réservé. Choisissez-en un autre.")
            if panne:
                raise ErreurMetier("Panne simulée entre les deux écritures.")
            # 2. Creer le rendez-vous
            self.base.rendez_vous.insert_one(rdv, session=session)

        with self.client.start_session() as session:
            session.with_transaction(operations)   # une exception annule tout
        return rdv

    def agenda_du_jour(self, medecin_id, d: date, avec_annules=False):
        """A3. Agenda du jour : le nom du patient est deja dans le rendez-vous.
        Le $lookup sert seulement a ajouter ses allergies et son telephone."""
        return list(self.base.rendez_vous.aggregate([
            {"$match": {"medecin._id": medecin_id, "date": jour(d),
                        **({} if avec_annules else {"statut": {"$nin": ["ANNULE", "REJETE"]}})}},
            {"$sort": {"heure": 1}},
            {"$lookup": {"from": "patients", "localField": "patient._id", "foreignField": "_id", "as": "fiche"}},
            {"$unwind": "$fiche"},
            {"$project": {"heure": 1, "motif": 1, "statut": 1, "patient": 1, "medecin": 1, "date": 1,
                          "telephone": "$fiche.telephone", "allergies": "$fiche.allergies"}},
        ]))

    def historique_patient(self, patient_id, limite=200, medecin_id=None):
        """A4. Historique d'un patient, la plus recente en premier.
        Avec medecin_id : seulement les consultations de ce medecin."""
        filtre = {"patient_id": patient_id}
        if medecin_id:
            filtre["medecin._id"] = medecin_id
        return list(self.base.consultations.find(filtre).sort("date", -1).limit(limite))

    def mes_patients(self, medecin_id):
        """Les patients qui ont un rendez-vous non annulé et non rejeté avec ce médecin."""
        return list(self.base.rendez_vous.aggregate([
            {"$match": {"medecin._id": medecin_id, "statut": {"$nin": ["ANNULE", "REJETE"]}}},
            {"$group": {"_id": "$patient._id", "nom": {"$first": "$patient.nom"}}},
            {"$sort": {"nom": 1}}]))

    def historique_rdv(self, patient_id, medecin_id, limite=100):
        """Tous les rendez-vous d'un patient avec ce medecin, les plus recents en premier."""
        return list(self.base.rendez_vous.find({"patient._id": patient_id, "medecin._id": medecin_id})
                    .sort([("date", -1), ("heure", -1)]).limit(limite))

    # ------------------------------------------------------------------
    # Documents medicaux (GridFS : collections documents.files et documents.chunks)
    # ------------------------------------------------------------------
    def _verifier_suivi(self, patient_id, medecin_id):
        """Un medecin n'accede qu'aux documents de ses propres patients."""
        if not self.base.rendez_vous.find_one(
                {"patient._id": patient_id, "medecin._id": medecin_id, "statut": {"$nin": ["ANNULE", "REJETE"]}}, {"_id": 1}):
            raise ErreurMetier("Ce patient n'est pas suivi par vous.")

    @staticmethod
    def _visibles(medecin_id):
        """Ses documents, plus ceux qui ne viennent d'aucun medecin (deposes par le patient)."""
        return {"$or": [{"metadata.medecin._id": medecin_id}, {"metadata.medecin": None}]}

    def ajouter_document(self, patient_id, medecin_id, type_document, nom, contenu, consultation_id=None,
                         rdv_id=None, titre=""):
        if type_document not in TYPES_DOCUMENT:
            raise ErreurMetier("Choisissez le type du document.")
        mime = verifier_fichier(nom, contenu)
        self._verifier_suivi(patient_id, medecin_id)
        medecin = self.base.medecins.find_one({"_id": medecin_id}, {"nom": 1})
        return GridFS(self.base, "documents").put(contenu, filename=nom, metadata={
            "patient_id": patient_id, "type": type_document, "mime": mime, "medecin": medecin,
            "consultation_id": consultation_id, "rdv_id": rdv_id, "titre": titre.strip()[:80]})

    def documents_patient(self, patient_id, medecin_id, limite=30):
        self._verifier_suivi(patient_id, medecin_id)
        return list(self.base["documents.files"].find(
            {"metadata.patient_id": patient_id, **self._visibles(medecin_id)}).sort("uploadDate", -1).limit(limite))

    def lire_document(self, document_id, patient_id, medecin_id):
        self._verifier_suivi(patient_id, medecin_id)
        if not self.base["documents.files"].find_one(
                {"_id": document_id, "metadata.patient_id": patient_id, **self._visibles(medecin_id)}, {"_id": 1}):
            raise ErreurMetier("Document introuvable.")
        return GridFS(self.base, "documents").get(document_id).read()

    def documents_pour_patient(self, patient_id):
        """Pour l'espace patient : la fiche privee du medecin n'est JAMAIS renvoyee."""
        return list(self.base["documents.files"].find(
            {"metadata.patient_id": patient_id, "metadata.type": {"$ne": TYPE_PRIVE}}).sort("uploadDate", -1))

    def remplacer_fichier_compte_rendu(self, patient_id, medecin_id, consultation_id, rdv_id, nom, contenu):
        """Un compte rendu a un seul fichier joint : le nouveau remplace l'ancien."""
        anciens = [x["_id"] for x in self.base["documents.files"].find(
            {"metadata.consultation_id": consultation_id, "metadata.type": TYPE_COMPTE_RENDU,
             "metadata.medecin._id": medecin_id}, {"_id": 1})]
        self.ajouter_document(patient_id, medecin_id, TYPE_COMPTE_RENDU, nom, contenu, consultation_id, rdv_id)
        for ancien in anciens:
            GridFS(self.base, "documents").delete(ancien)

    # ------------------------------------------------------------------
    # Espace medecin : tableau de bord, agenda, detail d'un rendez-vous
    # ------------------------------------------------------------------
    def chiffres_medecin(self, medecin_id):
        moi = {"medecin._id": medecin_id}
        ouverts = {"$in": ["EN_ATTENTE", "CONFIRME"]}
        return {"jour": self.base.rendez_vous.count_documents({**moi, "date": jour(date.today()), "statut": {"$ne": "ANNULE"}}),
                "a_venir": self.base.rendez_vous.count_documents({**moi, "statut": ouverts, **self._a_partir_de_maintenant()}),
                "termines": self.base.rendez_vous.count_documents({**moi, "statut": "TERMINE"})}

    def mes_rdv(self, medecin_id, statut=None, passes=False, page=0, taille=8):
        """Une page de l'agenda. Renvoie (rendez-vous, total)."""
        aujourdhui = jour(date.today())
        filtre = {"medecin._id": medecin_id, "date": {"$lt": aujourdhui} if passes else {"$gte": aujourdhui}}
        if statut:
            filtre["statut"] = statut
        sens = -1 if passes else 1
        liste = list(self.base.rendez_vous.find(filtre).sort([("date", sens), ("heure", sens)])
                     .skip(page * taille).limit(taille))
        return liste, self.base.rendez_vous.count_documents(filtre)

    def rdv_du_medecin(self, rdv_id, medecin_id):
        """Verifie la propriete du rendez-vous a CHAQUE lecture."""
        rdv = self.base.rendez_vous.find_one({"_id": rdv_id, "medecin._id": medecin_id})
        if not rdv:
            raise ErreurMetier("Ce rendez-vous n'est pas le vôtre.")
        return rdv

    def consultation_du_rdv(self, rdv):
        return self.base.consultations.find_one(
            {"patient_id": rdv["patient"]["_id"], "rdv_id": rdv["_id"], "medecin._id": rdv["medecin"]["_id"]})

    def rdv_a_rediger(self, medecin_id, page=0, taille=10):
        """Les rendez-vous termines ou commences, avec 'redige' selon l'existence du compte rendu."""
        filtre = {"medecin._id": medecin_id, "$or": [
            {"statut": "TERMINE"}, {"statut": "CONFIRME", **self._deja_commence()}]}
        liste = list(self.base.rendez_vous.find(filtre).sort([("date", -1), ("heure", -1)])
                     .skip(page * taille).limit(taille))
        rediges = {x["rdv_id"] for x in self.base.consultations.find(
            {"patient_id": {"$in": [r["patient"]["_id"] for r in liste]}, "rdv_id": {"$in": [r["_id"] for r in liste]}},
            {"rdv_id": 1})}
        for r in liste:
            r["redige"] = r["_id"] in rediges
        return liste, self.base.rendez_vous.count_documents(filtre)

    def confirmer_par_medecin(self, rdv_id, medecin_id):
        r = self.base.rendez_vous.update_one(
            {"_id": rdv_id, "medecin._id": medecin_id, "statut": "EN_ATTENTE"}, {"$set": {"statut": "CONFIRME"}})
        if r.modified_count == 0:
            raise ErreurMetier("Ce rendez-vous n'est plus en attente.")

    def annuler_par_medecin(self, rdv_id, medecin_id):
        """Seulement un de ses rendez-vous, et pas encore commence. Le creneau est libere."""
        self.annuler_rdv(rdv_id, {"medecin._id": medecin_id, **self._a_partir_de_maintenant()})

    def changer_telephone_medecin(self, medecin_id, telephone):
        if len([x for x in telephone if x.isdigit()]) < 9:
            raise ErreurMetier("Numéro de téléphone invalide.")
        self.base.medecins.update_one({"_id": medecin_id}, {"$set": {"telephone": telephone.strip()}})

    def changer_mot_de_passe(self, identifiant, nouveau):
        """Pour l'utilisateur deja connecte : l'ancien mot de passe n'est pas redemande."""
        from vues.login import hacher                 # meme hachage que la page de connexion
        if len(nouveau) < 8:
            raise ErreurMetier("Le nouveau mot de passe doit avoir au moins 8 caractères.")
        sel = os.urandom(16)
        self.base.comptes.update_one({"_id": identifiant}, {"$set": {"sel": sel, "hash": hacher(nouveau, sel)}})

    def consultations_par_specialite_et_mois(self, nb_mois=12):
        """A5. Nombre de consultations par specialite et par mois."""
        premier = date.today().replace(day=1)
        for _ in range(nb_mois - 1):
            premier = (premier - timedelta(days=1)).replace(day=1)
        return list(self.base.consultations.aggregate([
            {"$match": {"date": {"$gte": jour(premier)}}},
            {"$group": {"_id": {"specialite": "$specialite",
                                "mois": {"$dateToString": {"format": "%Y-%m", "date": "$date"}}},
                        "nombre": {"$sum": 1}}},
            {"$project": {"_id": 0, "specialite": "$_id.specialite", "mois": "$_id.mois", "nombre": 1}},
            {"$sort": {"mois": 1, "specialite": 1}},
        ]))

    # ------------------------------------------------------------------
    # Autres operations sur les rendez-vous
    # ------------------------------------------------------------------
    def annuler_rdv(self, rdv_id, filtre=None):
        """TRANSACTION : annuler le rendez-vous ET liberer le creneau."""
        def operations(session):
            rdv = self.base.rendez_vous.find_one_and_update(
                {"_id": rdv_id, "statut": {"$in": ["EN_ATTENTE", "CONFIRME"]}, **(filtre or {})},
                {"$set": {"statut": "ANNULE"}}, session=session)
            if not rdv:
                raise ErreurMetier("Ce rendez-vous ne peut plus être annulé.")
            self.base.agendas.update_one(
                {"_id": f"{rdv['medecin']['_id']}_{rdv['date'].date().isoformat()}", "creneaux.heure": rdv["heure"]},
                {"$set": {"creneaux.$.libre": True}}, session=session)
        with self.client.start_session() as session:
            session.with_transaction(operations)

    def rejeter_rdv(self, rdv_id, motif_rejet):
        """Rejette une demande en attente et libère son créneau dans une transaction."""
        motif_rejet = (motif_rejet or "").strip()
        if not motif_rejet:
            raise ErreurMetier("Le motif du rejet est obligatoire.")
        if len(motif_rejet) > 500:
            raise ErreurMetier("Le motif du rejet ne doit pas dépasser 500 caractères.")

        def operations(session):
            rdv = self.base.rendez_vous.find_one_and_update(
                {"_id": rdv_id, "statut": "EN_ATTENTE",
                 **self._a_partir_de_maintenant()},
                {"$set": {"statut": "REJETE", "motif_rejet": motif_rejet}},
                session=session,
            )
            if not rdv:
                raise ErreurMetier("Cette demande a déjà été traitée ou son créneau est passé.")

            resultat = self.base.agendas.update_one(
                {"_id": f"{rdv['medecin']['_id']}_{rdv['date'].date().isoformat()}",
                 "creneaux": {"$elemMatch": {"heure": rdv["heure"], "libre": False}}},
                {"$set": {"creneaux.$.libre": True}},
                session=session,
            )
            if resultat.modified_count != 1:
                raise ErreurMetier("Impossible de libérer le créneau associé à cette demande.")

        with self.client.start_session() as session:
            session.with_transaction(operations)

    def confirmer_rdv(self, rdv_id):
        r = self.base.rendez_vous.update_one({"_id": rdv_id, "statut": "EN_ATTENTE"}, {"$set": {"statut": "CONFIRME"}})
        if r.modified_count == 0:
            raise ErreurMetier("Ce rendez-vous n'est plus en attente.")

    @staticmethod
    def _deja_commence():
        """Filtre : le rendez-vous a deja commence (date passee, ou heure passee aujourd'hui)."""
        aujourdhui = jour(date.today())
        return {"$or": [{"date": {"$lt": aujourdhui}},
                        {"date": aujourdhui, "heure": {"$lte": datetime.now().strftime("%H:%M")}}]}

    def marquer_absent_secretaire(self, rdv_id):
        """Marque absent un RDV confirmé après la fin du créneau (30 minutes)."""
        limite = datetime.now() - timedelta(minutes=30)
        jour_limite = jour(limite.date())
        resultat = self.base.rendez_vous.update_one(
            {
                "_id": rdv_id,
                "statut": "CONFIRME",
                "$or": [
                    {"date": {"$lt": jour_limite}},
                    {"date": jour_limite, "heure": {"$lte": limite.strftime("%H:%M")}},
                ],
            },
            {"$set": {"statut": "ABSENT"}},
        )
        if resultat.modified_count == 0:
            raise ErreurMetier("Impossible de marquer ce patient comme absent : créneau non terminé ou rendez-vous déjà traité.")

    def marquer_absent(self, rdv_id, medecin_id):
        r = self.base.rendez_vous.update_one(
            {"_id": rdv_id, "medecin._id": medecin_id, "statut": {"$in": ["EN_ATTENTE", "CONFIRME"]},
             **self._deja_commence()},
            {"$set": {"statut": "ABSENT"}})
        if r.modified_count == 0:
            raise ErreurMetier("Impossible : le rendez-vous n'a pas commencé ou il est déjà traité.")

    def terminer_consultation(self, rdv_id, medecin_id, diagnostic, medicaments, notes, compte_rendu=""):
        """TRANSACTION : passer le rendez-vous a TERMINE ET creer la consultation."""
        if not (compte_rendu.strip() or diagnostic.strip()):
            raise ErreurMetier("Le contenu du compte rendu est obligatoire.")

        consultation_id = ObjectId()

        def operations(session):
            rdv = self.base.rendez_vous.find_one_and_update(
                {"_id": rdv_id, "medecin._id": medecin_id, "statut": {"$in": ["EN_ATTENTE", "CONFIRME"]},
                 **self._deja_commence()},
                {"$set": {"statut": "TERMINE"}}, session=session)
            if not rdv:
                raise ErreurMetier("Impossible : le rendez-vous n'a pas commencé ou il est déjà traité.")
            self.base.consultations.insert_one({
                "_id": consultation_id, "rdv_id": rdv_id, "patient_id": rdv["patient"]["_id"],
                "medecin": {"_id": rdv["medecin"]["_id"], "nom": rdv["medecin"]["nom"]},
                "specialite": rdv["medecin"]["specialite"], "date": rdv["date"],
                "diagnostic": diagnostic.strip(), "medicaments": medicaments, "notes": notes.strip(),
                "compte_rendu": compte_rendu.strip()}, session=session)
        with self.client.start_session() as session:
            session.with_transaction(operations)
        return consultation_id

    def modifier_consultation(self, consultation, medecin_id, diagnostic, medicaments, notes, compte_rendu=None):
        """Corriger une consultation. L'ancienne version est gardee dans le tableau 'modifications'.
        Un seul document est modifie : l'operation est atomique, pas besoin de transaction."""
        if not ((compte_rendu or "").strip() or diagnostic.strip()):
            raise ErreurMetier("Le contenu du compte rendu est obligatoire.")
        anciennes = {k: consultation[k] for k in ("diagnostic", "medicaments", "notes")}
        nouvelles = {"diagnostic": diagnostic.strip(), "medicaments": medicaments, "notes": notes.strip()}
        filtre = dict(anciennes)
        if compte_rendu is not None:
            # None dans le filtre accepte aussi les anciennes consultations sans compte rendu
            filtre["compte_rendu"] = consultation.get("compte_rendu")
            anciennes["compte_rendu"] = consultation.get("compte_rendu", "")
            nouvelles["compte_rendu"] = compte_rendu.strip()
        if nouvelles == anciennes:
            raise ErreurMetier("Rien n'a changé.")
        r = self.base.consultations.update_one(
            # le filtre sur les anciennes valeurs refuse d'ecraser une correction faite entre-temps
            {"_id": consultation["_id"], "medecin._id": medecin_id, **filtre},
            {"$set": nouvelles, "$push": {"modifications": {"le": datetime.now(), "avant": anciennes}}})
        if r.modified_count == 0:
            raise ErreurMetier("Cette consultation a changé ou n'est pas la vôtre. Rechargez la page.")


    def rdv_du_patient(self, patient_id, a_venir=True, limite=20, statut=None):
        """Sépare les RDV actifs du patient et les RDV passés ou déjà traités."""
        filtre = {"patient._id": patient_id}
        aujourd_hui = jour(date.today())
        if a_venir:
            actifs = ("EN_ATTENTE", "CONFIRME")
            if statut is not None and statut not in actifs:
                return []
            filtre["date"] = {"$gte": aujourd_hui}
            filtre["statut"] = statut if statut is not None else {"$in": list(actifs)}
        else:
            # Les refus et annulations sont visibles même si leur date est future.
            filtre["$or"] = [
                {"date": {"$lt": aujourd_hui}},
                {"statut": {"$in": ["TERMINE", "ABSENT", "ANNULE", "REJETE"]}},
            ]
            if statut is not None:
                filtre["statut"] = statut

        sens = 1 if a_venir else -1
        return list(self.base.rendez_vous.find(filtre).sort([
            ("date", sens), ("heure", sens), ("_id", sens),
        ]).limit(limite))

    def rdv_semaine(self, medecin_id, lundi: date, statuts):
        return list(self.base.rendez_vous.find({
            "medecin._id": medecin_id, "statut": {"$in": statuts},
            "date": {"$gte": jour(lundi), "$lt": jour(lundi + timedelta(days=7))}}).sort([("date", 1), ("heure", 1)]))

    @staticmethod
    def _a_partir_de_maintenant():
        """Filtre : plus tard aujourd'hui, ou un autre jour a venir."""
        aujourd_hui, heure = jour(date.today()), datetime.now().strftime("%H:%M")
        return {"$or": [{"date": aujourd_hui, "heure": {"$gt": heure}}, {"date": {"$gt": aujourd_hui}}]}

    def rdv_en_attente(self, limite=8):
        """Utilise l'index (statut, date, heure)."""
        return list(self.base.rendez_vous.find({"statut": "EN_ATTENTE", **self._a_partir_de_maintenant()})
                    .sort([("date", 1), ("heure", 1)]).limit(limite))

    def nb_en_attente(self):
        return self.base.rendez_vous.count_documents({"statut": "EN_ATTENTE", **self._a_partir_de_maintenant()})
    def chercher_demandes(self, texte="", specialite=None,
                          medecin_id=None, d=None,
                          page=0, taille=8):

        filtre = {
            "statut": "EN_ATTENTE",
            **self._a_partir_de_maintenant()
        }

        if specialite:
            filtre["medecin.specialite"] = specialite

        if medecin_id:
            filtre["medecin._id"] = medecin_id

        if d:
            filtre["date"] = jour(d)

        texte = texte.strip()

        if texte:
            motif = {
                "$regex": re.escape(texte),
                "$options": "i"
            }

            filtre["$and"] = [
                {
                    "$or": [
                        {"patient.nom": motif},
                        {"patient._id": motif},
                        {"_id": motif}
                    ]
                }
            ]

        total = self.base.rendez_vous.count_documents(
            filtre
        )

        # Trier toutes les demandes avant la pagination.
        # Les demandes sans champ priorite ont le même rang que NORMALE.
        pipeline = [
            {"$match": filtre},
            {"$addFields": {
                "_rang_priorite": {"$cond": [
                    {"$eq": ["$priorite", "URGENTE"]}, 0, 1
                ]}
            }},
            {"$sort": {"_rang_priorite": 1, "date": 1, "heure": 1, "_id": 1}},
            {"$skip": page * taille},
            {"$limit": taille},
            {"$project": {"_rang_priorite": 0}},
        ]

        return list(self.base.rendez_vous.aggregate(pipeline)), total
    def rdv_du_jour(self, limite=5):
        return list(self.base.rendez_vous.find({
            "statut": {"$in": ["CONFIRME", "EN_ATTENTE"]}, "date": jour(date.today()),
            "heure": {"$gte": datetime.now().strftime("%H:%M")}}).sort("heure", 1).limit(limite))

    # ------------------------------------------------------------------
    # Medecins et patients
    # ------------------------------------------------------------------
    def medecins(self, specialite=None, actifs=True):
        filtre = {"actif": True} if actifs else {}
        if specialite:
            filtre["specialite"] = specialite
        return list(self.base.medecins.find(filtre).sort("nom", 1))

    def medecin(self, medecin_id):
        return self.base.medecins.find_one({"_id": medecin_id})

    def ajouter_medecin(self, nom, specialite, telephone, experience):
        """Cree le medecin et ses agendas des 60 prochains jours dans une transaction."""
        if not nom.strip():
            raise ErreurMetier("Le nom est obligatoire.")
        id_ = f"M{self._numero('medecins'):02d}"
        nom = nom.strip() if nom.strip().lower().startswith("dr") else f"Dr. {nom.strip()}"
        jours = [date.today() + timedelta(days=i) for i in range(61)]
        agendas = [{"_id": f"{id_}_{d.isoformat()}", "medecin_id": id_, "date": jour(d),
                    "creneaux": [{"heure": h, "libre": True} for h in creneaux_du_jour(d)]}
                   for d in jours if creneaux_du_jour(d)]

        def operations(session):
            self.base.medecins.insert_one({"_id": id_, "nom": nom, "specialite": specialite, "telephone": telephone,
                                           "experience": experience, "actif": True}, session=session)
            self.base.agendas.insert_many(agendas, session=session)
        with self.client.start_session() as session:
            session.with_transaction(operations)
        return id_

    def changer_activite(self, medecin_id, actif):
        self.base.medecins.update_one({"_id": medecin_id}, {"$set": {"actif": actif}})

    def patient(self, patient_id):
        return self.base.patients.find_one({"_id": patient_id})

    def chercher_patients(self, texte="", sexe=None, page=0, taille=8):
        """Recherche par nom ou par numero (P00001). Renvoie (page de patients, total)."""
        filtre = {"sexe": sexe} if sexe else {}
        texte = texte.strip()
        if texte:
            motif = {"$regex": re.escape(texte), "$options": "i"}
            filtre["$or"] = [{"nom": motif}, {"_id": motif}]
        total = self.base.patients.count_documents(filtre)
        curseur = self.base.patients.find(filtre).sort([("nom", 1), ("_id", 1)]).skip(page * taille).limit(taille)
        return list(curseur), total

    def ajouter_patient(self, nom, sexe, naissance, telephone, ville, allergies):
        if not nom.strip() or not telephone.strip():
            raise ErreurMetier("Le nom et le téléphone sont obligatoires.")
        id_ = f"P{self._numero('patients'):05d}"
        self.base.patients.insert_one({"_id": id_, "nom": nom.strip(), "sexe": sexe, "date_naissance": jour(naissance),
                                       "telephone": telephone.strip(), "email": "", "adresse": "", "ville": ville,
                                       "allergies": allergies})
        return id_

    def modifier_patient(self, patient_id, *, nom, telephone, ville, email, naissance):
        """Modifie la fiche administrative et synchronise le nom dans les RDV."""
        nom, telephone = nom.strip(), telephone.strip()
        ville, email = ville.strip(), email.strip()

        if not nom or not telephone:
            raise ErreurMetier("Le nom et le téléphone sont obligatoires.")
        if not re.fullmatch(r"\+?[0-9 ().-]+", telephone):
            raise ErreurMetier("Le numéro de téléphone n'est pas valide.")
        nb_chiffres = sum(ch.isdigit() for ch in telephone)
        if not 7 <= nb_chiffres <= 15:
            raise ErreurMetier("Le téléphone doit contenir entre 7 et 15 chiffres.")
        if email and not re.fullmatch(r"[^\s@]+@[^\s@.]+(?:\.[^\s@.]+)+", email):
            raise ErreurMetier("L'adresse email n'est pas valide.")
        if isinstance(naissance, datetime):
            naissance = naissance.date()
        if not isinstance(naissance, date) or naissance > date.today():
            raise ErreurMetier("Veuillez saisir une date de naissance valide.")

        modifications = {
            "nom": nom,
            "telephone": telephone,
            "ville": ville,
            "email": email,
            "date_naissance": jour(naissance),
        }

        def operations(session):
            patient = self.base.patients.find_one({"_id": patient_id}, session=session)
            if not patient:
                raise ErreurMetier("Patient introuvable.")

            self.base.patients.update_one(
                {"_id": patient_id}, {"$set": modifications}, session=session
            )

            # Le modèle contient une référence étendue {_id, nom} dans chaque RDV.
            # Synchroniser les noms existants sans changer les statuts ou les créneaux.
            if patient.get("nom") != nom:
                self.base.rendez_vous.update_many(
                    {"patient._id": patient_id, "patient.nom": {"$ne": nom}},
                    {"$set": {"patient.nom": nom}}, session=session
                )

        with self.client.start_session() as session:
            session.with_transaction(operations)

    # ------------------------------------------------------------------
    # Statistiques (agregations)
    # ------------------------------------------------------------------
    def totaux(self):
        return {"patients": self.base.patients.estimated_document_count(),
                "medecins": self.base.medecins.count_documents({"actif": True}),
                "rdv_jour": self.base.rendez_vous.count_documents({"date": jour(date.today()), "statut": {"$nin": ["ANNULE", "REJETE"]}}),
                "consultations": self.base.consultations.estimated_document_count()}

    def absences_par_medecin(self):
        return list(self.base.rendez_vous.aggregate([
            {"$match": {"statut": {"$in": ["TERMINE", "ABSENT"]}}},
            {"$group": {"_id": "$medecin.nom", "total": {"$sum": 1},
                        "absents": {"$sum": {"$cond": [{"$eq": ["$statut", "ABSENT"]}, 1, 0]}}}},
            {"$project": {"_id": 0, "medecin": "$_id", "total": 1, "absents": 1,
                          "taux": {"$round": [{"$multiply": [100, {"$divide": ["$absents", "$total"]}]}, 1]}}},
            {"$sort": {"taux": -1}}]))

    def top_medicaments(self, n=10):
        return list(self.base.consultations.aggregate([
            {"$unwind": "$medicaments"},
            {"$group": {"_id": "$medicaments.nom", "nombre": {"$sum": 1}}},
            {"$sort": {"nombre": -1}}, {"$limit": n},
            {"$project": {"_id": 0, "medicament": "$_id", "nombre": 1}}]))

    def remplissage_par_medecin(self, nb_jours=30):
        debut = jour(date.today())
        return list(self.base.agendas.aggregate([
            {"$match": {"date": {"$gte": debut, "$lt": debut + timedelta(days=nb_jours)}}},
            {"$unwind": "$creneaux"},
            {"$group": {"_id": "$medecin_id", "total": {"$sum": 1},
                        "pris": {"$sum": {"$cond": ["$creneaux.libre", 0, 1]}}}},
            {"$lookup": {"from": "medecins", "localField": "_id", "foreignField": "_id", "as": "m"}},
            {"$unwind": "$m"},
            {"$project": {"_id": 0, "medecin": "$m.nom",
                          "taux": {"$round": [{"$multiply": [100, {"$divide": ["$pris", "$total"]}]}, 1]}}},
            {"$sort": {"taux": -1}}]))

    # ------------------------------------------------------------------
    # Etat de la base (page Base de donnees de l'administrateur)
    # ------------------------------------------------------------------
    def etat_replica_set(self):
        s = self.client.admin.command("replSetGetStatus")
        return [{"serveur": m["name"], "etat": m["stateStr"]} for m in s["members"]]

    def etat_collections(self):
        lignes = []
        for nom in ["medecins", "patients", "agendas", "rendez_vous", "consultations"]:
            s = self.base.command("collStats", nom)
            lignes.append({"collection": nom, "documents": s["count"], "taille": s["size"] / 1048576,
                           "index": [i["name"] for i in self.base[nom].list_indexes()]})
        return lignes

    def _numero(self, nom):
        """Numero suivant : $inc est atomique, deux utilisateurs n'ont jamais le meme."""
        return self.base.compteurs.find_one_and_update({"_id": nom}, {"$inc": {"valeur": 1}}, return_document=True)["valeur"]
