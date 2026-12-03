from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import get_object_or_404, render
from django.utils import timezone
from django.views.decorators.http import require_GET

from membres.droits import reserve_aux_membres_valides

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


@require_GET
@reserve_aux_membres_valides
def liste(request):
    page = Paginator(offres_publiees(), OFFRES_PAR_PAGE).get_page(request.GET.get("page"))
    return render(request, "offres/liste.html", {"page": page})


@require_GET
@reserve_aux_membres_valides
def detail(request, pk):
    offre = get_object_or_404(offres_publiees(), pk=pk)
    return render(request, "offres/detail.html", {"offre": offre})
