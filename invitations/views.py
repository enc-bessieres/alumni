import logging
from smtplib import SMTPException

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.shortcuts import redirect, render
from django.views.decorators.http import require_http_methods

from membres.droits import reserve_aux_membres_valides

from .envoi import INVITATIONS_PAR_JOUR, inviter, restantes_aujourd_hui
from .forms import InvitationForm

logger = logging.getLogger(__name__)


@require_http_methods(["GET", "POST"])
@reserve_aux_membres_valides
def invitations(request):
    """Inviter quelqu'un par e-mail, et suivre ses invitations : qui a rejoint le réseau."""
    restantes = restantes_aujourd_hui(request.user)
    formulaire = InvitationForm(request.POST or None)
    if request.method == "POST":
        if not restantes:
            messages.error(
                request,
                f"Vous avez envoyé {INVITATIONS_PAR_JOUR} invitations aujourd'hui. "
                "Revenez demain pour les suivantes.",
            )
        elif formulaire.is_valid():
            email = formulaire.cleaned_data["email"]
            try:
                inviter(request.user, email, formulaire.cleaned_data["message"])
            except (SMTPException, OSError):
                logger.exception("Invitation non envoyée")
                messages.error(request, "L'e-mail n'a pas pu partir. Réessayez dans un moment.")
            else:
                # La même phrase que l'e-mail soit parti ou non (voir envoi.py).
                messages.success(
                    request,
                    f"C'est noté pour {email}. Si cette personne n'est pas déjà inscrite ou "
                    "invitée, elle reçoit votre invitation.",
                )
                return redirect("invitations:invitations")
    miennes = list(request.user.invitations.all())
    # « A rejoint le réseau » : l'adresse invitée est aujourd'hui celle d'un compte activé.
    arrives = set(
        get_user_model()
        .objects.filter(email__in=[i.email for i in miennes], compte_active=True)
        .values_list("email", flat=True)
    )
    for invitation in miennes:
        invitation.a_rejoint = invitation.email in arrives
    contexte = {
        "formulaire": formulaire,
        "invitations": miennes,
        "arrives": sum(i.a_rejoint for i in miennes),
        "restantes": restantes,
    }
    return render(request, "invitations/invitations.html", contexte)
