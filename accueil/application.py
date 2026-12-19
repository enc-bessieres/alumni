"""
L'application installable (PWA) : le service worker et la page « hors ligne ».

Le service worker doit être servi depuis la racine du site (/sw.js) pour agir sur toutes les
pages : un fichier de /static/ ne le pourrait pas. Il ne garde en mémoire que la page « hors
ligne » et sa feuille de style, jamais une page de membre (règle 5).
"""

from django.shortcuts import render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET


@require_GET
@never_cache  # le navigateur doit toujours redemander la dernière version
def service_worker(request):
    return render(request, "accueil/sw.js", content_type="text/javascript; charset=utf-8")


@require_GET
def hors_ligne(request):
    """Affichée par le service worker quand le téléphone n'a pas de réseau."""
    return render(request, "accueil/hors_ligne.html")
