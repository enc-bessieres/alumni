"""
Des groupes d'exemple pour le développement et la recette (commande charger_donnees_dev),
marqués « (exemple) » et peuplés de faux membres. Les vrais groupes viendront des membres.
"""

from fil.models import Post

from .models import Adhesion, Groupe

MARQUE = " (exemple)"
EXEMPLES = [
    ("Anciens du BTS SIO", "bleu", "Le réseau des développeurs et des administrateurs.", 14),
    ("Alumni à Lyon", "orange", "Pour se retrouver entre anciens installés à Lyon.", 6),
    ("Entrepreneurs", "vert", "Créer ou reprendre une entreprise : questions et entraide.", 9),
    ("Expertise comptable", "bordeaux", "DCG, DSCG, stage et premiers postes en cabinet.", 11),
]


def creer_exemples(faux_membres):
    """Remplace les groupes d'exemple et y inscrit des faux membres. Renvoie leur nombre."""
    Groupe.objects.filter(nom__endswith=MARQUE).delete()
    membres = list(faux_membres.order_by("pk")[:40])
    for rang, (nom, couleur, description, effectif) in enumerate(EXEMPLES):
        groupe = Groupe.objects.create(
            nom=nom + MARQUE,
            couleur=couleur,
            description=description,
            statut=Groupe.Statut.VALIDE,
        )
        # Un départ différent par groupe : les groupes n'ont pas tous les mêmes membres.
        inscrits = membres[rang * 7 :][:effectif]
        Adhesion.objects.bulk_create(
            Adhesion(groupe=groupe, membre=membre, animateur=(place == 0))
            for place, membre in enumerate(inscrits)
        )
        if inscrits:
            Post.objects.create(
                auteur=inscrits[0],
                groupe=groupe,
                texte="Bienvenue dans le groupe ! Présentez-vous en quelques mots." + MARQUE,
            )
    return len(EXEMPLES)
