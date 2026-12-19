from allauth.account.adapter import DefaultAccountAdapter
from allauth.account.models import EmailAddress
from allauth.core.exceptions import ImmediateHttpResponse
from allauth.socialaccount.adapter import DefaultSocialAccountAdapter
from django.conf import settings
from django.contrib import messages
from django.shortcuts import redirect
from django.utils import timezone

from .models import Membre

MESSAGE_REFUSEE = (
    "Votre inscription a été refusée. Pour en savoir plus, contactez l'équipe de l'ENC Bessières."
)
MESSAGE_EN_ATTENTE = (
    "Votre inscription est en attente de validation : l'annuaire et les fiches des membres "
    "s'ouvriront dès que l'équipe l'aura validée."
)


class AdaptateurCompte(DefaultAccountAdapter):
    """Nos réglages de django-allauth qui ne tiennent pas dans settings.py."""

    def login(self, request, user):
        """
        Appelé par allauth au moment précis d'ouvrir la session, quel que soit le chemin :
        mot de passe, ou clic sur le lien de vérification de l'adresse e-mail
        (ACCOUNT_LOGIN_ON_EMAIL_CONFIRMATION).
        - inscription refusée : pas de connexion, retour à la page de connexion avec un message ;
        - inscription en attente : connexion, avec un message ; l'annuaire et les fiches restent
          fermés tant qu'un validateur n'a pas validé l'inscription (décision 0005).

        Le contrôle est ici et pas dans pre_login : la connexion par le lien de vérification
        reprend la connexion commencée à l'inscription et ne repasse pas par pre_login.
        """
        if user.statut_inscription == Membre.StatutInscription.REFUSEE:
            messages.error(request, MESSAGE_REFUSEE)
            raise ImmediateHttpResponse(redirect("account_login"))
        super().login(request, user)
        if user.statut_inscription == Membre.StatutInscription.EN_ATTENTE:
            messages.info(request, MESSAGE_EN_ATTENTE)


class AdaptateurReseaux(DefaultSocialAccountAdapter):
    """La connexion avec Google ou LinkedIn (réglages SOCIALACCOUNT_* de settings.py)."""

    def on_authentication_error(
        self, request, provider, error=None, exception=None, extra_context=None
    ):
        """
        Le retour de Google ou LinkedIn a échoué. Si le visiteur est déjà connecté, c'est que ce
        retour a été joué deux fois (double appui, page rechargée, lien rouvert par le téléphone) :
        la première fois a réussi, la seconde ne peut plus. On l'envoie sur l'accueil au lieu
        d'afficher « Échec de la connexion » à quelqu'un qui est connecté.
        """
        if request.user.is_authenticated:
            raise ImmediateHttpResponse(redirect(settings.LOGIN_REDIRECT_URL))
        super().on_authentication_error(
            request, provider, error=error, exception=exception, extra_context=extra_context
        )

    def pre_social_login(self, request, sociallogin):
        """
        Appelé quand Google ou LinkedIn vient de certifier l'identité du visiteur, avant
        d'ouvrir la session. Si son adresse est celle d'un compte du site, ce compte est
        déjà retrouvé (sociallogin.is_existing) : c'est sa première connexion ou une suivante.
        - Un compte importé de Datalumni devient « activé », comme par le lien reçu par e-mail.
        - Les CGU sont acceptées en cliquant sur le bouton : la page de connexion le dit.
        - Son adresse, que Google ou LinkedIn vient de certifier, est notée comme vérifiée :
          le site ne lui envoie pas en plus un e-mail de vérification.
        Le refus d'une inscription refusée reste dans AdaptateurCompte.login, par où passent
        toutes les connexions.
        """
        if not sociallogin.is_existing:
            return  # adresse inconnue : notre formulaire d'inscription prend la suite
        membre = sociallogin.user
        champs = []
        if not membre.compte_active:
            membre.compte_active = True
            champs.append("compte_active")
        if not membre.cgu_acceptees_le:
            membre.cgu_acceptees_le = timezone.now()
            champs.append("cgu_acceptees_le")
        if champs:
            membre.save(update_fields=champs)
        certifiees = {a.email.lower() for a in sociallogin.email_addresses if a.verified}
        if membre.email.lower() in certifiees:
            EmailAddress.objects.update_or_create(
                user=membre,
                email__iexact=membre.email,
                defaults={"email": membre.email, "verified": True, "primary": True},
            )
