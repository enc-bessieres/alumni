"""
La connexion commence par l'adresse e-mail seule (#85, partie 2 ; docs/migration/export-reel.md).

1. Le membre saisit son adresse, puis « Continuer ».
2. Le compte a un mot de passe : le site demande le mot de passe, sur la page de connexion
   d'allauth, avec l'adresse déjà remplie. Une adresse inconnue suit le même chemin et échouera
   comme un mauvais mot de passe : la page ne révèle pas qui est inscrit.
3. Le compte est importé de Datalumni et n'a pas encore de mot de passe : le site envoie un lien
   à cette adresse et l'annonce, avec un texte qui dépend de compte_active (inscrit ou non chez
   Datalumni). Le mot de passe ne se définit que par ce lien : sans accès à la boîte du membre,
   on ne peut pas prendre son compte.

Le lien envoyé est pour l'instant celui du « mot de passe oublié » d'allauth. Son e-mail et sa
page, avec « Modifier » ou « Définir mon mot de passe », arrivent avec la partie 3 de #85.
"""

from allauth.account.forms import LoginForm, ResetPasswordForm
from allauth.core import ratelimit
from django import forms
from django.conf import settings
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme, urlencode

from .models import Membre

# L'adresse saisie à l'étape 1, pour remplir le champ de l'étape 2.
CLE_ADRESSE = "connexion_adresse"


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


def compte_sans_mot_de_passe(adresse):
    """
    Le compte importé de Datalumni qui attend sa première connexion, ou None.
    Un compte désactivé ou une inscription refusée suivent le chemin ordinaire, et échouent
    à l'étape du mot de passe.
    """
    membre = (
        Membre.objects.filter(email__iexact=adresse, is_active=True)
        .exclude(statut_inscription=Membre.StatutInscription.REFUSEE)
        .first()
    )
    if membre is None or membre.has_usable_password():
        return None
    return membre


def envoyer_lien(request, adresse):
    """Envoie le lien qui permet de définir son mot de passe. Faux si la limite est atteinte."""
    # La limite d'allauth pour le mot de passe oublié (ACCOUNT_RATE_LIMITS, « reset_password ») :
    # on ne peut ni inonder une boîte, ni tester des adresses en série.
    if not ratelimit.consume(request, action="reset_password", key=adresse.lower()):
        return False
    formulaire = ResetPasswordForm(data={"email": adresse})
    if formulaire.is_valid():
        formulaire.save(request)
    return True


def connexion(request):
    if request.user.is_authenticated:
        return redirect(settings.LOGIN_REDIRECT_URL)

    suivant = request.POST.get("next") or request.GET.get("next") or ""
    if not url_has_allowed_host_and_scheme(suivant, allowed_hosts={request.get_host()}):
        suivant = ""

    formulaire = AdresseForm(request.POST or None)
    if request.method == "POST" and formulaire.is_valid():
        adresse = formulaire.cleaned_data["email"]
        membre = compte_sans_mot_de_passe(adresse)
        if membre is None:
            request.session[CLE_ADRESSE] = adresse
            url = reverse("account_login")
            return redirect(f"{url}?{urlencode({'next': suivant})}" if suivant else url)
        if envoyer_lien(request, adresse):
            return render(
                request,
                "membres/connexion_lien.html",
                {"adresse": adresse, "deja_inscrit": membre.compte_active},
            )
        formulaire.add_error(
            None, "Trop de demandes pour cette adresse. Réessayez dans quelques minutes."
        )

    return render(request, "membres/connexion.html", {"form": formulaire, "next": suivant})
