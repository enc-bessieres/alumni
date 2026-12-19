"""Notifications dans le site : un court texte et un lien, pour un membre."""

from django.conf import settings
from django.db import models
from django.utils import timezone


class Notification(models.Model):
    """« Lucas vous demande de l'accompagner », avec le lien vers la page concernée."""

    destinataire = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notifications",
        verbose_name="destinataire",
    )
    texte = models.CharField("texte", max_length=200)
    # Une adresse du site (« /mentorat/mes-relations/ »), jamais un autre site.
    lien = models.CharField("lien", max_length=200)
    creee_le = models.DateTimeField("créée le", auto_now_add=True)
    lue_le = models.DateTimeField("lue le", null=True, blank=True)

    class Meta:
        verbose_name = "notification"
        ordering = ["-creee_le", "-pk"]
        indexes = [models.Index(fields=["destinataire", "lue_le"])]

    def __str__(self):
        return self.texte

    @property
    def lue(self):
        return self.lue_le is not None


def notifier(destinataire, texte, lien):
    """Crée une notification. Les autres domaines n'appellent que cette fonction."""
    return Notification.objects.create(destinataire=destinataire, texte=texte, lien=lien)


def non_lues(membre):
    return Notification.objects.filter(destinataire=membre, lue_le__isnull=True)


def tout_marquer_lu(membre):
    return non_lues(membre).update(lue_le=timezone.now())
