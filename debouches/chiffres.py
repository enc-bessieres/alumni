"""
« Que deviennent nos anciens ? » : pour chaque diplôme, les secteurs, les entreprises et les
métiers des anciens, d'après les parcours qu'ils ont renseignés.

Ces pages sont publiques. Elles ne montrent donc que des nombres et des noms d'entreprise ou de
métier, jamais un membre (règle 5), et seulement à partir de seuils : un diplôme n'a de page
qu'avec SEUIL_DIPLOME anciens en poste, et un nombre n'est affiché qu'à partir de SEUIL_LIGNE
personnes. Seuls les membres de l'annuaire sont comptés : celui qui s'en est retiré n'apparaît
nulle part, pas même dans un total.
"""

from collections import Counter

from django.utils.text import slugify

from membres.models import Experience
from membres.views import membres_de_l_annuaire
from referentiels.models import Diplome, Formation

SEUIL_DIPLOME = 5
SEUIL_LIGNE = 3
LIGNES = 8
EXEMPLES = 12


def barres(compteur, total):
    """Les lignes les plus fréquentes, au-dessus du seuil : [{"nom", "n", "part", "largeur"}]."""
    retenues = [(nom, n) for nom, n in compteur.most_common(LIGNES) if n >= SEUIL_LIGNE]
    plus_grand = max((n for _, n in retenues), default=0)
    return [
        {
            "nom": nom,
            "n": n,
            "part": round(100 * n / total),
            "largeur": round(100 * n / plus_grand),
        }
        for nom, n in retenues
    ]


def exemples(textes):
    """Des noms sans nombre, les plus cités d'abord. « Société Générale » = « societe generale »."""
    compteur, noms = Counter(), {}
    for texte in textes:
        cle = slugify(texte)
        if cle:
            compteur[cle] += 1
            noms.setdefault(cle, texte.strip())
    return [noms[cle] for cle, _ in compteur.most_common(EXEMPLES)]


def anciens_par_diplome():
    """{diplôme: nombre d'anciens en poste}, pour les membres de l'annuaire."""
    en_poste = Experience.objects.filter(fin=None).values("membre")
    paires = (
        Formation.objects.filter(membre__in=membres_de_l_annuaire())
        .filter(membre__in=en_poste)
        .values_list("diplome_id", "membre_id")
        .distinct()
    )
    return Counter(diplome for diplome, _ in paires)


def diplomes():
    """Les diplômes qui ont une page, par niveau puis par nom, avec leur nombre d'anciens."""
    nombres = anciens_par_diplome()
    resultat = []
    for diplome in Diplome.objects.select_related("niveau").order_by("niveau__nom", "nom"):
        if nombres[diplome.pk] >= SEUIL_DIPLOME:
            diplome.nb_anciens = nombres[diplome.pk]
            diplome.adresse = slugify(diplome.nom)
            resultat.append(diplome)
    return resultat


def debouches(diplome):
    """Ce que deviennent les anciens de ce diplôme, ou None en dessous du seuil."""
    anciens = membres_de_l_annuaire().filter(formations__diplome=diplome).distinct()
    postes = list(
        Experience.objects.filter(membre__in=anciens, fin=None).values_list(
            "membre_id", "intitule", "organisation", "lieu"
        )
    )
    en_poste = {membre for membre, *_ in postes}
    total = len(en_poste)
    if total < SEUIL_DIPLOME:
        return None
    secteurs = Counter(
        anciens.filter(pk__in=en_poste, secteur__isnull=False).values_list(
            "secteur__nom", flat=True
        )
    )
    # Une personne compte une fois par ville, même avec deux postes au même endroit.
    villes = Counter()
    for _, ville in {(membre, lieu.strip().title()) for membre, _, _, lieu in postes}:
        if ville:
            villes[ville] += 1
    autres = Counter(
        Formation.objects.filter(membre__in=en_poste)
        .exclude(diplome=diplome)
        .values_list("diplome__nom", "membre_id")
        .distinct()
        .values_list("diplome__nom", flat=True)
    )
    return {
        "total": total,
        "secteurs": barres(secteurs, total),
        "villes": barres(villes, total),
        "autres_diplomes": barres(autres, total),
        "metiers": exemples(intitule for _, intitule, _, _ in postes),
        "entreprises": exemples(organisation for _, _, organisation, _ in postes),
    }
