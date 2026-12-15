"""
La connexion commence par l'adresse e-mail seule (#85 ; docs/migration/export-reel.md).

1. Le membre saisit son adresse, puis « Continuer ».
2. Le compte a un mot de passe : le site demande le mot de passe, sur la page de connexion
   d'allauth, avec l'adresse déjà remplie. Une adresse inconnue suit le même chemin et échouera
   comme un mauvais mot de passe : la page ne révèle pas qui est inscrit.
3. Le compte est importé de Datalumni et n'a pas encore de mot de passe : le site envoie un lien
   à cette adresse et l'annonce, avec un texte qui dépend de compte_active (inscrit ou non chez
   Datalumni). Le mot de passe ne se définit que par ce lien : sans accès à la boîte du membre,
   on ne peut pas prendre son compte.
4. Le lien ouvre la page « Modifier » ou « Définir mon mot de passe » (partie 3). Elle demande
   le nouveau mot de passe deux fois, jamais l'ancien. Une fois le mot de passe enregistré,
   l'adresse est vérifiée, le compte est activé et le membre est connecté.

Les protections (partie 4) : le lien ne sert qu'une fois et expire ; « Renvoyer le lien » en
redemande un ; l'étape 1 et les envois sont limités par adresse IP et par adresse e-mail
(ACCOUNT_RATE_LIMITS), pour qu'on ne puisse ni inonder une boîte, ni tester des adresses
en série.
"""

import logging
import smtplib

from allauth.account.adapter import get_adapter
from allauth.account.forms import LoginForm
from allauth.account.models import EmailAddress
from allauth.core import ratelimit
from django import forms
from django.conf import settings
from django.contrib import messages
from django.contrib.auth.forms import SetPasswordForm
from django.contrib.auth.tokens import default_token_generator
from django.core.mail import send_mail
from django.db import transaction
from django.shortcuts import redirect, render
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils import timezone
from django.utils.encoding import force_bytes
from django.utils.http import (
    url_has_allowed_host_and_scheme,
    urlencode,
    urlsafe_base64_decode,
    urlsafe_base64_encode,
)

from .models import Membre

journal = logging.getLogger(__name__)

# L'adresse saisie à l'étape 1, pour remplir le champ de l'étape 2.
CLE_ADRESSE = "connexion_adresse"

TROP_DE_DEMANDES = "Trop de demandes. Réessayez dans quelques minutes."


class AdresseForm(forms.Form):
    email = forms.EmailField(
        label="Adresse e-mail",
        widget=forms.EmailInput(attrs={"autocomplete": "email", "autofocus": True}),
    )


