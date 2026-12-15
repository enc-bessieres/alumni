"""
« Je n'ai plus accès à cette adresse » (#153).

1. Un formulaire sans connexion enregistre une demande pour l'équipe. La page répond toujours
   la même chose, que l'ancienne adresse existe ou non : elle ne révèle pas qui est inscrit.
2. Dans le back-office, un administrateur vérifie l'identité, puis change l'adresse du compte
   d'un clic (changer_adresse, appelée par membres/admin.py). Le lien de première connexion
   part à la nouvelle adresse, et l'ancienne est prévenue.

Le membre ne change jamais son adresse lui-même : changer l'adresse d'un compte, c'est
pouvoir le prendre.
"""

import logging
import smtplib

from allauth.account.models import EmailAddress
from allauth.core import ratelimit
from django import forms
from django.core.mail import send_mail
from django.db import transaction
from django.shortcuts import redirect, render
from django.template.loader import render_to_string

from .connexion import attend_sa_premiere_connexion, envoyer_lien
from .models import DemandeAdresse, Membre

journal = logging.getLogger(__name__)


class DemandeAdresseForm(forms.ModelForm):
    # Champ piège : invisible pour un humain, rempli par les robots (comme à l'inscription).
    site_web = forms.CharField(label="Ne pas remplir ce champ", required=False)

    class Meta:
        model = DemandeAdresse
        fields = [
            "prenom",
            "nom",
            "nom_de_naissance",
            "promo",
            "diplome",
            "ancienne_adresse",
            "nouvelle_adresse",
            "message",
        ]
        labels = {
            "prenom": "Prénom",
            "nom": "Nom",
            "nom_de_naissance": "Nom de naissance, s'il est différent",
            "promo": "Année de promo",
            "diplome": "Diplôme obtenu à l'ENC Bessières",
            "ancienne_adresse": "Ancienne adresse e-mail (celle du compte)",
            "nouvelle_adresse": "Nouvelle adresse e-mail",
            "message": "Message pour l'équipe (facultatif)",
        }
        widgets = {"message": forms.Textarea(attrs={"rows": 4})}

    def clean(self):
        donnees = super().clean()
        ancienne = (donnees.get("ancienne_adresse") or "").lower()
        nouvelle = (donnees.get("nouvelle_adresse") or "").lower()
        if ancienne and ancienne == nouvelle:
            self.add_error("nouvelle_adresse", "La nouvelle adresse doit être différente.")
        return donnees


def adresse_perdue(request):
    formulaire = DemandeAdresseForm(request.POST or None)
    if request.method == "POST" and formulaire.is_valid():
        # Un robot a rempli le champ piège : même réponse, rien n'est enregistré.
        if formulaire.cleaned_data["site_web"]:
            return redirect("membres:demande_transmise")
        # La limite d'inscription d'allauth (5 par minute, 20 par heure pour une IP) : une
        # demande, comme une inscription, se fait sans connexion.
        if not ratelimit.consume(request, action="signup"):
            formulaire.add_error(None, "Trop de demandes. Réessayez dans quelques minutes.")
        else:
            demande = formulaire.save(commit=False)
            demande.membre = Membre.objects.filter(email__iexact=demande.ancienne_adresse).first()
            demande.save()
            return redirect("membres:demande_transmise")
    return render(request, "membres/adresse_perdue.html", {"form": formulaire})


def demande_transmise(request):
    return render(request, "membres/demande_transmise.html")


def adresse_deja_prise(adresse, membre):
    """Un autre compte utilise-t-il déjà cette adresse (celle du compte, ou dans allauth) ?"""
    return (
        Membre.objects.filter(email__iexact=adresse).exclude(pk=membre.pk).exists()
        or EmailAddress.objects.filter(email__iexact=adresse).exclude(user=membre).exists()
    )


def envoyer(gabarit, contexte, destinataire):
    """Un e-mail en texte. Vrai s'il est parti."""
    try:
        send_mail(
            subject=render_to_string(f"membres/emails/{gabarit}_sujet.txt", contexte).strip(),
            message=render_to_string(f"membres/emails/{gabarit}.txt", contexte),
            from_email=None,  # DEFAULT_FROM_EMAIL
            recipient_list=[destinataire],
        )
    except (smtplib.SMTPException, OSError):
        journal.exception("E-mail « %s » non envoyé", gabarit)
        return False
    return True


def remplacer_l_adresse_d_allauth(membre):
    """
    L'adresse d'allauth suit celle du compte, non vérifiée : le lien, ou la vérification
    d'allauth à la connexion, la vérifiera quand le membre l'utilisera. Sans ça, l'ancienne
    adresse resterait la principale d'allauth : elle ouvrirait encore le compte, et la
    première connexion planterait (deux adresses principales).
    """
    EmailAddress.objects.filter(user=membre).delete()
    EmailAddress.objects.create(user=membre, email=membre.email, primary=True, verified=False)


def changer_adresse(request, demande):
    """
    Remplace l'adresse du compte par la nouvelle adresse de la demande, puis prévient le
    membre. Renvoie (erreur, avertissement) : erreur si rien n'a changé, avertissement si
    l'adresse a changé mais qu'un e-mail n'est pas parti.

    À n'appeler qu'après avoir vérifié l'identité, et avec peut_gerer_le_compte
    (membres/droits.py) : c'est membres/admin.py qui s'en charge.
    """
    membre = demande.membre
    if demande.statut != DemandeAdresse.Statut.A_TRAITER:
        return "Cette demande est déjà traitée.", None
    if membre is None:
        return (
            "Aucun compte n'a cette ancienne adresse. Retrouvez le compte par le nom ou la promo, "
            "ou refusez la demande.",
            None,
        )
    nouvelle = Membre.objects.normalize_email(demande.nouvelle_adresse)
    if adresse_deja_prise(nouvelle, membre):
        return "Un autre compte utilise déjà la nouvelle adresse : rien n'a changé.", None

    ancienne = membre.email
    with transaction.atomic():
        membre.email = nouvelle
        membre.save(update_fields=["email"])
        remplacer_l_adresse_d_allauth(membre)
        demande.statut = DemandeAdresse.Statut.TRAITEE
        demande.save(update_fields=["statut"])

    avertissement = None
    if attend_sa_premiere_connexion(membre):
        # Compte importé sans mot de passe : le lien de première connexion (#85).
        if envoyer_lien(request, membre) is not None:
            avertissement = (
                "L'adresse est changée, mais le lien n'est pas parti. Le membre peut le "
                "redemander sur la page de connexion."
            )
    elif not membre.has_usable_password():
        # Compte désactivé ou inscription refusée : ni lien, ni « votre mot de passe habituel ».
        avertissement = (
            "L'adresse est changée. Le compte est désactivé ou son inscription refusée : "
            "le membre n'a pas été prévenu à la nouvelle adresse."
        )
    elif not envoyer("adresse_changee", {"membre": membre}, nouvelle):
        avertissement = "L'adresse est changée, mais l'e-mail au membre n'est pas parti."

    # L'ancienne adresse ne marche sans doute plus ; si elle marche, sa vraie titulaire réagit.
    envoyer("adresse_changee_ancienne", {"membre": membre, "ancienne": ancienne}, ancienne)
    return None, avertissement
