from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import get_object_or_404, render
from django.utils import timezone
from django.utils.cache import patch_vary_headers
from django.views.decorators.http import require_GET

from membres.droits import reserve_aux_membres_valides

from .forms import FiltresOffres
from .models import Offre

OFFRES_PAR_PAGE = 25


def offres_publiees():
    """Les offres visibles : publiées, et dont la date limite n'est pas dépassée."""
    aujourd_hui = timezone.localdate()
    return (
        Offre.objects.filter(statut=Offre.Statut.PUBLIEE)
        .filter(Q(date_limite__isnull=True) | Q(date_limite__gte=aujourd_hui))
        .select_related("type_de_contrat", "secteur")
    )


def filtrer(offres, filtres):
    """Applique la recherche et les filtres (des valeurs déjà validées par le formulaire)."""
    # Chaque mot doit se trouver dans le titre ou l'organisation, sans tenir compte des accents
    # ni des majuscules : « developpeur » trouve « Développeur web ».
    for mot in filtres.get("q", "").split():
        offres = offres.filter(
            Q(titre__unaccent__icontains=mot) | Q(organisation__unaccent__icontains=mot)
        )
    if filtres.get("contrat"):
        offres = offres.filter(type_de_contrat=filtres["contrat"])
    if filtres.get("lieu"):
        offres = offres.filter(lieu__unaccent__icontains=filtres["lieu"])
    return offres


@require_GET
@reserve_aux_membres_valides
def liste(request):
    formulaire = FiltresOffres(request.GET)
    # Une valeur invalide est ignorée : on garde seulement les filtres valides.
    formulaire.is_valid()
    offres = filtrer(offres_publiees(), formulaire.cleaned_data)
    page = Paginator(offres, OFFRES_PAR_PAGE).get_page(request.GET.get("page"))

    # Les liens de pagination gardent les filtres : ?q=…&lieu=…&page=
    parametres = request.GET.copy()
    parametres.pop("page", None)
    lien_page = f"?{parametres.urlencode()}&page=" if parametres else "?page="
    contexte = {"formulaire": formulaire, "page": page, "lien_page": lien_page}

    # HTMX ne redemande que la liste ; un retour arrière du navigateur redemande la page entière.
    partiel = (
        "HX-Request" in request.headers and "HX-History-Restore-Request" not in request.headers
    )
    gabarit = "offres/_resultats.html" if partiel else "offres/liste.html"
    reponse = render(request, gabarit, contexte)
    patch_vary_headers(reponse, ["HX-Request"])
    return reponse


@require_GET
@reserve_aux_membres_valides
def detail(request, pk):
    offre = get_object_or_404(offres_publiees(), pk=pk)
    return render(request, "offres/detail.html", {"offre": offre})
