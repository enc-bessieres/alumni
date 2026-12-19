"""
Ce que l'école sait d'une entreprise et que le parcours des membres ne dit pas : son site, une
présentation, son numéro SIREN, et des contacts par service. Tout est saisi dans le back-office.
Une entreprise n'a pas besoin de fiche pour avoir sa page : la page vient du parcours des
membres (entreprises/views.py), la fiche la complète.
"""

from django.core.validators import RegexValidator
from django.db import models
from django.utils.text import slugify


class Fiche(models.Model):
    # La même clé que la page de l'entreprise : slugify(nom).
    cle = models.SlugField("clé", max_length=160, unique=True, editable=False)
    nom = models.CharField(
        "nom",
        max_length=150,
        help_text="Le nom que les membres écrivent dans leur parcours, par exemple « Exemple SA ».",
    )
    site_web = models.URLField("site web", blank=True)
    presentation = models.TextField("présentation", max_length=600, blank=True)
    siren = models.CharField(
        "SIREN",
        max_length=9,
        blank=True,
        validators=[RegexValidator(r"^\d{9}$", "Le SIREN compte neuf chiffres.")],
        help_text="Facultatif. Avec lui, le lien Pappers mène droit à la bonne société.",
    )

    class Meta:
        verbose_name = "fiche entreprise"
        verbose_name_plural = "fiches entreprises"
        ordering = ["nom"]

    def __str__(self):
        return self.nom

    def save(self, *args, **kwargs):
        self.cle = slugify(self.nom)
        super().save(*args, **kwargs)


class Contact(models.Model):
    """Un interlocuteur de l'entreprise, par service : visible des seuls membres validés."""

    fiche = models.ForeignKey(
        Fiche, on_delete=models.CASCADE, related_name="contacts", verbose_name="entreprise"
    )
    service = models.CharField(
        "service ou département", max_length=100, help_text="Exemple : Ressources humaines."
    )
    nom = models.CharField("nom", max_length=100)
    fonction = models.CharField("fonction", max_length=100, blank=True)
    email = models.EmailField("e-mail", blank=True)
    telephone = models.CharField("téléphone", max_length=30, blank=True)

    class Meta:
        verbose_name = "contact"
        verbose_name_plural = "contacts"
        ordering = ["service", "nom"]

    def __str__(self):
        return f"{self.nom} ({self.service})"
