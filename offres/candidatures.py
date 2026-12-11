"""Les candidatures aux offres (#73) : le formulaire et l'e-mail envoyé au contact de l'offre."""

from django import forms
from django.core.mail import EmailMessage
from django.db.models import Q
from django.template.loader import render_to_string
from django.utils import timezone

from .models import Candidature, Offre


def offres_ouvertes():
    """Les offres ouvertes aux candidatures : publiées, date limite non dépassée."""
    aujourd_hui = timezone.localdate()
    return Offre.objects.filter(statut=Offre.Statut.PUBLIEE).filter(
        Q(date_limite__isnull=True) | Q(date_limite__gte=aujourd_hui)
    )


class CandidatureForm(forms.ModelForm):
    # L'offre et le membre ne sont pas dans le formulaire : la vue les pose.
    class Meta:
        model = Candidature
        fields = ["message"]
        widgets = {"message": forms.Textarea(attrs={"rows": 8})}


def envoyer_au_contact(candidature):
    """
    Envoie la candidature au contact de l'offre. « Répondre à » contient l'adresse du candidat :
    le recruteur lui répond directement. Une erreur d'envoi remonte à la vue.
    """
    contexte = {"candidature": candidature, "offre": candidature.offre}
    sujet = render_to_string("offres/emails/candidature_sujet.txt", contexte)
    EmailMessage(
        subject=" ".join(sujet.split()),  # un sujet tient sur une seule ligne
        body=render_to_string("offres/emails/candidature.txt", contexte),
        to=[candidature.offre.email_contact],
        reply_to=[candidature.membre.email],
    ).send()
