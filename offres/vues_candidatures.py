import logging
from smtplib import SMTPException

from django.contrib import messages
from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_GET, require_http_methods

from membres.droits import reserve_aux_membres_valides

from .candidatures import CandidatureForm, envoyer_au_contact, offres_ouvertes
from .models import Candidature

logger = logging.getLogger(__name__)


@require_http_methods(["GET", "POST"])
@reserve_aux_membres_valides
def postuler(request, pk):
    # Une offre expirée, pourvue ou pas encore publiée donne une 404.
    offre = get_object_or_404(offres_ouvertes(), pk=pk)
    if Candidature.objects.filter(offre=offre, membre=request.user).exists():
        messages.info(request, "Vous avez déjà postulé à cette offre.")
        return redirect("offres:mes_candidatures")

    formulaire = CandidatureForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and formulaire.is_valid():
        candidature = formulaire.save(commit=False)
        candidature.offre = offre
        candidature.membre = request.user
        try:
            # Si l'e-mail ne part pas, la candidature n'est pas gardée : le membre peut réessayer.
            with transaction.atomic():
                candidature.save()
                envoyer_au_contact(candidature)
        except IntegrityError:  # deux envois simultanés : la base n'en garde qu'un
            messages.info(request, "Vous avez déjà postulé à cette offre.")
            return redirect("offres:mes_candidatures")
        except (SMTPException, OSError):
            logger.exception("Candidature non envoyée pour l'offre %s", offre.pk)
            messages.error(request, "L'envoi a échoué. Réessayez dans quelques minutes.")
        else:
            messages.success(request, "Votre candidature est envoyée.")
            return redirect("offres:mes_candidatures")
    return render(request, "offres/postuler.html", {"offre": offre, "formulaire": formulaire})


@require_GET
@reserve_aux_membres_valides
def mes_candidatures(request):
    contexte = {
        "envoyees": request.user.candidatures.select_related("offre"),
        # Seulement les candidatures reçues sur les offres dont on est l'auteur.
        "recues": Candidature.objects.filter(offre__auteur=request.user).select_related(
            "offre", "membre"
        ),
    }
    return render(request, "offres/mes_candidatures.html", contexte)
