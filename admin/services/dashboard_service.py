from collections import defaultdict
from services import Clinique


class DashboardService:
    """Prépare les données du tableau de bord Admin."""

    def __init__(self, clinique=None):
        self.clinique = clinique or Clinique()

    def get_statistics(self):
        return self.clinique.totaux()

    def get_monthly_consultations(self):
        rows = self.clinique.consultations_par_specialite_et_mois(
            nb_mois=12
        )

        monthly = defaultdict(int)

        for row in rows:
            mois = row.get("mois")
            nombre = row.get("nombre", 0)

            if mois:
                monthly[mois] += nombre

        return [
            {"mois": mois, "consultations": monthly[mois]}
            for mois in sorted(monthly)
        ]

    def get_speciality_distribution(self):
        rows = self.clinique.consultations_par_specialite_et_mois(
            nb_mois=12
        )

        specialities = defaultdict(int)

        for row in rows:
            specialite = row.get("specialite") or "Non spécifiée"
            specialities[specialite] += row.get("nombre", 0)

        return [
            {"specialite": name, "consultations": total}
            for name, total in sorted(
                specialities.items(),
                key=lambda item: item[1],
                reverse=True
            )
        ]

    def get_today_appointments(self):
        return self.clinique.rdv_du_jour(limite=8)

    def get_pending_appointments(self):
        return self.clinique.rdv_en_attente(limite=8)

    def get_dashboard_data(self):
        return {
            "statistics": self.get_statistics(),
            "monthly_consultations": self.get_monthly_consultations(),
            "speciality_distribution": self.get_speciality_distribution(),
            "today_appointments": self.get_today_appointments(),
            "pending_appointments": self.get_pending_appointments(),
        }