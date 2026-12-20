"""
Les groupes (clubs) : des membres qui se retrouvent autour d'une promo, d'une ville ou d'un
métier. Un membre propose un groupe, l'école le valide, puis chacun peut le rejoindre. Les posts
d'un groupe sont des posts du fil (fil.Post.groupe), lus par ses seuls membres.
"""

from django.conf import settings
from django.db import models
from django.urls import reverse
from django.utils import timezone
from django.utils.text import slugify


class Groupe(models.Model):
    class Statut(models.TextChoices):
        EN_ATTENTE = "attente", "En attente de validation"
        VALIDE = "valide", "Validé"
        REFUSE = "refuse", "Refusé"

    class Couleur(models.TextChoices):
        BORDEAUX = "bordeaux", "Bordeaux"
        ORANGE = "orange", "Orange"
        BLEU = "bleu", "Bleu"
        VERT = "vert", "Vert"

    nom = models.CharField("nom", max_length=80, unique=True)
    slug = models.SlugField("adresse", max_length=90, unique=True, editable=False)
    description = models.TextField(
        "description", max_length=600, help_text="À qui s'adresse le groupe, ce qu'on y fait."
    )
    couleur = models.CharField(
        "couleur", max_length=10, choices=Couleur.choices, default=Couleur.BORDEAUX
    )
    statut = models.CharField(
        "statut", max_length=10, choices=Statut.choices, default=Statut.EN_ATTENTE
    )
    # Gardé si son créateur supprime son compte : le groupe appartient à ses membres.
    createur = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="groupes_crees",
        verbose_name="créé par",
    )
    membres = models.ManyToManyField(
        settings.AUTH_USER_MODEL, through="Adhesion", related_name="groupes", blank=True
    )
    # Remplis ensemble pour un groupe de promo, créé par le site (groupes/promos.py).
    diplome = models.ForeignKey(
        "referentiels.Diplome",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        editable=False,
        related_name="groupes",
        verbose_name="diplôme",
    )
    promo = models.PositiveSmallIntegerField("promo", null=True, blank=True, editable=False)
    # L'année du dernier anniversaire annoncé aux membres (groupes/anniversaires.py) : un
    # anniversaire n'est annoncé qu'une fois.
    anniversaire_annonce = models.PositiveSmallIntegerField(
        "anniversaire annoncé en", null=True, blank=True, editable=False
    )
    cree_le = models.DateTimeField("créé le", auto_now_add=True)

    class Meta:
        verbose_name = "groupe"
        verbose_name_plural = "groupes"
        ordering = ["nom"]
        constraints = [
            models.UniqueConstraint(
                fields=["diplome", "promo"],
                condition=models.Q(promo__isnull=False),
                name="un_groupe_par_diplome_et_promo",
            )
        ]

    def __str__(self):
        return self.nom

    def save(self, *args, **kwargs):
        # L'adresse est fixée à la création : renommer le groupe ne casse aucun lien.
        if not self.slug:
            self.slug = slugify(self.nom)[:90] or "groupe"
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse("groupes:detail", args=[self.slug])

    @property
    def anniversaire(self):
        """Le nombre d'années que fête la promo cette année (5, 10, 15…), sinon None."""
        if not self.promo:
            return None
        ans = timezone.localdate().year - self.promo
        return ans if ans >= 5 and ans % 5 == 0 else None

    @property
    def sigle(self):
        """Pour la tuile : l'année d'une promo (« 24 »), sinon les initiales de deux mots."""
        if self.promo:
            return f"{self.promo % 100:02d}"
        tous = [mot for mot in self.nom.replace("-", " ").split() if mot[0].isalnum()]
        mots = [mot for mot in tous if len(mot) > 2] or tous
        return "".join(mot[0] for mot in mots[:2]).upper()


class Adhesion(models.Model):
    groupe = models.ForeignKey(
        Groupe, on_delete=models.CASCADE, related_name="adhesions", verbose_name="groupe"
    )
    membre = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="adhesions",
        verbose_name="membre",
    )
    animateur = models.BooleanField("anime le groupe", default=False)
    cree_le = models.DateTimeField("depuis le", auto_now_add=True)

    class Meta:
        verbose_name = "adhésion"
        verbose_name_plural = "adhésions"
        ordering = ["-animateur", "cree_le"]
        constraints = [
            models.UniqueConstraint(fields=["groupe", "membre"], name="une_adhesion_par_membre")
        ]

    def __str__(self):
        return f"{self.membre} dans {self.groupe}"


class Depart(models.Model):
    """
    Un membre a quitté un groupe de promo : le site ne l'y réinscrit pas d'office.
    Effacé s'il rejoint le groupe de lui-même.
    """

    groupe = models.ForeignKey(Groupe, on_delete=models.CASCADE, related_name="departs")
    membre = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="departs_de_groupes"
    )

    class Meta:
        verbose_name = "départ d'un groupe de promo"
        verbose_name_plural = "départs des groupes de promo"
        constraints = [
            models.UniqueConstraint(fields=["groupe", "membre"], name="un_depart_par_membre")
        ]

    def __str__(self):
        return f"{self.membre} a quitté {self.groupe}"
