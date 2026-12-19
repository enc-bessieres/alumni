"""
Des parcours d'exemple pour le développement et la recette (commande charger_donnees_dev) : un
faux membre sur trois reçoit un poste dans une des entreprises des fausses offres, pour que les
pages entreprises ne soient pas vides. Ils partent avec les faux membres, à chaque rechargement.
"""

from membres.models import Experience
from offres.models import Offre

POSTES = ["Comptable", "Chargé de clientèle", "Développeuse", "Assistant de gestion", "Stagiaire"]


def creer_exemples(faux_membres):
    """Renvoie le nombre de postes créés."""
    entreprises = sorted(set(Offre.objects.values_list("organisation", flat=True)))
    if not entreprises:
        return 0
    postes = []
    for rang, membre in enumerate(faux_membres.order_by("pk")[::3]):
        debut = 2015 + rang % 10
        postes.append(
            Experience(
                membre=membre,
                intitule=POSTES[rang % len(POSTES)],
                organisation=entreprises[rang % len(entreprises)],
                debut=debut,
                # Un poste sur quatre est terminé : chaque page a ses deux rubriques.
                fin=debut + 2 if rang % 4 == 0 else None,
            )
        )
    Experience.objects.bulk_create(postes)
    return len(postes)
