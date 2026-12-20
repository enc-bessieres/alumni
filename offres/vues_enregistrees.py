"""Mettre une offre de côté, et la retrouver dans « Mes offres enregistrées »."""

from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_POST

from membres.droits import reserve_aux_membres_valides

from .models import Offre
from .views import offres_publiees


@require_POST
@reserve_aux_membres_valides
def enregistrer(request, pk):
    """Le même bouton enregistre l'offre ou la retire de la liste."""
    # Retirer reste possible pour une offre qui n'est plus visible ; enregistrer, non.
    deja = request.user.offres_enregistrees.filter(pk=pk).first()
    if deja:
        request.user.offres_enregistrees.remove(deja)
        messages.success(request, "Offre retirée de vos offres enregistrées.")
        # Depuis « Mes offres enregistrées », on y reste ; depuis l'offre, on y revient.
        if request.POST.get("retour") == "liste":
            return redirect("offres:enregistrees")
        return redirect("offres:detail", pk)
    offre = get_object_or_404(offres_publiees(), pk=pk)
    request.user.offres_enregistrees.add(offre)
    messages.success(request, "Offre enregistrée : retrouvez-la dans « Mes offres enregistrées ».")
    return redirect("offres:detail", pk)


@require_GET
@reserve_aux_membres_valides
def enregistrees(request):
    """Mes offres enregistrées. Une offre pourvue ou expirée reste listée, avec la mention."""
    offres = request.user.offres_enregistrees.select_related("type_de_contrat", "secteur")
    visibles = set(offres_publiees().filter(pk__in=offres).values_list("pk", flat=True))
    offres = list(offres.order_by("-creee_le"))
    for offre in offres:
        offre.visible = offre.pk in visibles
        offre.pourvue = offre.statut == Offre.Statut.POURVUE
    return render(request, "offres/enregistrees.html", {"offres": offres})
