"""
Les ressources (#74) : des liens et des documents utiles aux membres, classés par catégorie.
L'école les publie dans le back-office ; un membre peut en proposer une, que l'école valide.
"""

from datetime import timedelta
from pathlib import PurePosixPath
from urllib.parse import urlparse

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import FileExtensionValidator
from django.db import models
from django.utils import timezone

EXTENSIONS = ["pdf", "doc", "docx", "xls", "xlsx", "ppt", "pptx", "odt", "ods", "odp"]
TAILLE_MAX = 10 * 1024 * 1024
SITES_DE_VIDEO = ("youtube.com", "youtu.be", "vimeo.com", "dailymotion.com")
JOURS_DE_NOUVEAUTE = 14


def verifier_taille(fichier):
    if fichier.size > TAILLE_MAX:
        raise ValidationError("Le document ne doit pas dépasser 10 Mo.")


class Categorie(models.Model):
    nom = models.CharField("nom", max_length=100, unique=True)
    ordre = models.PositiveSmallIntegerField(
        "ordre", default=0, help_text="Les plus petits nombres d'abord."
    )

    class Meta:
        verbose_name = "catégorie"
        verbose_name_plural = "catégories"
        ordering = ["ordre", "nom"]

    def __str__(self):
        return self.nom


class Ressource(models.Model):
    # Ce que la page écrit pour chaque sorte : le sigle de la tuile, le nom, le verbe du lien.
    SORTES = {
        "pdf": ("PDF", "Document PDF", "Télécharger"),
        "document": ("DOC", "Document", "Télécharger"),
        "video": ("▶", "Vidéo", "Regarder"),
        "site": ("WEB", "Site web", "Ouvrir"),
    }

    titre = models.CharField("titre", max_length=150)
    categorie = models.ForeignKey(
        Categorie, on_delete=models.PROTECT, related_name="ressources", verbose_name="catégorie"
    )
    description = models.CharField("description courte", max_length=300, blank=True)
    # Un lien ou un document : l'un des deux, vérifié dans clean().
    lien = models.URLField("lien", blank=True)
    fichier = models.FileField(
        "document",
        upload_to="ressources/",
        blank=True,
        validators=[FileExtensionValidator(EXTENSIONS), verifier_taille],
        help_text="PDF ou document de bureautique, 10 Mo au plus. À la place du lien.",
    )
    publiee = models.BooleanField("publiée", default=False)
    a_la_une = models.BooleanField(
        "à la une", default=False, help_text="Mise en avant en haut de la page."
    )
    # Rempli quand un membre la propose ; gardée s'il supprime son compte.
    proposee_par = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="ressources_proposees",
        verbose_name="proposée par",
    )
    consultations = models.PositiveIntegerField("consultations", default=0, editable=False)
    cree_le = models.DateTimeField("ajoutée le", auto_now_add=True)

    class Meta:
        verbose_name = "ressource"
        verbose_name_plural = "ressources"
        ordering = ["-a_la_une", "-cree_le", "-pk"]

    def __str__(self):
        return self.titre

    def clean(self):
        super().clean()
        if bool(self.lien) == bool(self.fichier):
            raise ValidationError("Donnez un lien ou un document : l'un des deux, pas les deux.")

    @property
    def adresse(self):
        return self.fichier.url if self.fichier else self.lien

    @property
    def sorte(self):
        if self.fichier:
            return "pdf" if self.fichier.name.lower().endswith(".pdf") else "document"
        hote = urlparse(self.lien).netloc.lower()
        return "video" if any(site in hote for site in SITES_DE_VIDEO) else "site"

    @property
    def sigle(self):
        return self.SORTES[self.sorte][0]

    @property
    def libelle_sorte(self):
        return self.SORTES[self.sorte][1]

    @property
    def action(self):
        return self.SORTES[self.sorte][2]

    @property
    def source(self):
        """D'où vient la ressource : le site du lien, ou le format du document."""
        if self.fichier:
            return PurePosixPath(self.fichier.name).suffix.lstrip(".").upper()
        return urlparse(self.lien).netloc.removeprefix("www.")

    @property
    def est_nouvelle(self):
        return timezone.now() - self.cree_le < timedelta(days=JOURS_DE_NOUVEAUTE)
