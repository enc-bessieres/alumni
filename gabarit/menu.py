"""Le menu du site, défini à un seul endroit.

Le gabarit l'affiche deux fois : dans l'en-tête sur ordinateur,
et dans la barre du bas sur mobile (les 4 premières entrées, puis « Plus »).

Quand un domaine livre sa vraie page, il remplace ici le nom d'adresse
provisoire (par exemple « gabarit:annuaire ») par le sien.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Entree:
    libelle: str
    nom_url: str
    # Libellé de la barre du bas sur mobile, quand le libellé complet n'y tient pas.
    libelle_court: str = ""
    # Les pages regroupées sous cette entrée : un sous-menu au survol sur ordinateur, des lignes
    # de « Plus » sur mobile. L'entrée elle-même mène à nom_url.
    sous: tuple["Entree", ...] = ()


MENU = [
    Entree("Accueil", "accueil:index"),
    # Le fil (posts, articles, événements) : la page où l'on revient chaque jour, donc la
    # deuxième entrée, visible dans la barre du bas sur mobile. « Actualités » reste le blog.
    Entree("Fil d'actualité", "fil:fil", libelle_court="Fil"),
    Entree("Annuaire", "membres:annuaire"),
    # Deux façons de s'entraider sous une seule entrée : dix entrées ne tiennent pas sur une ligne.
    Entree(
        "Mentorat",
        "mentorat:liste",
        sous=(
            Entree("Mentorat", "mentorat:liste"),
            Entree("Coup de main", "entraide:liste"),
        ),
    ),
    Entree("Groupes", "groupes:liste"),
    Entree("Actualités", "blog:liste"),
    Entree("Emplois & stages", "offres:liste"),
    Entree("Événements", "evenements:liste"),
    Entree("Ressources", "ressources:liste"),
]

# Nombre d'entrées dans la barre du bas sur mobile ; les autres vont dans « Plus ».
NB_ENTREES_MOBILE = 4


@dataclass(frozen=True)
class LienDuPied:
    libelle: str
    slug: str


# Liens du pied de page vers les pages libres de Marie-Dominique (issue #12).
# Chaque slug est celui d'une page créée par sa migration « pages de départ ».
PIED_DE_PAGE = [
    LienDuPied("À propos", "a-propos"),
    LienDuPied("Mentions légales", "mentions-legales"),
    LienDuPied("CGU", "cgu"),
    LienDuPied("Politique de confidentialité", "confidentialite"),
    LienDuPied("Charte du mentorat", "charte-du-mentorat"),
]
