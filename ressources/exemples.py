"""
Des ressources d'exemple pour le développement et la recette (commande charger_donnees_dev).
Ce sont de vrais sites publics, marqués « (exemple) » : l'école mettra les siennes.
"""

from .models import Categorie, Ressource

MARQUE = " (exemple)"
EXEMPLES = [
    (
        "Emploi et carrière",
        "Offres et conseils de l'Apec",
        "https://www.apec.fr/",
        "Offres pour les cadres et les jeunes diplômés, simulateur de salaire, conseils.",
        True,
    ),
    (
        "Emploi et carrière",
        "France Travail",
        "https://www.francetravail.fr/",
        "Offres d'emploi, aides à l'embauche et démarches d'inscription.",
        False,
    ),
    (
        "Études et orientation",
        "Onisep : les métiers et les formations",
        "https://www.onisep.fr/",
        "Fiches métiers et poursuites d'études après un BTS ou une classe préparatoire.",
        False,
    ),
    (
        "Études et orientation",
        "Mon Master",
        "https://www.monmaster.gouv.fr/",
        "La plateforme nationale de candidature en première année de master.",
        False,
    ),
    (
        "Vie de l'école",
        "Le site de l'ENC Bessières",
        "https://www.enc-bessieres.org/",
        "Les formations, l'actualité et les contacts de l'établissement.",
        True,
    ),
]


def creer_exemples():
    """Remplace les ressources d'exemple. Renvoie leur nombre."""
    Ressource.objects.filter(titre__endswith=MARQUE).delete()
    for ordre, nom in enumerate(dict.fromkeys(e[0] for e in EXEMPLES)):
        Categorie.objects.get_or_create(nom=nom, defaults={"ordre": ordre})
    categories = {c.nom: c for c in Categorie.objects.all()}
    for categorie, titre, lien, description, une in EXEMPLES:
        Ressource.objects.create(
            titre=titre + MARQUE,
            categorie=categories[categorie],
            lien=lien,
            description=description,
            publiee=True,
            a_la_une=une,
        )
    return len(EXEMPLES)
