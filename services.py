"""BACKEND : toutes les operations MongoDB de l'application (E3, E5, E7).
L'interface (app.py et vues/) appelle ces fonctions et ne parle jamais directement a MongoDB.
"""
import re
from datetime import date, datetime, timedelta

from connexion import NOM_BASE, jour, ouvrir_client
from schema import creneaux_du_jour


class ErreurMetier(Exception):
    """Erreur a afficher telle quelle a l'utilisateur."""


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

    def agenda_du_jour(self, medecin_id, d: date):
        """A3. Agenda du jour : le nom du patient est deja dans le rendez-vous.
        Le $lookup sert seulement a ajouter ses allergies et son telephone."""
        return list(self.base.rendez_vous.aggregate([
            {"$match": {"medecin._id": medecin_id, "date": jour(d), "statut": {"$ne": "ANNULE"}}},
            {"$sort": {"heure": 1}},
            {"$lookup": {"from": "patients", "localField": "patient._id", "foreignField": "_id", "as": "fiche"}},
            {"$unwind": "$fiche"},
            {"$project": {"heure": 1, "motif": 1, "statut": 1, "patient": 1, "medecin": 1, "date": 1,
                          "telephone": "$fiche.telephone", "allergies": "$fiche.allergies"}},
        ]))

    def historique_patient(self, patient_id, limite=200):
        """A4. Historique des consultations d'un patient, la plus recente en premier."""
        return list(self.base.consultations.find({"patient_id": patient_id}).sort("date", -1).limit(limite))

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
    def annuler_rdv(self, rdv_id):
        """TRANSACTION : annuler le rendez-vous ET liberer le creneau."""
        def operations(session):
            rdv = self.base.rendez_vous.find_one_and_update(
                {"_id": rdv_id, "statut": {"$in": ["EN_ATTENTE", "CONFIRME"]}},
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

    def marquer_absent(self, rdv_id):
        r = self.base.rendez_vous.update_one({"_id": rdv_id, "statut": {"$in": ["EN_ATTENTE", "CONFIRME"]},
                                              "date": {"$lte": jour(date.today())}}, {"$set": {"statut": "ABSENT"}})
        if r.modified_count == 0:
            raise ErreurMetier("Impossible de marquer ce rendez-vous comme absent.")

    def terminer_consultation(self, rdv_id, diagnostic, medicaments, notes):
        """TRANSACTION : passer le rendez-vous a TERMINE ET creer la consultation."""
        if not diagnostic.strip():
            raise ErreurMetier("Le diagnostic est obligatoire.")

        def operations(session):
            rdv = self.base.rendez_vous.find_one_and_update(
                {"_id": rdv_id, "statut": {"$in": ["EN_ATTENTE", "CONFIRME"]}, "date": {"$lte": jour(date.today())}},
                {"$set": {"statut": "TERMINE"}}, session=session)
            if not rdv:
                raise ErreurMetier("Cette consultation est déjà terminée ou n'a pas encore eu lieu.")
            self.base.consultations.insert_one({
                "rdv_id": rdv_id, "patient_id": rdv["patient"]["_id"],
                "medecin": {"_id": rdv["medecin"]["_id"], "nom": rdv["medecin"]["nom"]},
                "specialite": rdv["medecin"]["specialite"], "date": rdv["date"],
                "diagnostic": diagnostic.strip(), "medicaments": medicaments, "notes": notes.strip()}, session=session)
        with self.client.start_session() as session:
            session.with_transaction(operations)

    def rdv_du_patient(self, patient_id, a_venir=True, limite=20):
        filtre = {"patient._id": patient_id}
        filtre["date"] = {"$gte": jour(date.today())} if a_venir else {"$lt": jour(date.today())}
        if a_venir:
            filtre["statut"] = {"$in": ["EN_ATTENTE", "CONFIRME"]}
        sens = 1 if a_venir else -1
        return list(self.base.rendez_vous.find(filtre).sort([("date", sens), ("heure", sens)]).limit(limite))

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
                "rdv_jour": self.base.rendez_vous.count_documents({"date": jour(date.today()), "statut": {"$ne": "ANNULE"}}),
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
