"""Mes alertes d'offres : la liste, la création, la suppression."""

from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods, require_POST

from membres.droits import reserve_aux_membres_valides

from .alertes import ALERTES_PAR_MEMBRE
from .forms import AlerteForm
from .models import Alerte


@require_http_methods(["GET", "POST"])
@reserve_aux_membres_valides
def alertes(request):
    """Mes alertes, et le formulaire pour en créer une. ?q=…&contrat=…&lieu=… le préremplit."""
    miennes = request.user.alertes_offres.select_related("contrat")
    if request.method == "POST":
        formulaire = AlerteForm(request.POST)
        if miennes.count() >= ALERTES_PAR_MEMBRE:
            messages.error(request, f"Vous avez déjà {ALERTES_PAR_MEMBRE} alertes.")
        elif formulaire.is_valid():
            alerte = formulaire.save(commit=False)
            alerte.membre = request.user
            alerte.save()
            messages.success(request, f"Alerte créée : {alerte.resume}.")
            return redirect("offres:alertes")
    else:
        formulaire = AlerteForm(initial=request.GET.dict())
    contexte = {"formulaire": formulaire, "alertes": miennes, "maximum": ALERTES_PAR_MEMBRE}
    return render(request, "offres/alertes.html", contexte)


@require_POST
@reserve_aux_membres_valides
def supprimer_alerte(request, pk):
    # Seulement les siennes : l'alerte d'un autre est introuvable.
    get_object_or_404(Alerte, pk=pk, membre=request.user).delete()
    messages.success(request, "Alerte supprimée.")
    return redirect("offres:alertes")
