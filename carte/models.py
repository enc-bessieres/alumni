"""
La carte des membres. Un membre écrit sa ville en toutes lettres (« Lyon ») ; pour la placer
sur la carte il faut ses coordonnées, cherchées une fois puis gardées ici.
"""

from django.db import models
from django.utils.text import slugify


def cle(nom):
    """« Saint-Étienne » et « saint etienne » sont la même ville."""
    return slugify(nom)


class Ville(models.Model):
    cle = models.SlugField("clé", max_length=100, unique=True, editable=False)
    nom = models.CharField("nom", max_length=100)
    # Vides : la ville a été cherchée et n'a pas été trouvée (pays, ville étrangère, faute).
    # L'école peut alors saisir les coordonnées à la main dans le back-office.
    latitude = models.FloatField("latitude", null=True, blank=True)
    longitude = models.FloatField("longitude", null=True, blank=True)

    class Meta:
        verbose_name = "ville"
        verbose_name_plural = "villes"
        ordering = ["nom"]

    def __str__(self):
        return self.nom

    def save(self, *args, **kwargs):
        self.cle = cle(self.nom)
        super().save(*args, **kwargs)
