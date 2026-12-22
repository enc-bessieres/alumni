from django.contrib.auth.decorators import permission_required
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_POST

from membres.droits import reserve_aux_membres_valides

from .envoi import avancement, envoyer_un_lot, membres_joignables, preparer, texte
from .forms import EnvoiForm
from .models import Envoi

PERMISSION = "envois.envoyer_un_message_groupe"


@require_GET
@reserve_aux_membres_valides
@permission_required(PERMISSION, raise_exception=True)
def liste(request):
    envois = [(envoi, avancement(envoi)) for envoi in Envoi.objects.select_related("auteur")]
    return render(request, "envois/liste.html", {"envois": envois})


@reserve_aux_membres_valides
@permission_required(PERMISSION, raise_exception=True)
def nouveau(request):
    """Écrire, vérifier à combien de membres on écrit et ce qu'ils liront, puis envoyer."""
    formulaire = EnvoiForm(request.POST or None)
    apercu = None
    if request.method == "POST" and formulaire.is_valid():
        nombre = membres_joignables(formulaire.filtres()).count()
        if request.POST.get("action") == "envoyer" and nombre:
            envoi = formulaire.enregistrer(request.user)
            preparer(envoi, formulaire.filtres())
            return redirect(f"{envoi.get_absolute_url()}?lancer=1")
        brouillon = Envoi(objet=formulaire.cleaned_data["objet"], message=request.POST["message"])
        apercu = {
            "nombre": nombre,
            "cible": formulaire.cible(),
            "objet": brouillon.objet,
            "texte": texte(brouillon, request.user),
        }
    return render(request, "envois/nouveau.html", {"formulaire": formulaire, "apercu": apercu})


@require_GET
@reserve_aux_membres_valides
@permission_required(PERMISSION, raise_exception=True)
def detail(request, pk):
    envoi = get_object_or_404(Envoi, pk=pk)
    contexte = {"envoi": envoi, "en_cours": "lancer" in request.GET, "panne": False}
    return render(request, "envois/detail.html", contexte | avancement(envoi))


@require_POST
@reserve_aux_membres_valides
@permission_required(PERMISSION, raise_exception=True)
def lot(request, pk):
    """Envoie le lot suivant. La page rappelle cette vue tant qu'il reste des e-mails."""
    envoi = get_object_or_404(Envoi, pk=pk)
    reussi = envoyer_un_lot(envoi)
    contexte = {"envoi": envoi, "en_cours": reussi, "panne": not reussi}
    return render(request, "envois/_avancement.html", contexte | avancement(envoi))
