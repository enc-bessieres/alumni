from pathlib import Path

from django.contrib import messages
from django.db.models import Count, F, Q
from django.http import FileResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.cache import patch_vary_headers
from django.views.decorators.http import require_GET, require_http_methods

from membres.droits import reserve_aux_membres_valides

from .forms import Proposition
from .models import Categorie, Ressource


def ressources_publiees():
    return Ressource.objects.filter(publiee=True).select_related("categorie")


@require_GET
@reserve_aux_membres_valides
def liste(request):
    """
    Les ressources publiées, filtrables par catégorie (?categorie=) et par mots (?q=). Les
    filtres sont dans l'adresse : une recherche se partage par un lien. HTMX ne redemande que
    la liste.
    """
    ressources = ressources_publiees()
    q = request.GET.get("q", "").strip()[:100]
    for mot in q.split():
        ressources = ressources.filter(
            Q(titre__unaccent__icontains=mot) | Q(description__unaccent__icontains=mot)
        )
    # Les nombres des pastilles suivent la recherche, pas la catégorie choisie.
    trouvees = ressources
    numero = request.GET.get("categorie", "")
    categorie = Categorie.objects.filter(pk=numero).first() if numero.isdigit() else None
    if categorie:
        ressources = ressources.filter(categorie=categorie)
    categories = Categorie.objects.annotate(
        nombre=Count("ressources", filter=Q(ressources__in=trouvees))
    ).filter(nombre__gt=0)
    # Un regroupement fait oublier le tri du modèle : on le redemande.
    categories = categories.order_by("ordre", "nom")
    # La mise en avant ne s'affiche que sur la page d'arrivée, sans filtre.
    ressources = list(ressources)
    avec_une = not q and not categorie
    contexte = {
        "ressources": ressources,
        "a_la_une": [r for r in ressources if r.a_la_une] if avec_une else [],
        "autres": [r for r in ressources if not (avec_une and r.a_la_une)],
        "categories": categories,
        "categorie": categorie,
        "q": q,
        "total": trouvees.count(),
    }
    partiel = (
        "HX-Request" in request.headers and "HX-History-Restore-Request" not in request.headers
    )
    gabarit = "ressources/_liste.html" if partiel else "ressources/liste.html"
    reponse = render(request, gabarit, contexte)
    patch_vary_headers(reponse, ["HX-Request"])
    return reponse


@require_GET
@reserve_aux_membres_valides
def ouvrir(request, pk):
    """Compte la consultation, puis envoie vers le lien ou le document."""
    ressource = get_object_or_404(ressources_publiees(), pk=pk)
    # F() : deux membres qui ouvrent en même temps comptent bien pour deux.
    Ressource.objects.filter(pk=pk).update(consultations=F("consultations") + 1)
    if ressource.fichier:
        # Le document est envoyé par cette vue, donc seulement à un membre validé : son adresse
        # directe (/media/ressources/…) est fermée par le serveur (deploiement/Caddyfile).
        nom = Path(ressource.fichier.name).name
        return FileResponse(ressource.fichier.open("rb"), filename=nom)
    return redirect(ressource.lien)


@require_http_methods(["GET", "POST"])
@reserve_aux_membres_valides
def proposer(request):
    """Un membre validé propose un lien : il n'est publié qu'après vérification par l'école."""
    formulaire = Proposition(request.POST or None)
    if request.method == "POST" and formulaire.is_valid():
        ressource = formulaire.save(commit=False)
        ressource.proposee_par = request.user
        ressource.publiee = False
        ressource.save()
        messages.success(
            request, "Merci ! Votre proposition sera publiée après vérification par l'école."
        )
        return redirect("ressources:liste")
    contexte = {"formulaire": formulaire, "categories_existent": Categorie.objects.exists()}
    return render(request, "ressources/proposer.html", contexte)
