"""
Fabrique de FAUX événements pour le développement et les démos.

Aucune donnée réelle : titres factices explicites, dates calculées dynamiquement
par rapport au moment de génération, et identifiants dédiés pour ne jamais toucher
aux événements créés à la main.
"""

from datetime import timedelta

from django.utils import timezone
from django.utils.text import slugify

NOMBRE_A_VENIR = 6
NOMBRE_PASSES = 6
NOMBRE_EVENEMENTS_PAR_DEFAUT = NOMBRE_A_VENIR + NOMBRE_PASSES


def generer_evenements(reference=None):
    """
    Renvoie 6 événements à venir et 6 événements passés (12 au total),
    sous forme de dictionnaires prêts à être chargés par `charger_donnees_dev`.
    """
    maintenant = reference or timezone.now()
    evenements = []

    for index in range(1, NOMBRE_A_VENIR + 1):
        titre = f"Soirée alumni (exemple {index})"
        date_debut = maintenant + timedelta(days=index * 7, hours=18)
        date_fin = date_debut + timedelta(hours=3)
        evenements.append(
            {
                "titre": titre,
                "slug": slugify(titre),
                "description": (
                    f"<p>Événement factice à venir numéro {index} pour le développement.</p>"
                ),
                "date_debut": date_debut,
                "date_fin": date_fin,
                "lieu": f"Campus Bessières — Salle {index}",
                "places": 40 + index * 5,
                "publie": True,
                "est_faux_evenement": True,
            }
        )

    for offset in range(1, NOMBRE_PASSES + 1):
        numero = NOMBRE_A_VENIR + offset
        titre = f"Atelier alumni (exemple {numero})"
        date_debut = maintenant - timedelta(days=offset * 14, hours=19)
        date_fin = date_debut + timedelta(hours=2)
        evenements.append(
            {
                "titre": titre,
                "slug": slugify(titre),
                "description": (
                    f"<p>Événement factice passé numéro {numero} pour le développement.</p>"
                ),
                "date_debut": date_debut,
                "date_fin": date_fin,
                "lieu": "Paris — Espace Alumni",
                "places": 30 + offset * 5,
                "publie": True,
                "est_faux_evenement": True,
            }
        )

    return evenements
