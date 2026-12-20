from django.http import Http404
from django.shortcuts import render
from django.views.decorators.http import require_GET

from .chiffres import SEUIL_DIPLOME, SEUIL_LIGNE, debouches, diplomes


@require_GET
def liste(request):
    """Page publique : les diplômes dont on sait ce que deviennent les anciens."""
    return render(request, "debouches/liste.html", {"diplomes": diplomes(), "seuil": SEUIL_DIPLOME})


@require_GET
def detail(request, adresse):
    """Page publique d'un diplôme. Aucun nom de membre : des nombres et des exemples."""
    diplome = next((d for d in diplomes() if d.adresse == adresse), None)
    if diplome is None:
        raise Http404
    contexte = {"diplome": diplome, "chiffres": debouches(diplome), "seuil": SEUIL_LIGNE}
    return render(request, "debouches/detail.html", contexte)
