from datetime import timedelta

from django.conf import settings
from django.db import models
from django.urls import reverse
from django.utils import timezone

from images.outils import verifier_taille
from texte_riche.champs import ChampTexteRiche


class Article(models.Model):
    titre = models.CharField("titre", max_length=200)
    slug = models.SlugField("adresse", max_length=200, unique=True)
    resume = models.CharField("résumé", max_length=200, blank=True)
    contenu = ChampTexteRiche("contenu")
    auteur = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="articles",
        verbose_name="auteur",
    )
    image = models.ImageField(
        "image", upload_to="articles/", blank=True, validators=[verifier_taille]
    )
    texte_alternatif = models.CharField(
        "texte alternatif",
        max_length=200,
        blank=True,
        help_text="Décrivez l'image pour les personnes qui ne la voient pas.",
    )

    vues = models.PositiveIntegerField("vues", default=0, editable=False)

    class Statut(models.TextChoices):
        BROUILLON = "brouillon", "Brouillon"
        EN_ATTENTE = "en_attente", "En attente de validation"
        PUBLIE = "publie", "Publié"
        REFUSE = "refuse", "Refusé"

    statut = models.CharField(
        "statut", max_length=20, choices=Statut.choices, default=Statut.BROUILLON
    )
    publie_le = models.DateTimeField("publié le", null=True, blank=True)
    cree_le = models.DateTimeField("créé le", auto_now_add=True)
    # Rempli quand l'auteur corrige son article : la page affiche alors « (modifié) ». Pas
    # auto_now, qui marquerait aussi les articles repris de Datalumni à chaque import.
    modifie_le = models.DateTimeField("modifié par l'auteur le", null=True, blank=True)
    legacy_id = models.UUIDField(
        "identifiant Datalumni", unique=True, null=True, blank=True, editable=False
    )

    class Meta:
        ordering = ["-publie_le"]
        verbose_name = "article"
        verbose_name_plural = "articles"

    def __str__(self):
        return self.titre

    def save(self, *args, **kwargs):
        if self.statut == self.Statut.PUBLIE and self.publie_le is None:
            self.publie_le = timezone.now()
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse("blog:detail", args=[self.slug])


class Commentaire(models.Model):
    article = models.ForeignKey(
        Article, on_delete=models.CASCADE, related_name="commentaires", verbose_name="article"
    )
    auteur = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="commentaires",
        verbose_name="auteur",
    )
    texte = models.TextField("texte", max_length=2000)
    retire = models.BooleanField("retiré", default=False)
    cree_le = models.DateTimeField("publié le", auto_now_add=True)
    modifie_le = models.DateTimeField("modifié le", auto_now=True)

    class Meta:
        ordering = ["cree_le"]
        verbose_name = "commentaire"
        verbose_name_plural = "commentaires"

    def __str__(self):
        return f"Commentaire de {self.auteur} sur « {self.article} »"

    @property
    def est_modifie(self):
        return self.modifie_le - self.cree_le > timedelta(seconds=1)


class Signalement(models.Model):
    article = models.ForeignKey(
        Article,
        on_delete=models.CASCADE,
        related_name="signalements",
        verbose_name="article",
    )
    membre = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="signalements",
        verbose_name="membre",
    )
    motif = models.CharField("motif", max_length=200, blank=True)
    traite = models.BooleanField("traité", default=False)
    cree_le = models.DateTimeField("créé le", auto_now_add=True)

    class Meta:
        ordering = ["-cree_le"]
        verbose_name = "signalement"
        verbose_name_plural = "signalements"
        constraints = [
            models.UniqueConstraint(fields=["article", "membre"], name="un_signalement_par_membre")
        ]

    def __str__(self):
        return f"Signalement de « {self.article} »"


class Jaime(models.Model):
    article = models.ForeignKey(
        Article, on_delete=models.CASCADE, related_name="jaimes", verbose_name="article"
    )
    membre = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="jaimes",
        verbose_name="membre",
    )
    cree_le = models.DateTimeField("aimé le", auto_now_add=True)

    class Meta:
        verbose_name = "J'aime"
        verbose_name_plural = "J'aime"
        constraints = [
            models.UniqueConstraint(fields=["article", "membre"], name="un_jaime_par_membre")
        ]

    def __str__(self):
        return f"{self.membre} aime « {self.article} »"
