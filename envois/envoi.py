"""
L'envoi groupé : l'école écrit une fois, à une liste de membres choisie par filtres.

Trois règles :

1. On n'écrit qu'aux membres validés dont le compte est activé, et qui n'ont pas refusé les
   messages de l'école dans leurs Paramètres. L'adresse d'un membre n'est jamais montrée :
   chacun reçoit son propre e-mail.
2. Un e-mail ne part jamais deux fois : chaque destinataire a sa ligne, datée quand son e-mail
   est parti. Un envoi interrompu reprend où il s'était arrêté.
3. Le service d'envoi limite le nombre d'e-mails par jour : au-delà de `ENVOIS_PAR_JOUR`, la
   suite attend le lendemain.
"""

from datetime import timedelta
from smtplib import SMTPException

from django.conf import settings
from django.core.mail import EmailMessage, get_connection
from django.db import transaction
from django.urls import reverse
from django.utils import timezone

from membres.models import Membre
from membres.views import filtrer

from .models import Destinataire

# Ce qu'une requête envoie d'un coup : assez peu pour que la page réponde en quelques secondes.
TAILLE_DU_LOT = 20


def membres_joignables(filtres):
    membres = Membre.objects.filter(
        is_active=True,
        compte_active=True,
        statut_inscription=Membre.StatutInscription.VALIDEE,
        messages_de_l_ecole=True,
    )
    return filtrer(membres, filtres)


def preparer(envoi, filtres):
    """Fige la liste des destinataires : elle ne change plus, même si un filtre change ensuite."""
    Destinataire.objects.bulk_create(
        Destinataire(envoi=envoi, membre=membre) for membre in membres_joignables(filtres)
    )


def texte(envoi, membre):
    site = settings.ADRESSE_DU_SITE
    return (
        f"Bonjour {membre.prenom},\n\n"
        f"{envoi.message.strip()}\n\n"
        "L'équipe Alumni ENC Bessières\n\n"
        "--\n"
        "Vous recevez ce message parce que vous êtes membre du réseau Alumni ENC Bessières. "
        f"Pour ne plus recevoir les messages de l'école : {site}{reverse('membres:parametres')}"
        "#e-mails"
    )


def restant_aujourd_hui():
    """Ce que le service d'envoi accepte encore, sur vingt-quatre heures glissantes."""
    hier = timezone.now() - timedelta(days=1)
    partis = Destinataire.objects.filter(envoye_le__gte=hier).count()
    return max(0, settings.ENVOIS_PAR_JOUR - partis)


def avancement(envoi):
    total = envoi.destinataires.count()
    partis = envoi.destinataires.exclude(envoye_le=None).count()
    return {
        "total": total,
        "partis": partis,
        "restants": total - partis,
        "pourcentage": round(100 * partis / total) if total else 100,
        "quota": restant_aujourd_hui(),
    }


def envoyer_un_lot(envoi):
    """
    Envoie les prochains e-mails de l'envoi, `TAILLE_DU_LOT` au plus. Renvoie True si tout
    s'est bien passé, False si le service d'envoi a refusé : ce qui est parti reste noté.
    """
    taille = min(TAILLE_DU_LOT, restant_aujourd_hui())
    with transaction.atomic():
        # Les lignes sont verrouillées : deux onglets ouverts n'envoient pas deux fois.
        lot = (
            envoi.destinataires.filter(envoye_le=None)
            .select_for_update(skip_locked=True, of=("self",))
            .select_related("membre")[:taille]
        )
        try:
            with get_connection() as connexion:
                for destinataire in lot:
                    EmailMessage(
                        envoi.objet,
                        texte(envoi, destinataire.membre),
                        to=[destinataire.membre.email],
                        connection=connexion,
                    ).send()
                    destinataire.envoye_le = timezone.now()
                    destinataire.save(update_fields=["envoye_le"])
        except (SMTPException, OSError):
            return False
    return True
