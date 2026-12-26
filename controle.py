"""Controle d'acces applique a toutes les operations sensibles de services.Clinique."""
from contextvars import ContextVar
from functools import wraps
from inspect import signature

import audit
from permissions import AccesRefuse, compte_courant, peut

_interne = ContextVar("interne", default=False)   # un appel fait par une operation deja autorisee

REGLES = {
    "patients": {"view": "liste_patients stats_patients", "create": "ajouter_patient",
                 "edit": "modifier_patient", "delete": "supprimer_patient"},
    "medecins": {"view": "liste_medecins stats_medecins", "create": "ajouter_medecin",
                 "edit": "modifier_medecin changer_activite", "delete": "supprimer_medecin"},
    "rendez_vous": {"view": "agenda_du_jour rdv_du_patient rdv_semaine rdv_en_attente nb_en_attente rdv_du_jour "
                            "prochains_rdv taches_du_jour liste_rdv derniers_rdv rdv_par_statut rdv_par_jour "
                            "rdv_par_specialite totaux",
                    "create": "prendre_rdv", "edit": "annuler_rdv confirmer_rdv marquer_absent deplacer_rdv",
                    "delete": "supprimer_rdv"},
    "consultations": {"view": "historique_patient liste_consultations stats_consultations rdv_sans_consultation "
                              "dernieres_consultations",
                      "create": "terminer_consultation enregistrer_consultation",
                      "delete": "supprimer_consultation"},
    "rapports": {"view": "consultations_par_specialite_et_mois absences_par_medecin top_medicaments "
                         "remplissage_par_medecin rapports_generes lignes_rapport",
                 "create": "enregistrer_rapport"},
    "utilisateurs": {"view": "comptes_detailles", "create": "creer_utilisateur",
                     "edit": "modifier_utilisateur", "delete": "supprimer_utilisateur"},
    "parametres": {"view": "activites etat_replica_set etat_collections"},
}


def _refuser():
    raise AccesRefuse("Accès refusé : vous n’avez pas la permission nécessaire.")


def _verifier(clinique, nom, regle, args):
    base = clinique.base
    compte = compte_courant(base)
    if compte is None:                       # script lance hors de l'application
        return
    role, moi = compte.get("role"), compte.get("_id")
    if nom in ("non_lues", "marquer_lu"):
        if args.get("compte_id") != moi:
            _refuser()
        return
    if nom == "patient":
        if not moi:                          # "Activer mon compte", avant connexion
            return
        if role == "Patient":
            if args["patient_id"] != moi:
                _refuser()
        elif not any(peut(base, role, m) for m in ("patients", "rendez_vous", "consultations")):
            _refuser()
        return
    if not moi:
        _refuser()
    if nom == "chercher_patients":
        if role == "Patient" or not (peut(base, role, "patients") or peut(base, role, "rendez_vous", "create")):
            _refuser()
        return
    if not peut(base, role, *regle):
        _refuser()
    if role == "Patient":                    # uniquement ses propres informations
        if "patient_id" in args and args["patient_id"] != moi:
            _refuser()
        if "rdv_id" in args and not base.rendez_vous.find_one({"_id": args["rdv_id"], "patient._id": moi}):
            _refuser()
    if role == "Médecin":                    # uniquement son agenda et ses rendez-vous
        if "medecin_id" in args and nom in ("agenda_du_jour", "rdv_semaine") and args["medecin_id"] != moi:
            _refuser()
        if "rdv_id" in args and not base.rendez_vous.find_one({"_id": args["rdv_id"], "medecin._id": moi}):
            _refuser()
    if nom in ("creer_utilisateur", "modifier_utilisateur"):
        cible = args.get("role")
        if cible and cible not in ("Admin", "Médecin", "Secrétaire", "Patient") \
                and not base.roles.find_one({"_id": cible}):
            raise AccesRefuse("Rôle inconnu.")
        if nom == "modifier_utilisateur" and cible and args["identifiant"] == moi and cible != role:
            raise AccesRefuse("Vous ne pouvez pas modifier votre propre rôle.")


def _proteger(nom, fonction, regle):
    parametres = signature(fonction)

    @wraps(fonction)
    def controlee(self, *args, **kwargs):
        if _interne.get():
            return fonction(self, *args, **kwargs)
        arguments = parametres.bind(self, *args, **kwargs).arguments
        operation = audit.preparer(self.base, nom, arguments) if nom in audit.OPERATIONS else None
        try:
            _verifier(self, nom, regle, arguments)
            jeton = _interne.set(True)
            try:
                resultat = fonction(self, *args, **kwargs)
            finally:
                _interne.reset(jeton)
        except Exception as err:
            audit.terminer(operation, erreur=err)
            raise
        audit.terminer(operation, resultat)
        return resultat
    return controlee


def proteger(classe):
    regles = {nom: (module, action) for module, actions in REGLES.items()
              for action, noms in actions.items() for nom in noms.split()}
    regles.update({nom: None for nom in ("patient", "chercher_patients", "non_lues", "marquer_lu")})
    for nom, regle in regles.items():
        setattr(classe, nom, _proteger(nom, classe.__dict__[nom], regle))
    return classe
