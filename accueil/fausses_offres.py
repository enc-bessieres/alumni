"""
Fausses offres d'emploi et de stage pour le développement (issue #69). Jamais de données réelles.

Toutes les offres ont une adresse de contact en @exemple.test : c'est ce qui permet à
charger_donnees_dev de les retrouver et de les effacer sans toucher aux offres créées à la main.
"""

from datetime import timedelta

from django.utils import timezone

from offres.models import Offre

NOMBRE_OFFRES_PAR_DEFAUT = 30  # plus que la page de la liste (25) : on voit la pagination

DOMAINE = "exemple.test"

# (titre, organisation, lieu, type de contrat, expérience, rémunération)
MODELES = [
    ("Développeur web junior", "Atelier Numérique", "Paris", "CDI", "debutant", "30-35 k€"),
    ("Alternance en comptabilité", "Cabinet Test", "Lyon", "Alternance", "debutant", ""),
    ("Stage en gestion de paie", "Société Exemple", "Nantes", "Stage", "debutant", "< 15k €"),
    ("Technicien support informatique", "Réseaux et Cie", "Lille", "CDD", "1-3", "25-30 k€"),
    ("Responsable administratif", "Association Test", "Bordeaux", "CDI", "3+", "35-40 k€"),
    ("Assistant de gestion", "Entreprise Démo", "Marseille", "Autre", "1-3", ""),
]

# Surtout des offres publiées, pour que la liste soit remplie, et un exemple de chaque autre statut.
STATUTS = [
    Offre.Statut.PUBLIEE,
    Offre.Statut.PUBLIEE,
    Offre.Statut.PUBLIEE,
    Offre.Statut.EN_ATTENTE,
    Offre.Statut.PUBLIEE,
    Offre.Statut.REFUSEE,
    Offre.Statut.PUBLIEE,
    Offre.Statut.POURVUE,
]


def generer_offres(nombre=NOMBRE_OFFRES_PAR_DEFAUT):
    """
    Une liste de `nombre` dictionnaires, un par offre. Le type de contrat est donné par son nom
    (« CDI ») et le secteur par un numéro : la commande les relie aux vrais référentiels.
    """
    aujourd_hui = timezone.localdate()
    offres = []
    for i in range(nombre):
        titre, organisation, lieu, contrat, experience, remuneration = MODELES[i % len(MODELES)]
        if i % 3 == 0:
            date_limite = None  # une offre sur trois n'a pas de date limite
        elif i % 5 == 0:
            date_limite = aujourd_hui - timedelta(days=10)  # déjà dépassée : masquée de la liste
        else:
            date_limite = aujourd_hui + timedelta(days=7 * (i % 8 + 1))
        offres.append(
            {
                "titre": f"{titre} ({i + 1})",
                "organisation": organisation,
                "lieu": lieu,
                "type_de_contrat": contrat,
                "secteur_numero": i,
                "description": (
                    f"<p>Offre de démonstration n° {i + 1}.</p>"
                    "<ul><li>Missions : À COMPLÉTER</li><li>Profil : À COMPLÉTER</li></ul>"
                ),
                "remuneration": remuneration,
                "experience": experience,
                "date_limite": date_limite,
                "email_contact": f"recrutement.{i + 1}@{DOMAINE}",
                "lien_candidature": f"https://{DOMAINE}/offre/{i + 1}" if i % 4 == 0 else "",
                "statut": STATUTS[i % len(STATUTS)],
            }
        )
    return offres
