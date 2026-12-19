"""
La recherche de l'en-tête : un mot, et les réponses de toutes les rubriques sur une page.
Chaque rubrique est interrogée par sa propre règle de visibilité (annuaire, offres publiées,
groupes validés…) : la recherche ne montre rien que la rubrique ne montrerait pas.
"""

from django.db.models import Q
from django.shortcuts import render
from django.urls import reverse
from django.utils import timezone
from django.utils.http import urlencode
from django.views.decorators.http import require_GET

from blog.models import Article
from entreprises.views import cle, entreprises
from evenements.models import Evenement
from groupes.views import groupes_valides
from membres.droits import reserve_aux_membres_valides
from membres.views import filtrer, membres_de_l_annuaire
from offres.views import offres_publiees
from ressources.models import Ressource

# Nombre de réponses montrées par rubrique ; le lien « Tout voir » mène à la rubrique.
PAR_RUBRIQUE = 5


def contient(mots, *champs):
    """Chaque mot doit se trouver dans un des champs, sans tenir compte des accents."""
    condition = Q()
    for mot in mots:
        un_des_champs = Q()
        for champ in champs:
            un_des_champs |= Q(**{f"{champ}__unaccent__icontains": mot})
        condition &= un_des_champs
    return condition


def rubriques(membre, q):
    """Les réponses de chaque rubrique : (titre, adresse de « Tout voir », nombre, réponses)."""
    mots = q.split()
    membres = filtrer(membres_de_l_annuaire(), {"q": q}).order_by("nom", "prenom")
    societes = sorted(
        (e for e in entreprises() if cle(q) and cle(q) in e["slug"]),
        key=lambda e: (-e["nb_membres"], e["nom"]),
    )
    trouvees = [
        ("Membres", "membres:annuaire", membres),
        ("Entreprises", "entreprises:liste", societes),
        (
            "Emplois & stages",
            "offres:liste",
            offres_publiees().filter(contient(mots, "titre", "organisation", "lieu")),
        ),
        (
            "Événements à venir",
            "evenements:liste",
            Evenement.objects.filter(
                contient(mots, "titre", "lieu"), publie=True, date_debut__gte=timezone.now()
            ).order_by("date_debut"),
        ),
        ("Groupes", "groupes:liste", groupes_valides(membre).filter(contient(mots, "nom"))),
        (
            "Actualités",
            "blog:liste",
            Article.objects.filter(
                contient(mots, "titre", "resume"), statut=Article.Statut.PUBLIE
            ).order_by("-publie_le"),
        ),
        (
            "Ressources",
            "ressources:liste",
            Ressource.objects.filter(contient(mots, "titre", "description"), publiee=True),
        ),
    ]
    resultat = []
    for titre, adresse, reponses in trouvees:
        nombre = len(reponses) if isinstance(reponses, list) else reponses.count()
        if nombre:
            resultat.append(
                {
                    "titre": titre,
                    "sorte": adresse.split(":")[0],
                    "tout_voir": f"{reverse(adresse)}?{urlencode({'q': q})}",
                    "nombre": nombre,
                    "reponses": list(reponses[:PAR_RUBRIQUE]),
                }
            )
    return resultat


@require_GET
@reserve_aux_membres_valides
def recherche(request):
    q = " ".join(request.GET.get("q", "").split())[:100]
    # Une seule lettre trouverait tout le monde : on attend deux caractères.
    trouvees = rubriques(request.user, q) if len(q) >= 2 else []
    contexte = {"q": q, "rubriques": trouvees, "total": sum(r["nombre"] for r in trouvees)}
    return render(request, "recherche/recherche.html", contexte)
