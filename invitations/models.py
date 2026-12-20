"""
Inviter un camarade : un membre donne l'adresse d'une personne, le site lui écrit de sa part.

On garde l'adresse invitée pour une seule raison : ne jamais écrire deux fois à quelqu'un qui
n'a rien demandé. C'est une donnée personnelle d'une personne extérieure : elle n'est montrée
qu'au membre qui l'a saisie et, dans le back-office, aux administrateurs.
"""

from django.conf import settings
from django.db import models


class Invitation(models.Model):
    invitant = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="invitations",
        verbose_name="invitée par",
    )
    # Unique : une adresse ne reçoit qu'une invitation, quel que soit le membre qui l'invite.
    email = models.EmailField("adresse invitée", unique=True)
    envoyee_le = models.DateTimeField("envoyée le", auto_now_add=True)

    class Meta:
        verbose_name = "invitation"
        verbose_name_plural = "invitations"
        ordering = ["-envoyee_le"]

    def __str__(self):
        return self.email
