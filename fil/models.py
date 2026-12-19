from datetime import timedelta

from django.conf import settings
from django.db import models


class Post(models.Model):
    auteur = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="posts",
        verbose_name="auteur",
    )
    texte = models.TextField("texte", max_length=3000)
    retire = models.BooleanField("retiré", default=False)
    cree_le = models.DateTimeField("publié le", auto_now_add=True)
    modifie_le = models.DateTimeField("modifié le", auto_now=True)

    class Meta:
        ordering = ["-cree_le"]
        verbose_name = "post"
        verbose_name_plural = "posts"

    def __str__(self):
        return f"Post de {self.auteur} du {self.cree_le:%d/%m/%Y}"

    @property
    def est_modifie(self):
        return self.modifie_le - self.cree_le > timedelta(seconds=1)


class Commentaire(models.Model):
    post = models.ForeignKey(
        Post, on_delete=models.CASCADE, related_name="commentaires", verbose_name="post"
    )
    auteur = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="commentaires_posts",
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
        return f"Commentaire de {self.auteur} sur le post n° {self.post.pk}"

    @property
    def est_modifie(self):
        return self.modifie_le - self.cree_le > timedelta(seconds=1)


class Jaime(models.Model):
    """Un membre aime un post. On affiche le nombre, jamais la liste de qui a aimé (#147)."""

    post = models.ForeignKey(
        Post, on_delete=models.CASCADE, related_name="jaimes", verbose_name="post"
    )
    # Le blog utilise déjà « jaimes » sur le membre.
    membre = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="jaimes_posts",
        verbose_name="membre",
    )
    cree_le = models.DateTimeField("aimé le", auto_now_add=True)

    class Meta:
        verbose_name = "J'aime"
        verbose_name_plural = "J'aime"
        constraints = [
            models.UniqueConstraint(fields=["post", "membre"], name="un_jaime_par_membre_et_post")
        ]

    def __str__(self):
        return f"{self.membre} aime le post n° {self.post_id}"
