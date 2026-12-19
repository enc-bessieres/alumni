"""
Supprimer son compte (RGPD, issue #176).

Une page de confirmation dit ce qui est supprimé et ce qui reste, et redemande une preuve : le
mot de passe, ou l'adresse e-mail pour un membre qui se connecte par lien, Google ou LinkedIn
et n'a donc pas de mot de passe. La suppression est immédiate et définitive.

Ce que la base fait toute seule (on_delete des modèles) :
- supprimés avec le compte : profil, photo, formations, parcours, posts, commentaires, J'aime,
  inscriptions aux événements, candidatures, mentorat, notifications ;
- gardés sans nom d'auteur : articles, événements et offres publiés, messages envoyés (pour que
  l'interlocuteur garde sa conversation), qui affichent « Compte supprimé » ou l'école.
"""

from django import forms
from django.contrib import messages
from django.contrib.auth import logout
from django.core.mail import send_mail
from django.db import transaction
from django.shortcuts import redirect, render
from django.views.decorators.http import require_http_methods

from .droits import reserve_aux_membres_connectes
from .models import CompteSupprime


class ConfirmationDeSuppression(forms.Form):
    """La preuve demandée dépend du membre : son mot de passe s'il en a un, sinon son adresse."""

    preuve = forms.CharField(label="Votre mot de passe", widget=forms.PasswordInput)

    def __init__(self, *args, membre, **kwargs):
        super().__init__(*args, **kwargs)
        self.membre = membre
        self.par_mot_de_passe = membre.has_usable_password()
        if not self.par_mot_de_passe:
            self.fields["preuve"] = forms.CharField(
                label="Votre adresse e-mail",
                help_text="Tapez l'adresse e-mail de votre compte pour confirmer.",
            )

    def clean_preuve(self):
        preuve = self.cleaned_data["preuve"]
        if self.par_mot_de_passe:
            if not self.membre.check_password(preuve):
                raise forms.ValidationError("Ce n'est pas votre mot de passe.")
        elif preuve.strip().lower() != self.membre.email.lower():
            raise forms.ValidationError("Ce n'est pas l'adresse e-mail de votre compte.")
        return preuve


@require_http_methods(["GET", "POST"])
@reserve_aux_membres_connectes
def supprimer_mon_compte(request):
    """Toujours le compte connecté : pas d'identifiant dans l'adresse."""
    membre = request.user
    # Un compte du back-office ne se supprime pas d'ici : l'école perdrait un administrateur.
    if membre.is_staff:
        messages.error(
            request,
            "Ce compte a accès au back-office : sa suppression se fait par un autre "
            "administrateur, dans le back-office.",
        )
        return redirect("membres:parametres")
    formulaire = ConfirmationDeSuppression(request.POST or None, membre=membre)
    if request.method == "POST" and formulaire.is_valid():
        adresse, prenom, photo = membre.email, membre.prenom, membre.photo
        with transaction.atomic():
            if membre.legacy_id:
                CompteSupprime.objects.get_or_create(legacy_id=membre.legacy_id)
            membre.delete()
        if photo:
            photo.storage.delete(photo.name)
        logout(request)
        send_mail(
            subject="Votre compte Alumni ENC Bessières est supprimé",
            message=(
                f"Bonjour {prenom},\n\n"
                "Votre compte sur la plateforme des anciens de l'ENC Bessières vient d'être "
                "supprimé, à votre demande. Votre profil et vos données personnelles sont "
                "effacés.\n\n"
                "Si vous n'êtes pas à l'origine de cette suppression, répondez à ce message.\n\n"
                "L'équipe Alumni ENC Bessières"
            ),
            from_email=None,  # DEFAULT_FROM_EMAIL
            recipient_list=[adresse],
            fail_silently=True,
        )
        messages.success(request, "Votre compte est supprimé. Merci d'avoir fait partie du réseau.")
        return redirect("accueil:index")
    return render(request, "membres/supprimer_compte.html", {"formulaire": formulaire})
