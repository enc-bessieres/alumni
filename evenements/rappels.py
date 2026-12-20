"""
Le rappel d'un événement : la veille, chaque inscrit est prévenu par la cloche du site et par
e-mail. Lancé par la commande rappeler_evenements, toutes les heures.
"""

import logging
from datetime import timedelta
from smtplib import SMTPException

from django.conf import settings
from django.core.mail import send_mail
from django.urls import reverse
from django.utils import timezone
from django.utils.formats import date_format

from notifications.models import notifier

from .models import Inscription

logger = logging.getLogger(__name__)

# Un événement est rappelé quand il commence dans moins de 24 heures.
DELAI = timedelta(hours=24)


def a_rappeler(maintenant=None):
    """Les inscriptions à rappeler : événement publié, qui commence dans les 24 heures."""
    maintenant = maintenant or timezone.now()
    return Inscription.objects.filter(
        rappel_envoye_le__isnull=True,
        membre__is_active=True,
        evenement__publie=True,
        evenement__date_debut__gt=maintenant,
        evenement__date_debut__lte=maintenant + DELAI,
    ).select_related("evenement", "membre")


def texte(inscription):
    evenement = inscription.evenement
    quand = date_format(timezone.localtime(evenement.date_debut), "l j F à H:i")
    adresse = settings.ADRESSE_DU_SITE + reverse("evenements:detail", args=[evenement.slug])
    lieu = f"Lieu : {evenement.lieu}\n" if evenement.lieu else ""
    return (
        f"Bonjour {inscription.membre.prenom},\n\n"
        f"Vous êtes inscrit à « {evenement.titre} ».\n\n"
        f"Quand : {quand}\n"
        f"{lieu}\n"
        f"Le détail, et l'ajout à votre agenda : {adresse}\n\n"
        "Un empêchement ? Désinscrivez-vous sur cette page : votre place servira à quelqu'un "
        "d'autre.\n\n"
        "L'équipe Alumni ENC Bessières"
    )


def envoyer_les_rappels(maintenant=None):
    """Prévient chaque inscrit une seule fois. Renvoie le nombre de rappels envoyés.

    Un e-mail en panne n'arrête pas les autres : l'inscription n'est pas marquée, et la
    prochaine exécution réessaie.
    """
    envoyes = 0
    for inscription in a_rappeler(maintenant):
        evenement = inscription.evenement
        quand = date_format(timezone.localtime(evenement.date_debut), "l j F à H:i")
        try:
            send_mail(
                f"Rappel : {evenement.titre}, {quand}",
                texte(inscription),
                None,
                [inscription.membre.email],
            )
        except (SMTPException, OSError):
            logger.exception("Rappel non envoyé pour l'inscription %s", inscription.pk)
            continue
        notifier(
            inscription.membre,
            f"Rappel : « {evenement.titre} », {quand}.",
            reverse("evenements:detail", args=[evenement.slug]),
        )
        inscription.rappel_envoye_le = timezone.now()
        inscription.save(update_fields=["rappel_envoye_le"])
        envoyes += 1
    return envoyes
