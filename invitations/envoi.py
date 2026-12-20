"""
L'envoi d'une invitation. Trois cas, et la page répond la même phrase aux trois, pour ne pas
révéler qui est inscrit ni qui a déjà été invité (règle 5) :

1. l'adresse est celle d'un compte activé : rien ne part ;
2. l'adresse a déjà reçu une invitation : rien ne part, on n'écrit jamais deux fois ;
3. sinon l'e-mail part. C'est aussi le cas d'un compte importé de Datalumni jamais activé :
   l'e-mail lui dit que son compte l'attend.
"""

from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.mail import send_mail
from django.urls import reverse
from django.utils import timezone

from .models import Invitation

# Assez pour inviter sa promo en quelques jours, trop peu pour arroser un carnet d'adresses.
INVITATIONS_PAR_JOUR = 10


def restantes_aujourd_hui(membre):
    hier = timezone.now() - timedelta(days=1)
    envoyees = membre.invitations.filter(envoyee_le__gte=hier).count()
    return max(0, INVITATIONS_PAR_JOUR - envoyees)


def texte(invitant, message):
    site = settings.ADRESSE_DU_SITE
    nom = f"{invitant.prenom} {invitant.nom}"
    mot = f"Son message :\n« {message.strip()} »\n\n" if message.strip() else ""
    return (
        "Bonjour,\n\n"
        f"{nom} vous invite à rejoindre le réseau des anciens, des étudiants et de l'équipe "
        "de l'École nationale de commerce Bessières.\n\n"
        f"{mot}"
        "On y retrouve sa promo, des offres d'emploi et de stage, du mentorat et les "
        "événements de l'école.\n\n"
        f"Pour vous inscrire : {site}{reverse('account_signup')}\n\n"
        "Vous aviez un compte sur l'ancienne plateforme des anciens ? Il vous attend : "
        f"saisissez simplement votre adresse sur {site}{reverse('membres:connexion')}\n\n"
        f"Vous recevez ce message parce que {nom} a saisi votre adresse. "
        "Vous ne recevrez pas d'autre invitation.\n\n"
        "L'équipe Alumni ENC Bessières"
    )


def inviter(invitant, email, message=""):
    """Envoie l'invitation si elle doit partir. Renvoie True si un e-mail est parti.

    Une panne d'envoi (SMTPException, OSError) remonte à la vue : rien n'est alors enregistré,
    et le membre peut réessayer.
    """
    deja_membre = get_user_model().objects.filter(email__iexact=email, compte_active=True)
    if deja_membre.exists() or Invitation.objects.filter(email=email).exists():
        return False
    sujet = f"{invitant.prenom} {invitant.nom} vous invite sur le réseau Alumni ENC Bessières"
    send_mail(sujet, texte(invitant, message), None, [email])
    Invitation.objects.create(invitant=invitant, email=email)
    return True
