"""BACKEND : toutes les operations MongoDB de l'application (E3, E5, E7).
L'interface (app.py et vues/) appelle ces fonctions et ne parle jamais directement a MongoDB.
"""
import hashlib
import os
import re
from datetime import date, datetime, timedelta

import os

from bson import ObjectId
from gridfs import GridFS

from connexion import NOM_BASE, jour, ouvrir_client
from sms import notifier, notifier_en_fond
from schema import creneaux_du_jour
from controle import proteger
from permissions import ErreurMetier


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


@proteger
class Clinique:
    def __init__(self, client=None):
        self.client = client or ouvrir_client()
        self.base = self.client[NOM_BASE]

    # ------------------------------------------------------------------
    # Les 5 acces du sujet
    # ------------------------------------------------------------------
    def prevenir(self, rdv_id, evenement):
        """Site + email + SMS au patient et au medecin. Un echec d'envoi n'annule jamais l'operation."""
        try:
            r = self.base.rendez_vous.find_one({"_id": rdv_id})
            quand = f"le {r['date']:%d/%m/%Y} à {r['heure']}"
            for role, col, texte in (
                    ("patient", self.base.patients, f"CliniqueFlow : votre rendez-vous avec {r['medecin']['nom']} {quand} est {evenement}."),
                    ("medecin", self.base.medecins, f"CliniqueFlow : le rendez-vous de {r['patient']['nom']} {quand} est {evenement}.")):
                personne = col.find_one({"_id": r[role]["_id"]})
                if personne:
                    notifier(self.base, f"rdv-{rdv_id}-{role}-{datetime.now():%Y%m%d%H%M%S%f}", personne, texte)
        except Exception as err:   # la reservation est deja enregistree
            print("Notification non envoyee :", err)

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
        self.journaliser(f"Nouveau rendez-vous : {patient['nom']} avec {medecin['nom']}", "event")
        self.prevenir(rdv["_id"], "en attente de confirmation" if statut == "EN_ATTENTE" else "confirmé")
        attente = statut == "EN_ATTENTE"
        notifier_en_fond(self.base, "demande" if attente else "rdv_nouveau", rdv["_id"],
                         f"{patient['nom']} avec {medecin['nom']}, le {d:%d/%m/%Y} à {heure}",
                         evenement_bis="rdv_nouveau" if attente else None)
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
        self.prevenir(rdv_id, "annulé")
        r = self.base.rendez_vous.find_one({"_id": rdv_id})
        notifier_en_fond(self.base, "rdv_annule", rdv_id,
                         f"{r['patient']['nom']} avec {r['medecin']['nom']}, le {r['date']:%d/%m/%Y} à {r['heure']}")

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
        self.prevenir(rdv_id, "confirmé")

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

    def prochains_rdv(self, limite=2):
        """Les prochains rendez-vous (confirmes ou en attente), tous medecins confondus."""
        filtre = {"statut": {"$in": ["CONFIRME", "EN_ATTENTE"]}, **self._a_partir_de_maintenant()}
        return list(self.base.rendez_vous.find(filtre).sort([("date", 1), ("heure", 1)]).limit(limite))

    def taches_du_jour(self):
        """(texte, fait, total) : calcule a partir des donnees du jour."""
        auj = jour(date.today())
        rdv = lambda statuts: self.base.rendez_vous.count_documents({"date": auj, "statut": {"$in": statuts}})
        nouveaux = self.base.patients.distinct("_id", {"date_ajout": {"$gte": auj}})
        vus = self.base.consultations.distinct("patient_id", {"patient_id": {"$in": nouveaux}})
        return [("Valider les demandes de rendez-vous", rdv(["CONFIRME", "TERMINE", "ABSENT"]),
                 rdv(["EN_ATTENTE", "CONFIRME", "TERMINE", "ABSENT"])),
                ("Mettre à jour les comptes rendus", rdv(["TERMINE"]), rdv(["CONFIRME", "TERMINE"])),
                ("Consulter les nouveaux patients", len(vus), len(nouveaux))]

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

    def ajouter_medecin(self, nom, specialite, telephone, experience, email="", cin=""):
        """Cree le medecin et ses agendas des 60 prochains jours dans une transaction."""
        if not nom.strip():
            raise ErreurMetier("Le nom est obligatoire.")
        if self.base.specialites.find_one({"_id": specialite, "actif": False}):
            raise ErreurMetier("Cette spécialité est désactivée.")
        id_ = f"M{self._numero('medecins'):02d}"
        nom = nom.strip() if nom.strip().lower().startswith("dr") else f"Dr. {nom.strip()}"
        jours = [date.today() + timedelta(days=i) for i in range(61)]
        agendas = [{"_id": f"{id_}_{d.isoformat()}", "medecin_id": id_, "date": jour(d),
                    "creneaux": [{"heure": h, "libre": True} for h in creneaux_du_jour(d)]}
                   for d in jours if creneaux_du_jour(d)]

        def operations(session):
            self.base.medecins.insert_one({"_id": id_, "nom": nom, "specialite": specialite, "telephone": telephone,
                                           "experience": experience, "actif": True, "email": email.strip(), "cin": cin.strip().upper(), "date_ajout": datetime.now()}, session=session)
            self.base.agendas.insert_many(agendas, session=session)
        with self.client.start_session() as session:
            session.with_transaction(operations)
        self.journaliser(f"Nouveau médecin ajouté : {nom}", "stethoscope")
        return id_

    def changer_activite(self, medecin_id, actif):
        self.base.medecins.update_one({"_id": medecin_id}, {"$set": {"actif": actif}})
        self.journaliser(f"Médecin {'réactivé' if actif else 'désactivé'} : {self.medecin(medecin_id)['nom']}", "settings")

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

    def ajouter_patient(self, nom, sexe, naissance, telephone, ville, allergies, cin="", email=""):
        if not nom.strip() or not telephone.strip():
            raise ErreurMetier("Le nom et le téléphone sont obligatoires.")
        id_ = f"P{self._numero('patients'):05d}"
        self.base.patients.insert_one({"_id": id_, "nom": nom.strip(), "sexe": sexe, "date_naissance": jour(naissance),
                                       "telephone": telephone.strip(), "email": email.strip(), "cin": cin.strip().upper(), "adresse": "", "ville": ville,
                                       "allergies": allergies, "date_ajout": datetime.now()})
        self.journaliser(f"Nouveau patient inscrit : {nom.strip()}", "person_add")
        notifier_en_fond(self.base, "patient_nouveau", id_, f"{nom.strip()} (dossier {id_})")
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

    # ------------------------------------------------------------------
    # Tableau de bord, activites et notifications de l'administrateur
    # ------------------------------------------------------------------
    def journaliser(self, texte, icone):
        self.base.activites.insert_one({"texte": texte, "icone": icone, "date": datetime.now()})

    def activites(self, limite=4):
        return list(self.base.activites.find().sort("date", -1).limit(limite))

    def non_lues(self, compte_id):
        vu = (self.base.comptes.find_one({"_id": compte_id}) or {}).get("vu_le")
        return self.base.activites.count_documents({"date": {"$gt": vu}} if vu else {})

    def marquer_lu(self, compte_id):
        self.base.comptes.update_one({"_id": compte_id}, {"$set": {"vu_le": datetime.now()}})

    def utilisateurs(self, limite=100):
        roles = list(self.base.comptes.find({}, {"hash": 0, "sel": 0}).sort("date_ajout", -1).limit(limite))
        for u in roles:
            fiche = (self.medecin(u["_id"]) if u.get("role") == "Médecin" else
                     self.patient(u["_id"]) if u.get("role", "Patient") == "Patient" else None)
            u["nom"] = fiche["nom"] if fiche else u.get("nom") or u["_id"].capitalize()
            u["actif"] = u.get("actif", True) and (fiche.get("actif", True) if fiche else True)
        return roles

    def enregistrer_rapport(self, genre, du: date, au: date, format_, lignes):
        self.base.rapports.insert_one({"genre": genre, "du": jour(du), "au": jour(au), "format": format_,
                                       "lignes": lignes, "date": datetime.now()})

    def rapports_generes(self, limite=5):
        return list(self.base.rapports.find().sort("date", -1).limit(limite))

    def lignes_rapport(self, genre, du: date, au: date):
        """Texte d'un rapport PDF sur la periode [du, au] ; genre "global" = tout."""
        periode = {"$gte": jour(du), "$lt": jour(au) + timedelta(days=1)}
        lignes = [f"Période : du {du:%d/%m/%Y} au {au:%d/%m/%Y}"]

        def compter(collection, champ, titre):
            lignes.extend(["", titre])
            res = list(self.base[collection].aggregate([
                {"$match": {"date": periode}}, {"$group": {"_id": f"${champ}", "n": {"$sum": 1}}}, {"$sort": {"n": -1}}]))
            lignes.extend([f"  {x['_id'] or 'Non renseigné'} : {x['n']}" for x in res] or ["  Aucune donnée."])

        def lister(collection, texte):
            total = self.base[collection].count_documents({"date": periode})
            lignes.extend(["", f"Liste ({min(total, 300)} sur {total})"])
            lignes.extend(texte(x) for x in self.base[collection].find({"date": periode}).sort("date", 1).limit(300))

        if genre in ("rdv", "global"):
            compter("rendez_vous", "statut", "Rendez-vous par statut")
        if genre == "rdv":
            lister("rendez_vous", lambda r: f"{r['date']:%d/%m/%Y} {r.get('heure', '')} - {r['patient']['nom']} - "
                                            f"{r['medecin']['nom']} - {r['statut']}")
        if genre in ("consultations", "global"):
            compter("consultations", "specialite", "Consultations par spécialité")
        if genre == "consultations":
            lister("consultations", lambda x: f"{x['date']:%d/%m/%Y} - {x['patient_id']} - {x.get('medecin', {}).get('nom', '')}"
                                              f" - {x.get('diagnostic', '')}")
        if genre in ("patients", "global"):
            nouveaux = {"date_ajout": periode}
            lignes.extend(["", "Patients", f"  Total inscrits : {self.base.patients.count_documents({})}",
                           f"  Ajoutés sur la période : {self.base.patients.count_documents(nouveaux)}"])
            if genre == "patients":
                lignes.extend(f"  {p['_id']} - {p['nom']} - {p.get('ville', '')}"
                              for p in self.base.patients.find(nouveaux).limit(300))
        if genre in ("activite", "global"):
            compter("rendez_vous", "medecin.specialite", "Rendez-vous par spécialité")
            compter("rendez_vous", "medecin.nom", "Rendez-vous par médecin")
        return lignes

    def rdv_par_jour(self, debut: date):
        return list(self.base.rendez_vous.aggregate([
            {"$match": {"date": {"$gte": jour(debut), "$lte": jour(date.today())}}},
            {"$group": {"_id": "$date", "nombre": {"$sum": 1}}}]))

    def rdv_par_specialite(self):
        return list(self.base.rendez_vous.aggregate([
            {"$group": {"_id": "$medecin.specialite", "nombre": {"$sum": 1}}}, {"$sort": {"nombre": -1}}]))

    def variation(self, collection):
        """% entre les 30 derniers jours et les 30 precedents (None si rien a comparer)."""
        fin = jour(date.today()) + timedelta(days=1)
        milieu, debut = fin - timedelta(days=30), fin - timedelta(days=60)
        n = lambda a, b: self.base[collection].count_documents({"date": {"$gte": a, "$lt": b}})
        avant = n(debut, milieu)
        return round(100 * (n(milieu, fin) - avant) / avant) if avant else None

    # ------------------------------------------------------------------
    # Page "Gestion des patients"
    # ------------------------------------------------------------------
    def _ids_rdv(self, debut, fin=None):
        """Patients ayant au moins un rendez-vous (non annule) dans la periode."""
        periode = {"$gte": debut, **({"$lt": fin} if fin else {})}
        return self.base.rendez_vous.distinct("patient._id", {"date": periode, "statut": {"$ne": "ANNULE"}})

    def stats_patients(self):
        """Actif = un rendez-vous (non annule) depuis 12 mois ou a venir ; sinon inactif."""
        auj = datetime.now()
        compter = self.base.patients.count_documents
        mois = jour(date.today()).replace(day=1)
        mois_avant = (mois - timedelta(days=1)).replace(day=1)
        total, total_avant = compter({}), compter({"date_ajout": {"$lt": auj - timedelta(days=30)}})
        actifs = len(self._ids_rdv(jour(date.today()) - timedelta(days=365)))
        actifs_avant = len(self._ids_rdv(jour(date.today()) - timedelta(days=395), jour(date.today()) - timedelta(days=30)))
        nouveaux = compter({"date_ajout": {"$gte": mois}})
        nouveaux_avant = compter({"date_ajout": {"$gte": mois_avant, "$lt": mois}})
        pct = lambda a, b: round(100 * (a - b) / b) if b else None
        return {"total": total, "v_total": self.croissance("patients"), "actifs": actifs,
                "v_actifs": pct(actifs, actifs_avant), "inactifs": total - actifs,
                "v_inactifs": pct(total - actifs, total_avant - actifs_avant),
                "nouveaux": nouveaux, "v_nouveaux": pct(nouveaux, nouveaux_avant)}

    def liste_patients(self, texte="", statut=None, tri="date", page=0, taille=5):
        actifs = self._ids_rdv(jour(date.today()) - timedelta(days=365))
        conditions = []
        if statut:
            conditions.append({"_id": {"$in" if statut == "Actif" else "$nin": actifs}})
        texte = texte.strip()
        if texte:
            motif = {"$regex": re.escape(texte), "$options": "i"}
            ou = [{"nom": motif}, {"cin": motif}, {"_id": motif}, {"telephone": motif}]
            chiffres = re.sub(r"[ +.-]", "", texte)
            if chiffres.isdigit() and len(chiffres) > 3:           # 0612... retrouve +212 6 12...
                ou.append({"telephone": {"$regex": r"\s*".join(chiffres.removeprefix("0"))}})
            conditions.append({"$or": ou})
        filtre = {"$and": conditions} if conditions else {}
        ordre = {"date": ("date_ajout", -1), "nom": ("nom", 1), "age": ("date_naissance", 1)}[tri]
        total = self.base.patients.count_documents(filtre)
        liste = list(self.base.patients.find(filtre).sort([ordre, ("_id", 1)]).skip(page * taille).limit(taille))
        ensemble = set(actifs)
        for p in liste:
            p["statut"] = "Actif" if p["_id"] in ensemble else "Inactif"
        return liste, total

    def modifier_patient(self, id_, nom, sexe, naissance, telephone, ville, cin, email):
        if not nom.strip() or not telephone.strip():
            raise ErreurMetier("Le nom et le téléphone sont obligatoires.")
        self.base.patients.update_one({"_id": id_}, {"$set": {
            "nom": nom.strip(), "sexe": sexe, "date_naissance": jour(naissance), "telephone": telephone.strip(),
            "ville": ville, "cin": cin.strip().upper(), "email": email.strip()}})
        # le nom est recopie dans les rendez-vous (reference etendue)
        self.base.rendez_vous.update_many({"patient._id": id_}, {"$set": {"patient.nom": nom.strip()}})
        self.journaliser(f"Fiche patient modifiée : {nom.strip()}", "settings")

    def supprimer_patient(self, id_):
        if (self.base.rendez_vous.count_documents({"patient._id": id_}, limit=1)
                or self.base.consultations.count_documents({"patient_id": id_}, limit=1)):
            raise ErreurMetier("Ce patient a un historique médical : il ne peut pas être supprimé.")
        p = self.patient(id_)
        self.base.patients.delete_one({"_id": id_})
        self.base.comptes.delete_one({"_id": id_})
        self.journaliser(f"Patient supprimé : {p['nom']}", "settings")

    # ------------------------------------------------------------------
    # Page "Gestion des medecins"
    # ------------------------------------------------------------------
    def stats_medecins(self):
        debut = date.today().replace(day=1)
        suivant = (debut + timedelta(days=32)).replace(day=1)
        avant = (debut - timedelta(days=1)).replace(day=1)
        rdv = lambda a, b: self.base.rendez_vous.count_documents(
            {"date": {"$gte": jour(a), "$lt": jour(b)}, "statut": {"$ne": "ANNULE"}})
        mois, ancien = rdv(debut, suivant), rdv(avant, debut)
        return {"total": self.base.medecins.count_documents({}),
                "specialites": len(self.base.medecins.distinct("specialite")), "rdv_mois": mois,
                "v_rdv": round(100 * (mois - ancien) / ancien) if ancien else None,
                "consultations": self.base.consultations.estimated_document_count()}

    def liste_medecins(self, texte="", specialite=None, actif=None, page=0, taille=5):
        filtre = {}
        if specialite:
            filtre["specialite"] = specialite
        if actif is not None:
            filtre["actif"] = actif
        if texte.strip():
            motif = {"$regex": re.escape(texte.strip()), "$options": "i"}
            filtre["$or"] = [{"nom": motif}, {"specialite": motif}, {"cin": motif}]
        total = self.base.medecins.count_documents(filtre)
        liste = list(self.base.medecins.find(filtre).sort("_id", 1).skip(page * taille).limit(taille))
        return liste, total

    def modifier_medecin(self, id_, nom, specialite, telephone, experience, email, actif, cin=None):
        nom = nom.strip()
        if not nom:
            raise ErreurMetier("Le nom est obligatoire.")
        self.base.medecins.update_one({"_id": id_}, {"$set": {
            "nom": nom, "specialite": specialite, "telephone": telephone.strip(), "experience": experience,
            "email": email.strip(), "actif": actif, **({} if cin is None else {"cin": cin.strip().upper()})}})
        # copies dans les rendez-vous et consultations ; la specialite passee reste telle quelle
        self.base.rendez_vous.update_many({"medecin._id": id_}, {"$set": {"medecin.nom": nom}})
        self.base.rendez_vous.update_many({"medecin._id": id_, "date": {"$gte": jour(date.today())}},
                                          {"$set": {"medecin.specialite": specialite}})
        self.base.consultations.update_many({"medecin._id": id_}, {"$set": {"medecin.nom": nom}})
        self.journaliser(f"Fiche médecin modifiée : {nom}", "settings")

    def supprimer_medecin(self, id_):
        if (self.base.rendez_vous.count_documents({"medecin._id": id_}, limit=1)
                or self.base.consultations.count_documents({"medecin._id": id_}, limit=1)):
            raise ErreurMetier("Ce médecin a un historique : désactivez-le avec le bouton Modifier.")
        m = self.medecin(id_)
        self.base.agendas.delete_many({"medecin_id": id_})
        self.base.medecins.delete_one({"_id": id_})
        self.base.comptes.delete_one({"_id": id_})
        self.journaliser(f"Médecin supprimé : {m['nom']}", "settings")

    # ------------------------------------------------------------------
    # Page "Gestion des rendez-vous"
    # ------------------------------------------------------------------
    def rdv_par_statut(self):
        return {x["_id"]: x["nombre"] for x in self.base.rendez_vous.aggregate(
            [{"$group": {"_id": "$statut", "nombre": {"$sum": 1}}}])}

    def liste_rdv(self, texte="", medecin_id=None, specialite=None, statut=None, depuis=None, page=0, taille=5):
        filtre = {}
        if medecin_id:
            filtre["medecin._id"] = medecin_id
        if specialite:
            filtre["medecin.specialite"] = specialite
        if statut:
            filtre["statut"] = statut
        if depuis:
            filtre["date"] = {"$gte": jour(depuis)}
        if texte.strip():
            motif = {"$regex": re.escape(texte.strip()), "$options": "i"}
            filtre["$or"] = [{"patient.nom": motif}, {"medecin.nom": motif}]
        total = self.base.rendez_vous.count_documents(filtre)
        sens = 1 if depuis else -1
        return list(self.base.rendez_vous.find(filtre).sort([("date", sens), ("heure", sens), ("_id", 1)])
                    .skip(page * taille).limit(taille)), total

    def deplacer_rdv(self, rdv_id, d: date, heure):
        """TRANSACTION : reserver le nouveau creneau, liberer l'ancien, modifier le rendez-vous."""
        if datetime.strptime(f"{d} {heure}", "%Y-%m-%d %H:%M") < datetime.now():
            raise ErreurMetier("Ce créneau est déjà passé.")

        def operations(session):
            rdv = self.base.rendez_vous.find_one({"_id": rdv_id, "statut": {"$in": ["EN_ATTENTE", "CONFIRME"]}},
                                                 session=session)
            if not rdv:
                raise ErreurMetier("Ce rendez-vous ne peut plus être déplacé.")
            m = rdv["medecin"]["_id"]
            pris = self.base.agendas.update_one(
                {"_id": f"{m}_{d.isoformat()}", "creneaux": {"$elemMatch": {"heure": heure, "libre": True}}},
                {"$set": {"creneaux.$.libre": False}}, session=session)
            if pris.modified_count == 0:
                raise ErreurMetier("Ce créneau n'est plus libre.")
            self.base.agendas.update_one(
                {"_id": f"{m}_{rdv['date'].date().isoformat()}", "creneaux.heure": rdv["heure"]},
                {"$set": {"creneaux.$.libre": True}}, session=session)
            self.base.rendez_vous.update_one({"_id": rdv_id}, {"$set": {"date": jour(d), "heure": heure}},
                                             session=session)
        with self.client.start_session() as session:
            session.with_transaction(operations)
        self.journaliser(f"Rendez-vous déplacé : {rdv_id}", "event")
        self.prevenir(rdv_id, "déplacé")

    def supprimer_rdv(self, rdv_id):
        """Seulement un rendez-vous annule ou manque : son creneau n'est pas lie a une consultation."""
        r = self.base.rendez_vous.delete_one({"_id": rdv_id, "statut": {"$in": ["ANNULE", "ABSENT"]}})
        if r.deleted_count == 0:
            raise ErreurMetier("Un rendez-vous terminé fait partie de l'historique médical.")
        self.journaliser(f"Rendez-vous supprimé : {rdv_id}", "event")

    # ------------------------------------------------------------------
    # Page "Gestion des consultations"
    # ------------------------------------------------------------------
    def stats_consultations(self):
        col = self.base.consultations
        total, en_cours = col.count_documents({}), col.count_documents({"statut": "EN_COURS"})
        return {"total": total, "en_cours": en_cours, "terminees": total - en_cours,
                "patients": len(col.distinct("patient_id")),
                "diagnostics": len([d for d in col.distinct("diagnostic") if d])}

    def liste_consultations(self, texte="", jours=None, specialite=None, statut=None, page=0, taille=5):
        conditions = []
        if jours:
            conditions.append({"date": {"$gte": jour(date.today()) - timedelta(days=jours - 1)}})
        if specialite:
            conditions.append({"specialite": specialite})
        if statut:
            conditions.append({"statut": "EN_COURS" if statut == "EN_COURS" else {"$ne": "EN_COURS"}})
        if texte.strip():
            motif = {"$regex": re.escape(texte.strip()), "$options": "i"}
            conditions.append({"$or": [
                {"patient_id": {"$in": self.base.patients.distinct("_id", {"nom": motif})}},
                {"medecin.nom": motif},
                {"rdv_id": {"$in": self.base.rendez_vous.distinct("_id", {"motif": motif})}}]})
        filtre = {"$and": conditions} if conditions else {}
        total = self.base.consultations.count_documents(filtre)
        liste = list(self.base.consultations.find(filtre).sort([("date", -1), ("_id", -1)])
                     .skip(page * taille).limit(taille))
        for x in liste:
            r = self.base.rendez_vous.find_one({"_id": x.get("rdv_id")}) or {}
            x["motif"], x["heure"] = r.get("motif", ""), r.get("heure", "")
            x["patient"] = self.patient(x["patient_id"]) or {}
        return liste, total

    def rdv_sans_consultation(self, limite=50):
        faits = self.base.consultations.distinct("rdv_id", {"date": {"$gte": jour(date.today()) - timedelta(days=30)}})
        return list(self.base.rendez_vous.find({
            "statut": {"$in": ["CONFIRME", "EN_ATTENTE"]}, "date": {"$lte": jour(date.today())},
            "_id": {"$nin": faits}}).sort([("date", -1), ("heure", -1)]).limit(limite))

    def enregistrer_consultation(self, rdv_id, diagnostic, medicaments, notes, terminee):
        """TRANSACTION : creer ou modifier la consultation ; si terminee, le rendez-vous passe a TERMINE."""
        if terminee and not diagnostic.strip():
            raise ErreurMetier("Le diagnostic est obligatoire pour terminer.")

        def operations(session):
            rdv = self.base.rendez_vous.find_one({"_id": rdv_id}, session=session)
            if not rdv or rdv["statut"] in ("ANNULE", "ABSENT"):
                raise ErreurMetier("Rendez-vous introuvable ou annulé.")
            if rdv["statut"] == "TERMINE" and not terminee:
                raise ErreurMetier("Une consultation terminée ne peut pas repasser en cours.")
            self.base.consultations.update_one({"rdv_id": rdv_id}, {"$set": {
                "rdv_id": rdv_id, "patient_id": rdv["patient"]["_id"],
                "medecin": {"_id": rdv["medecin"]["_id"], "nom": rdv["medecin"]["nom"]},
                "specialite": rdv["medecin"]["specialite"], "date": rdv["date"],
                "diagnostic": diagnostic.strip(), "medicaments": medicaments, "notes": notes.strip(),
                "statut": "TERMINEE" if terminee else "EN_COURS"}}, upsert=True, session=session)
            if terminee:
                self.base.rendez_vous.update_one({"_id": rdv_id}, {"$set": {"statut": "TERMINE"}}, session=session)
        with self.client.start_session() as session:
            session.with_transaction(operations)
        self.journaliser(f"Consultation enregistrée : {rdv_id}", "stethoscope")

    def supprimer_consultation(self, id_):
        self.base.consultations.delete_one({"_id": id_, "statut": "EN_COURS"})
        self.journaliser("Consultation en cours supprimée", "settings")

    # ------------------------------------------------------------------
    # Page "Gestion des utilisateurs"
    # ------------------------------------------------------------------
    def comptes_detailles(self):
        liste = list(self.base.comptes.find({}, {"hash": 0, "sel": 0}).sort([("date_ajout", -1), ("_id", 1)]))
        for u in liste:
            u.setdefault("role", "Patient")
            fiche = (self.medecin(u["_id"]) if u["role"] == "Médecin" else
                     self.patient(u["_id"]) if u["role"] == "Patient" else None) or {}
            u["nom"] = fiche.get("nom") or u.get("nom") or u["_id"].capitalize()
            u["email"] = u.get("email") or fiche.get("email") or ""
            u["actif"] = u.get("actif", True) and fiche.get("actif", True)
        return liste

    @staticmethod
    def _mot_de_passe(mdp):
        if len(mdp) < 8:
            raise ErreurMetier("Le mot de passe doit avoir au moins 8 caractères.")
        sel = os.urandom(16)
        return {"sel": sel, "hash": hashlib.pbkdf2_hmac("sha256", mdp.encode(), sel, 200_000)}

    def creer_utilisateur(self, identifiant, role, mdp, email="", nom=""):
        identifiant = identifiant.strip()
        identifiant = identifiant.upper() if re.fullmatch(r"[pPmM]\d+", identifiant) else identifiant.lower()
        if not identifiant:
            raise ErreurMetier("L'identifiant est obligatoire.")
        if role in ("Admin", "Secrétaire") and re.fullmatch(r"[PM]\d+", identifiant):
            raise ErreurMetier("Cet identifiant est réservé aux patients et aux médecins.")
        if self.base.comptes.find_one({"_id": identifiant}):
            raise ErreurMetier("Ce compte existe déjà.")
        self.base.comptes.insert_one({"_id": identifiant, "role": role, "email": email.strip(), "nom": nom.strip(),
                                      "actif": True, "date_ajout": datetime.now(), **self._mot_de_passe(mdp)})
        self.journaliser(f"Compte créé : {identifiant} ({role})", "person_add")

    def modifier_utilisateur(self, identifiant, email, actif, mdp="", nom="", role=None):
        champs = {"email": email.strip(), "actif": actif}
        if role:
            actuel = self.base.comptes.find_one({"_id": identifiant}, {"role": 1}) or {}
            if actuel.get("role") == "Admin" and role != "Admin":
                self._garder_un_admin(identifiant)
            champs["role"] = role
        if nom.strip():
            champs["nom"] = nom.strip()
        if mdp:
            champs.update(self._mot_de_passe(mdp))
        if not actif:
            self._garder_un_admin(identifiant)
        self.base.comptes.update_one({"_id": identifiant}, {"$set": champs})
        self.journaliser(f"Compte modifié : {identifiant}", "settings")

    def supprimer_utilisateur(self, identifiant):
        self._garder_un_admin(identifiant)
        self.base.comptes.delete_one({"_id": identifiant})
        self.journaliser(f"Compte supprimé : {identifiant}", "settings")

    def _garder_un_admin(self, identifiant):
        u = self.base.comptes.find_one({"_id": identifiant})
        if u and u.get("role") == "Admin" and not self.base.comptes.count_documents(
                {"role": "Admin", "actif": {"$ne": False}, "_id": {"$ne": identifiant}}):
            raise ErreurMetier("Il doit rester au moins un administrateur actif.")

    def croissance(self, collection):
        """% d'ajouts sur les 30 derniers jours (patients, medecins)."""
        total = self.base[collection].count_documents({})
        recents = self.base[collection].count_documents({"date_ajout": {"$gte": datetime.now() - timedelta(days=30)}})
        return round(100 * recents / (total - recents)) if total > recents else 0

    def derniers_rdv(self, statut=None, limite=50):
        return list(self.base.rendez_vous.find({"statut": statut} if statut else {})
                    .sort([("date", -1), ("heure", -1)]).limit(limite))

    def dernieres_consultations(self, limite=50):
        return list(self.base.consultations.find().sort("date", -1).limit(limite))

    def _numero(self, nom):
        """Numero suivant : $inc est atomique, deux utilisateurs n'ont jamais le meme."""
        return self.base.compteurs.find_one_and_update({"_id": nom}, {"$inc": {"valeur": 1}}, return_document=True)["valeur"]
