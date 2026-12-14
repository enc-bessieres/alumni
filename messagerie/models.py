"""
La messagerie privée : des conversations entre membres, comme dans Datalumni. Seuls les
participants d'une conversation la voient : elle n'apparaît pas dans le back-office.
"""

from pathlib import Path
from uuid import uuid4

from django.conf import settings
from django.db import models
from django.db.models import Exists, F, OuterRef, Q, Subquery
from django.urls import reverse

from images.outils import verifier_taille

LONGUEUR_MAX = 2000
# Contre le démarchage et la collecte d'adresses : nouvelles conversations qu'un membre peut
# ouvrir en 24 heures. Répondre n'est pas limité. À CONFIRMER avec l'ENC.
NB_MAX_NOUVELLES_CONVERSATIONS = 10


class Conversation(models.Model):
    participants = models.ManyToManyField(
        settings.AUTH_USER_MODEL, related_name="conversations", verbose_name="participants"
    )
    # Mise à jour à chaque message : la conversation la plus récente arrive en tête de liste.
    modifiee_le = models.DateTimeField("dernier message le", auto_now=True)

    class Meta:
        verbose_name = "conversation"
        verbose_name_plural = "conversations"
        ordering = ["-modifiee_le", "-pk"]

    def __str__(self):
        return f"Conversation n° {self.pk}"

    def get_absolute_url(self):
        return reverse("messagerie:conversation", args=[self.pk])

    @classmethod
    def entre(cls, membre, autre):
        """La conversation à deux entre ces membres, ou None s'ils ne se sont jamais écrit."""
        for conversation in cls.objects.filter(participants=membre).filter(participants=autre):
            if conversation.participants.count() == 2:
                return conversation
        return None


def chemin_de_l_image(message, nom):
    """Un nom tiré au hasard : l'adresse d'une image privée ne se devine pas."""
    return f"messagerie/{uuid4().hex}{Path(nom).suffix.lower()}"


class Message(models.Model):
    conversation = models.ForeignKey(
        Conversation, on_delete=models.CASCADE, related_name="messages"
    )
    # Le compte supprimé (RGPD), ses messages restent lisibles par l'autre participant,
    # sans son nom.
    auteur = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="messages_envoyes",
        verbose_name="auteur",
    )
    # Un texte, une image, ou les deux : le formulaire exige au moins l'un des deux.
    texte = models.TextField("message", max_length=LONGUEUR_MAX, blank=True)
    image = models.ImageField(
        "image", upload_to=chemin_de_l_image, blank=True, validators=[verifier_taille]
    )
    envoye_le = models.DateTimeField("envoyé le", auto_now_add=True)

    class Meta:
        verbose_name = "message"
        verbose_name_plural = "messages"
        ordering = ["envoye_le", "pk"]

    def __str__(self):
        return self.texte[:50] or "Image"


class Lecture(models.Model):
    """La dernière fois qu'un membre a ouvert une conversation : ce qu'on lui a écrit depuis
    est « non lu »."""

    conversation = models.ForeignKey(
        Conversation, on_delete=models.CASCADE, related_name="lectures"
    )
    membre = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+", verbose_name="membre"
    )
    lue_le = models.DateTimeField("lue le")

    class Meta:
        verbose_name = "lecture"
        verbose_name_plural = "lectures"
        constraints = [
            models.UniqueConstraint(
                fields=["conversation", "membre"], name="une_lecture_par_membre_et_conversation"
            )
        ]

    def __str__(self):
        return f"Conversation n° {self.conversation_id} lue le {self.lue_le:%d/%m/%Y %H:%M}"


def messages_non_lus(membre):
    """Les messages écrits au membre depuis sa dernière lecture, dans la conversation
    OuterRef("pk") : à utiliser dans Exists() sur des conversations."""
    lecture = Lecture.objects.filter(conversation=OuterRef("conversation"), membre=membre)
    return (
        Message.objects.filter(conversation=OuterRef("pk"))
        # Ses propres messages ne comptent pas ; ceux d'un compte supprimé, si.
        .exclude(auteur=membre)
        .annotate(lue_le=Subquery(lecture.values("lue_le")[:1]))
        .filter(Q(lue_le__isnull=True) | Q(envoye_le__gt=F("lue_le")))
    )


def nb_conversations_non_lues(membre):
    return membre.conversations.filter(Exists(messages_non_lus(membre))).count()


def nb_conversations_ouvertes(membre, depuis):
    """Les conversations où le membre a écrit le premier message, depuis cette date."""
    premier = Message.objects.filter(conversation=OuterRef("pk")).order_by("envoye_le", "pk")
    return (
        membre.conversations.annotate(
            premier_auteur=Subquery(premier.values("auteur")[:1]),
            premier_le=Subquery(premier.values("envoye_le")[:1]),
        )
        .filter(premier_auteur=membre.pk, premier_le__gte=depuis)
        .count()
    )
