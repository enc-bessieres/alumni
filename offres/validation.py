"""La validation des offres : publier ou refuser, puis prévenir l'auteur par e-mail."""

import logging
from smtplib import SMTPException

from django.core.mail import send_mail
from django.db import transaction
from django.template.loader import render_to_string
from django.urls import reverse

from .alertes import prevenir_les_alertes
from .models import Offre

logger = logging.getLogger(__name__)

Statut = Offre.Statut


def publier_offre(request, offre):
    # Une offre refusée par erreur peut encore être publiée.
    return decider(request, offre, Statut.PUBLIEE, depuis=[Statut.EN_ATTENTE, Statut.REFUSEE])


def refuser_offre(request, offre):
    # Une offre publiée par erreur peut encore être retirée.
    return decider(request, offre, Statut.REFUSEE, depuis=[Statut.EN_ATTENTE, Statut.PUBLIEE])


def decider(request, offre, statut, depuis):
    """
    Change le statut de l'offre et prévient son auteur.
    Renvoie (décision prise, e-mail envoyé).
    """
    with transaction.atomic():
        # L'offre est relue et verrouillée : deux clics simultanés n'envoient qu'un e-mail.
        offre = Offre.objects.select_for_update().get(pk=offre.pk)
        if offre.statut not in depuis:
            return False, False
        offre.statut = statut
        offre.save(update_fields=["statut"])
    if statut == Statut.PUBLIEE:
        prevenir_les_alertes(offre)
    return True, prevenir_auteur(request, offre)


def prevenir_auteur(request, offre):
    """Envoie la décision à l'auteur. Un e-mail en panne n'annule pas la décision."""
    if offre.auteur is None:  # compte supprimé, ou offre créée dans le back-office
        return False
    contexte = {
        "offre": offre,
        "lien": request.build_absolute_uri(reverse("offres:detail", args=[offre.pk])),
    }
    sujet = render_to_string(f"offres/emails/{offre.statut}_sujet.txt", contexte)
    try:
        send_mail(
            subject=" ".join(sujet.split()),  # un sujet tient sur une seule ligne
            message=render_to_string(f"offres/emails/{offre.statut}.txt", contexte),
            from_email=None,  # l'expéditeur par défaut du site
            recipient_list=[offre.auteur.email],
        )
    except (SMTPException, OSError):
        logger.exception("E-mail de décision non envoyé pour l'offre %s", offre.pk)
        return False
    return True
