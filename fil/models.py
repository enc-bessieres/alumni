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
    # Vide : un post du fil, lu par tous les membres. Rempli : un post lu par ce groupe seulement.
    groupe = models.ForeignKey(
        "groupes.Groupe",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="posts",
        verbose_name="groupe",
    )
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


class Signalement(models.Model):
    """
    Un membre signale à l'équipe un post, un commentaire de post ou un commentaire d'article
    (#148, #150). Un seul modèle pour les trois : une seule liste à surveiller dans le
    back-office. Exactement une des trois cibles est remplie.
    """

    post = models.ForeignKey(
        Post, on_delete=models.CASCADE, null=True, blank=True, related_name="signalements"
    )
    commentaire = models.ForeignKey(
        Commentaire, on_delete=models.CASCADE, null=True, blank=True, related_name="signalements"
    )
    commentaire_article = models.ForeignKey(
        "blog.Commentaire",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="signalements",
        verbose_name="commentaire d'article",
    )
    # Le signalement reste pour l'équipe si le membre supprime son compte.
    membre = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        related_name="signalements_posts",
        verbose_name="signalé par",
    )
    motif = models.CharField("motif", max_length=200, blank=True)
    traite = models.BooleanField("traité", default=False)
    cree_le = models.DateTimeField("signalé le", auto_now_add=True)

    CIBLES = ("post", "commentaire", "commentaire_article")

    class Meta:
        verbose_name = "signalement"
        verbose_name_plural = "signalements"
        ordering = ["traite", "-cree_le"]
        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(post__isnull=False, commentaire=None, commentaire_article=None)
                    | models.Q(post=None, commentaire__isnull=False, commentaire_article=None)
                    | models.Q(post=None, commentaire=None, commentaire_article__isnull=False)
                ),
                name="signalement_une_seule_cible",
            ),
            # Un seul signalement par membre et par contenu.
            models.UniqueConstraint(fields=["membre", "post"], name="un_signalement_par_post"),
            models.UniqueConstraint(
                fields=["membre", "commentaire"], name="un_signalement_par_commentaire"
            ),
            models.UniqueConstraint(
                fields=["membre", "commentaire_article"],
                name="un_signalement_par_commentaire_d_article",
            ),
        ]

    def __str__(self):
        return f"Signalement : {self.cible}"

    @property
    def cible(self):
        return self.post or self.commentaire or self.commentaire_article


class Choix(models.Model):
    """
    Une réponse possible à un sondage. Un post est un sondage dès qu'il a des choix : sa
    question est le texte du post. Les choix sont fixés à la publication.
    """

    post = models.ForeignKey(
        Post, on_delete=models.CASCADE, related_name="choix", verbose_name="post"
    )
    texte = models.CharField("réponse", max_length=80)

    class Meta:
        ordering = ["pk"]
        verbose_name = "réponse de sondage"
        verbose_name_plural = "réponses de sondage"

    def __str__(self):
        return self.texte


class Vote(models.Model):
    """Le vote d'un membre à un sondage. On affiche les totaux, jamais qui a voté quoi."""

    post = models.ForeignKey(
        Post, on_delete=models.CASCADE, related_name="votes", verbose_name="post"
    )
    choix = models.ForeignKey(
        Choix, on_delete=models.CASCADE, related_name="votes", verbose_name="réponse"
    )
    membre = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="votes_sondages",
        verbose_name="membre",
    )

    class Meta:
        verbose_name = "vote"
        verbose_name_plural = "votes"
        constraints = [
            models.UniqueConstraint(fields=["post", "membre"], name="un_vote_par_sondage")
        ]

    def __str__(self):
        return f"Vote au sondage du post n° {self.post_id}"