class FormulaireConnexion(LoginForm):
    """
    La page du mot de passe (étape 2) : le formulaire d'allauth, avec l'adresse de l'étape 1
    déjà remplie. Branché par ACCOUNT_FORMS dans config/settings.py.
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        adresse = self.request.session.get(CLE_ADRESSE) if self.request else None
        if adresse and not self.is_bound:
            self.fields["login"].initial = adresse
            self.fields["login"].widget.attrs.pop("autofocus", None)
            self.fields["password"].widget.attrs["autofocus"] = True


def attend_sa_premiere_connexion(membre):
    """
    Vrai pour un compte importé de Datalumni qui n'a pas encore de mot de passe.
    Un compte désactivé ou une inscription refusée n'en font jamais partie.
    """
    return (
        membre.is_active
        and membre.statut_inscription != Membre.StatutInscription.REFUSEE
        and not membre.has_usable_password()
    )


def compte_sans_mot_de_passe(adresse):
    """Le compte de cette adresse qui attend sa première connexion, ou None."""
    membre = Membre.objects.filter(email__iexact=adresse).first()
    if membre is None or not attend_sa_premiere_connexion(membre):
        return None
    return membre


def envoyer_lien(request, membre):
    """
    Envoie le lien de la première connexion. Renvoie None si l'e-mail est parti, sinon le
    message d'erreur à afficher.

    Le lien porte un jeton de Django (default_token_generator) : il expire au bout de
    PASSWORD_RESET_TIMEOUT, et ne sert qu'une fois, car il dépend du mot de passe enregistré.
    """
    # La limite d'allauth pour le mot de passe oublié (ACCOUNT_RATE_LIMITS, « reset_password ») :
    # on ne peut ni inonder une boîte, ni tester des adresses en série.
    if not ratelimit.consume(request, action="reset_password", key=membre.email.lower()):
        return TROP_DE_DEMANDES

    chemin = reverse(
        "membres:definir_mot_de_passe",
        kwargs={
            "uidb64": urlsafe_base64_encode(force_bytes(membre.pk)),
            "jeton": default_token_generator.make_token(membre),
        },
    )
    contexte = {
        "membre": membre,
        "deja_inscrit": membre.compte_active,
        "lien": request.build_absolute_uri(chemin),
        "duree": settings.PASSWORD_RESET_TIMEOUT // 60,
    }
    try:
        send_mail(
            subject=render_to_string(
                "membres/emails/premiere_connexion_sujet.txt", contexte
            ).strip(),
            message=render_to_string("membres/emails/premiere_connexion.txt", contexte),
            from_email=None,  # DEFAULT_FROM_EMAIL
            recipient_list=[membre.email],
        )
    except (smtplib.SMTPException, OSError):
        journal.exception("Lien de première connexion non envoyé au membre %s", membre.pk)
        return "L'e-mail n'a pas pu partir. Réessayez dans quelques minutes."
    return None


def connexion(request):
    if request.user.is_authenticated:
        return redirect(settings.LOGIN_REDIRECT_URL)

    suivant = request.POST.get("next") or request.GET.get("next") or ""
    if not url_has_allowed_host_and_scheme(suivant, allowed_hosts={request.get_host()}):
        suivant = ""

    formulaire = AdresseForm(request.POST or None)
    if request.method == "POST" and formulaire.is_valid():
        # La limite « login » d'allauth (30 par minute pour une IP) : on ne teste pas des
        # adresses en série, quelle que soit la réponse.
        if not ratelimit.consume(request, action="login"):
            formulaire.add_error(None, TROP_DE_DEMANDES)
            return render(request, "membres/connexion.html", {"form": formulaire, "next": suivant})
        adresse = formulaire.cleaned_data["email"]
        membre = compte_sans_mot_de_passe(adresse)
        if membre is None:
            request.session[CLE_ADRESSE] = adresse
            url = reverse("account_login")
            return redirect(f"{url}?{urlencode({'next': suivant})}" if suivant else url)
        erreur = envoyer_lien(request, membre)
        if erreur is None:
            return render(
                request,
                "membres/connexion_lien.html",
                {
                    "adresse": adresse,
                    "deja_inscrit": membre.compte_active,
                    "renvoye": "renvoyer" in request.POST,  # bouton « Renvoyer le lien »
                    "duree": settings.PASSWORD_RESET_TIMEOUT // 60,
                },
            )
        formulaire.add_error(None, erreur)

    return render(request, "membres/connexion.html", {"form": formulaire, "next": suivant})


def membre_du_lien(uidb64, jeton):
    """Le membre du lien, si le lien est valable et que le compte attend encore son mot de passe."""
    try:
        membre = Membre.objects.get(pk=urlsafe_base64_decode(uidb64).decode())
    except (TypeError, ValueError, OverflowError, Membre.DoesNotExist):
        return None
    if not attend_sa_premiere_connexion(membre):
        return None  # mot de passe déjà défini : le lien a servi
    if not default_token_generator.check_token(membre, jeton):
        return None  # expiré ou faux
    return membre


def activer(membre):
    """Le titulaire a prouvé qu'il reçoit les e-mails de son adresse : on la vérifie, on active."""
    adresses = EmailAddress.objects.filter(user=membre, email__iexact=membre.email)
    if not adresses.update(verified=True):
        EmailAddress.objects.create(user=membre, email=membre.email, verified=True, primary=True)
    if not membre.compte_active:
        membre.compte_active = True
        membre.save(update_fields=["compte_active"])


class DefinirMotDePasseForm(SetPasswordForm):
    """
    SetPasswordForm de Django : le nouveau mot de passe deux fois, jamais l'ancien, avec les
    règles de AUTH_PASSWORD_VALIDATORS. Plus la case des CGU, tant que le membre ne les a pas
    acceptées : un compte importé de Datalumni ne les a jamais acceptées chez l'ENC.
    """

    cgu = forms.BooleanField(
        label="J'accepte les conditions générales d'utilisation",
        error_messages={"required": "Vous devez accepter les CGU pour entrer sur le site."},
    )

    def __init__(self, user, *args, **kwargs):
        super().__init__(user, *args, **kwargs)
        if user.cgu_acceptees_le:
            del self.fields["cgu"]  # déjà acceptées : on ne redemande pas

    def save(self, commit=True):
        if "cgu" in self.fields:
            self.user.cgu_acceptees_le = timezone.now()
        return super().save(commit)


def definir_mot_de_passe(request, uidb64, jeton):
    """La page ouverte par le lien : « Modifier » ou « Définir mon mot de passe »."""
    membre = membre_du_lien(uidb64, jeton)
    if membre is None:
        return render(request, "membres/definir_mot_de_passe.html", {"lien_valable": False})

    formulaire = DefinirMotDePasseForm(membre, request.POST or None)
    if request.method == "POST" and formulaire.is_valid():
        with transaction.atomic():
            formulaire.save()
            activer(membre)
        # Par l'adaptateur, comme toute connexion du site (membres/adapter.py).
        get_adapter(request).login(request, membre)
        messages.success(request, "Votre mot de passe est enregistré. Bienvenue !")
        return redirect(settings.LOGIN_REDIRECT_URL)

    return render(
        request,
        "membres/definir_mot_de_passe.html",
        {"lien_valable": True, "form": formulaire, "deja_inscrit": membre.compte_active},
    )


def activer_apres_mot_de_passe_oublie(sender, request, user, **kwargs):
    """
    Signal password_reset d'allauth. Un compte importé peut aussi passer par « Mot de passe
    oublié » : le lien reçu prouve, de la même façon, que la boîte est la sienne.
    Branché dans membres/apps.py.
    """
    activer(user)
