from django.conf import settings
from django.db import models
from django.urls import reverse


class Envoi(models.Model):
    """Un message écrit une fois par l'école, pour une liste de membres choisie par filtres."""

    auteur = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="auteur",
        null=True,
        on_delete=models.SET_NULL,  # l'historique survit au compte de son auteur
        related_name="envois",
    )
    objet = models.CharField("objet", max_length=150)
    message = models.TextField("message", max_length=5000)
    # Les filtres en clair (« BTS SIO · promo 2021 ») : l'historique dit à qui on a écrit.
    cible = models.CharField("destinataires choisis", max_length=300)
    cree_le = models.DateTimeField("créé le", auto_now_add=True)

    class Meta:
        verbose_name = "envoi groupé"
        verbose_name_plural = "envois groupés"
        ordering = ["-cree_le"]
        permissions = [("envoyer_un_message_groupe", "Peut écrire à un groupe de membres")]

    def __str__(self):
        return self.objet

    def get_absolute_url(self):
        return reverse("envois:detail", args=[self.pk])


class Destinataire(models.Model):
    """Un membre à qui l'envoi doit partir. `envoye_le` vide : son e-mail n'est pas encore parti."""

    envoi = models.ForeignKey(Envoi, on_delete=models.CASCADE, related_name="destinataires")
    membre = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    envoye_le = models.DateTimeField("envoyé le", null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["envoi", "membre"], name="un_e_mail_par_membre_et_envoi"
            )
        ]

    def __str__(self):
        return f"{self.envoi} → {self.membre}"
