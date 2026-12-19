"""
Les alertes d'offres : à la publication d'une offre, prévenir les membres dont une alerte
y répond. La cloche d'abord, puis un e-mail ; un e-mail en panne n'empêche rien.
"""

import logging
from smtplib import SMTPException

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.mail import send_mass_mail
from django.urls import reverse

from notifications.models import notifier

from .models import Alerte, Offre

logger = logging.getLogger(__name__)

# Au-delà, une alerte de plus n'apporte rien et la page devient illisible.
ALERTES_PAR_MEMBRE = 10


def repond(alerte, offre):
    """L'offre répond-elle aux critères de l'alerte ? La même règle que la liste des offres."""
    from .views import filtrer  # ici : views importe ce module

    criteres = {"q": alerte.q, "contrat": alerte.contrat, "lieu": alerte.lieu}
    return filtrer(Offre.objects.filter(pk=offre.pk), criteres).exists()


def prevenir_les_alertes(offre):
    """Prévient une fois chaque membre concerné, même si plusieurs de ses alertes répondent.

    Renvoie le nombre de membres prévenus. L'auteur de l'offre n'est pas prévenu de la sienne.
    """
    alertes = (
        Alerte.objects.filter(membre__in=membres_actifs())
        .exclude(membre=offre.auteur_id)
        .select_related("membre", "contrat")
    )
    membres = {alerte.membre for alerte in alertes if repond(alerte, offre)}
    adresse = reverse("offres:detail", args=[offre.pk])
    phrase = f"Nouvelle offre pour votre alerte : {offre.titre}, {offre.organisation}."
    for membre in membres:
        notifier(membre, phrase, adresse)
    site = settings.ADRESSE_DU_SITE
    courriers = [
        (
            f"Nouvelle offre : {offre.titre}",
            f"Bonjour {membre.prenom},\n\n"
            f"Une offre répond à l'une de vos alertes :\n\n"
            f"{offre.titre}\n{offre.organisation} · {offre.type_de_contrat} · {offre.lieu}\n"
            f"{site}{adresse}\n\n"
            f"Pour modifier ou supprimer vos alertes : {site}{reverse('offres:alertes')}\n\n"
            "L'équipe Alumni ENC Bessières",
            None,  # DEFAULT_FROM_EMAIL
            [membre.email],
        )
        for membre in membres
    ]
    try:
        send_mass_mail(courriers)
    except (SMTPException, OSError):
        logger.exception("E-mails d'alerte non envoyés pour l'offre %s", offre.pk)
    return len(membres)


def membres_actifs():
    """Les membres validés et actifs. Un membre retiré de l'annuaire garde ses alertes."""
    Membre = get_user_model()
    return Membre.objects.filter(
        is_active=True, statut_inscription=Membre.StatutInscription.VALIDEE
    )
