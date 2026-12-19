"""
Des villes d'exemple pour le développement et la recette (commande charger_donnees_dev) : deux
faux membres sur trois reçoivent une ville, et les coordonnées sont posées ici, sans appel au
réseau. Les villes sont réelles, les membres sont faux.
"""

from .models import Ville

# nom, latitude, longitude, poids (Paris et sa région pèsent plus, comme dans la réalité)
VILLES = [
    ("Paris", 48.8566, 2.3522, 14),
    ("Saint-Denis", 48.9362, 2.3574, 3),
    ("Versailles", 48.8049, 2.1204, 2),
    ("Lyon", 45.7640, 4.8357, 4),
    ("Marseille", 43.2965, 5.3698, 3),
    ("Toulouse", 43.6047, 1.4442, 3),
    ("Bordeaux", 44.8378, -0.5792, 3),
    ("Nantes", 47.2184, -1.5536, 2),
    ("Lille", 50.6292, 3.0573, 2),
    ("Strasbourg", 48.5734, 7.7521, 2),
    ("Rennes", 48.1173, -1.6778, 1),
    ("Montpellier", 43.6108, 3.8767, 1),
    ("Nice", 43.7102, 7.2620, 1),
    ("Clermont-Ferrand", 45.7772, 3.0870, 1),
]


def creer_exemples(faux_membres):
    """Renvoie le nombre de membres qui ont reçu une ville."""
    for nom, latitude, longitude, _ in VILLES:
        Ville.objects.update_or_create(
            nom=nom, defaults={"latitude": latitude, "longitude": longitude}
        )
    tirage = [nom for nom, _, _, poids in VILLES for _ in range(poids)]
    membres = list(faux_membres.order_by("pk"))
    for rang, membre in enumerate(membres):
        # Un membre sur trois ne dit pas où il vit. 11 : premier avec la taille du tirage,
        # pour que toutes les villes sortent.
        membre.localisation = "" if rang % 3 == 2 else tirage[(rang * 11) % len(tirage)]
    faux_membres.model.objects.bulk_update(membres, ["localisation"], batch_size=500)
    return sum(1 for membre in membres if membre.localisation)
