from django.shortcuts import get_object_or_404, render
from django.utils import timezone

from membres.droits import reserve_aux_membres_valides

from .models import Evenement


@reserve_aux_membres_valides
def liste(request):
    maintenant = timezone.now()
    evenements_publies = Evenement.objects.filter(publie=True).select_related("organisateur")
    evenements_a_venir = evenements_publies.filter(date_debut__gte=maintenant).order_by(
        "date_debut"
    )
    evenements_passes = evenements_publies.filter(date_debut__lt=maintenant).order_by("-date_debut")
    return render(
        request,
        "evenements/liste.html",
        {
            "evenements_a_venir": evenements_a_venir,
            "evenements_passes": evenements_passes,
        },
    )


@reserve_aux_membres_valides
def detail(request, slug):
    evenement = get_object_or_404(
        Evenement.objects.select_related("organisateur"),
        slug=slug,
        publie=True,
    )
    return render(request, "evenements/detail.html", {"evenement": evenement})
