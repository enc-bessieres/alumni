from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.cache import patch_vary_headers
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from membres.droits import reserve_aux_membres_valides

from .forms import FiltresOffres, OffreForm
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
    contexte = {
        "formulaire": formulaire,
        "page": page,
        "lien_page": lien_page,
        # La recherche en cours, pour préremplir « M'alerter des nouvelles offres ».
        "criteres": parametres.urlencode(),
        # Pour marquer d'une étoile, dans la liste, les offres déjà mises de côté.
        "enregistrees": set(request.user.offres_enregistrees.values_list("pk", flat=True)),
    }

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
    enregistree = request.user.offres_enregistrees.filter(pk=pk).exists()
    return render(request, "offres/detail.html", {"offre": offre, "enregistree": enregistree})


@require_http_methods(["GET", "POST"])
@reserve_aux_membres_valides
def deposer(request):
    formulaire = OffreForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and formulaire.is_valid():
        offre = formulaire.save(commit=False)
        # Posés ici, jamais lus dans la requête : on ne publie pas soi-même son offre.
        offre.auteur = request.user
        offre.statut = Offre.Statut.EN_ATTENTE
        offre.save()
        messages.success(request, "Offre enregistrée. Elle sera visible après validation.")
        return redirect("offres:mes_offres")
    contexte = {"formulaire": formulaire, "titre": "Déposer une offre"}
    return render(request, "offres/formulaire.html", contexte)


@require_GET
@reserve_aux_membres_valides
def mes_offres(request):
    offres = Offre.objects.filter(auteur=request.user).select_related("type_de_contrat")
    contexte = {"offres": offres, "aujourd_hui": timezone.localdate()}
    return render(request, "offres/mes_offres.html", contexte)


@require_http_methods(["GET", "POST"])
@reserve_aux_membres_valides
@transaction.atomic
def modifier(request, pk):
    # L'offre d'un autre membre donne une 404 : on ne révèle même pas qu'elle existe.
    # select_for_update : si l'administration la publie au même moment, l'enregistrement
    # ne remet pas l'offre « en attente ».
    offre = get_object_or_404(Offre.objects.select_for_update(), pk=pk, auteur=request.user)
    if offre.statut != Offre.Statut.EN_ATTENTE:
        raise PermissionDenied  # déjà relue par l'administration : elle ne se modifie plus
    formulaire = OffreForm(request.POST if request.method == "POST" else None, instance=offre)
    if request.method == "POST" and formulaire.is_valid():
        formulaire.save()
        messages.success(request, "Votre offre est modifiée.")
        return redirect("offres:mes_offres")
    contexte = {"formulaire": formulaire, "titre": "Modifier mon offre"}
    return render(request, "offres/formulaire.html", contexte)


@require_POST
@reserve_aux_membres_valides
@transaction.atomic
def marquer_pourvue(request, pk):
    offre = get_object_or_404(Offre.objects.select_for_update(), pk=pk, auteur=request.user)
    if offre.statut != Offre.Statut.PUBLIEE:
        raise PermissionDenied
    offre.statut = Offre.Statut.POURVUE
    offre.save(update_fields=["statut"])
    messages.success(request, "Votre offre est marquée comme pourvue.")
    return redirect("offres:mes_offres")
