"""
Le profil guidé : ce qu'il reste à un membre pour que sa fiche serve aux autres. Affiché sur
l'accueil et sur la page Profil tant que le profil n'est pas complet (membres/_completude.html).
"""

from django.urls import reverse


def completude(membre):
    """Les étapes du profil, faites ou non, et le pourcentage. None pour un visiteur."""
    if not membre.is_authenticated:
        return None
    profil = reverse("membres:profil")
    etapes = [
        ("Ajouter votre photo", bool(membre.photo), reverse("membres:photo")),
        ("Indiquer où vous vivez", bool(membre.localisation), profil),
        ("Choisir votre secteur d'activité", membre.secteur_id is not None, profil),
        ("Ajouter un poste, un stage ou une alternance", membre.experiences.exists(), profil),
    ]
    faites = sum(1 for _, fait, _ in etapes if fait)
    return {
        "etapes": [
            {"libelle": libelle, "fait": fait, "lien": lien} for libelle, fait, lien in etapes
        ],
        "pourcentage": round(100 * faites / len(etapes)),
        "complet": faites == len(etapes),
        # La prochaine chose à faire : le bouton de la carte y mène.
        "suivante": next(
            ({"libelle": libelle, "lien": lien} for libelle, fait, lien in etapes if not fait), None
        ),
    }
