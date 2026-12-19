from django.http import HttpResponse
from django.shortcuts import render
from django.views.decorators.http import require_GET

from blog.models import Article
from membres.completude import completude
from membres.droits import est_membre_valide
from membres.models import Membre
from membres.views import membres_de_l_annuaire
from mentorat.views import mentors_visibles
from referentiels.models import Diplome, Formation

from .pour_vous import pour_vous


@require_GET
def index(request):
    """Page d'accueil du site."""
    chiffres = {
        # Une formation importée peut ne pas avoir de promo (#84) : le vide n'est pas une promo.
        "promos": Formation.objects.exclude(promo=None).values("promo").distinct().count(),
        "diplomes": Diplome.objects.count(),
        # Un compte importé jamais activé (#85) n'est pas encore un membre du réseau.
        "membres": Membre.objects.filter(
            statut_inscription=Membre.StatutInscription.VALIDEE,
            is_active=True,
            compte_active=True,
        ).count(),
    }
    a_la_une = Article.objects.filter(statut=Article.Statut.PUBLIE).order_by("-publie_le")[:3]
    derniers_inscrits = []
    nb_mentors = None
    if est_membre_valide(request.user):
        derniers_inscrits = membres_de_l_annuaire().order_by("-cree_le")[:6]
        nb_mentors = mentors_visibles().count()
    return render(
        request,
        "accueil/index.html",
        {
            "chiffres": chiffres,
            "a_la_une": a_la_une,
            "derniers_inscrits": derniers_inscrits,
            "nb_mentors": nb_mentors,
            "completude": completude(request.user),
            "pour_vous": pour_vous(request.user) if est_membre_valide(request.user) else None,
        },
    )


@require_GET
def sante(request):
    """Répond « ok » : sert à vérifier que l'application tourne."""
    return HttpResponse("ok", content_type="text/plain")
