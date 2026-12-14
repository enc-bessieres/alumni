"""
Le mentorat : un membre se déclare mentor (il accompagne d'autres membres), mentoré (il
cherche un mentor) ou les deux, sur des sujets. Le rôle reprend la colonne `mentoring_role` de
l'export Datalumni (`mentor`, `mentee` ou `mentor / mentee`, docs/migration/export-reel.md) ;
les sujets et le nombre maximum de mentorés ne sont pas dans l'export.
"""

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import F, Q

# À confirmer avec l'ENC : combien de mentorés un mentor peut-il suivre en même temps ?
NB_MAX_MENTORES = 10
LONGUEUR_MAX_DEMANDE = 1000


class Sujet(models.Model):
    """Un sujet de mentorat (les « types de mentorat » de Datalumni), saisi dans le back-office."""

    nom = models.CharField("nom", max_length=100, unique=True)

    class Meta:
        verbose_name = "sujet de mentorat"
        verbose_name_plural = "sujets de mentorat"
        ordering = ["nom"]

    def __str__(self):
        return self.nom


class ProfilMentorat(models.Model):
    """
    Ce qu'un membre propose ou cherche. Il n'existe que si le membre participe au mentorat :
    un membre qui arrête supprime son profil.
    """

    class Role(models.TextChoices):
        MENTOR = "mentor", "Mentor"
        MENTORE = "mentore", "Mentoré"
        LES_DEUX = "mentor_et_mentore", "Mentor et mentoré"

    # Un seul profil par membre ; il disparaît avec le compte (suppression RGPD).
    membre = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="profil_mentorat",
        verbose_name="membre",
    )
    role = models.CharField("rôle", max_length=20, choices=Role.choices)
    sujets = models.ManyToManyField(
        Sujet, blank=True, related_name="profils", verbose_name="sujets"
    )
    nb_max_mentores = models.PositiveSmallIntegerField(
        "nombre maximum de mentorés",
        default=1,
        validators=[MinValueValidator(1), MaxValueValidator(NB_MAX_MENTORES)],
        help_text="Pour un mentor : combien de membres il peut accompagner en même temps.",
    )
    modifie_le = models.DateTimeField("modifié le", auto_now=True)

    class Meta:
        verbose_name = "profil de mentorat"
        verbose_name_plural = "profils de mentorat"
        ordering = ["membre__nom", "membre__prenom"]

    def __str__(self):
        return f"{self.membre} ({self.get_role_display()})"

    @property
    def accompagne(self):
        """Vrai pour un mentor, y compris un membre à la fois mentor et mentoré."""
        return self.role in (self.Role.MENTOR, self.Role.LES_DEUX)

    def est_complet(self):
        """Le mentor accompagne-t-il déjà autant de membres qu'il l'a choisi ?"""
        en_cours = self.membre.relations_comme_mentor.filter(statut=Relation.Statut.ACCEPTEE)
        return en_cours.count() >= self.nb_max_mentores


class Relation(models.Model):
    """
    Un membre sollicite un mentor, qui accepte ou refuse. Une relation acceptée prend fin quand
    l'un ou l'autre le décide.
    """

    class Statut(models.TextChoices):
        EN_ATTENTE = "en_attente", "En attente"
        ACCEPTEE = "acceptee", "Acceptée"
        REFUSEE = "refusee", "Refusée"
        # L'un ou l'autre a mis fin à la relation : le mentor retrouve une place.
        TERMINEE = "terminee", "Terminée"

    EN_COURS = (Statut.EN_ATTENTE, Statut.ACCEPTEE)

    # Une relation disparaît avec le compte de l'un ou de l'autre (suppression RGPD).
    mentor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="relations_comme_mentor",
        verbose_name="mentor",
    )
    mentore = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="relations_comme_mentore",
        verbose_name="mentoré",
    )
    message = models.TextField("message", max_length=LONGUEUR_MAX_DEMANDE)
    statut = models.CharField(
        "statut", max_length=20, choices=Statut.choices, default=Statut.EN_ATTENTE
    )
    demandee_le = models.DateTimeField("demandée le", auto_now_add=True)
    repondue_le = models.DateTimeField("répondue le", null=True, blank=True)
    terminee_le = models.DateTimeField("terminée le", null=True, blank=True)

    class Meta:
        verbose_name = "relation de mentorat"
        verbose_name_plural = "relations de mentorat"
        ordering = ["-demandee_le", "-pk"]
        constraints = [
            # Une seule demande en attente ou relation en cours entre deux mêmes membres.
            models.UniqueConstraint(
                fields=["mentor", "mentore"],
                condition=Q(statut__in=["en_attente", "acceptee"]),
                name="une_seule_relation_en_cours",
            ),
            models.CheckConstraint(condition=~Q(mentor=F("mentore")), name="pas_son_propre_mentor"),
        ]

    def __str__(self):
        return f"{self.mentore} → {self.mentor} ({self.get_statut_display()})"


class RetourExperience(models.Model):
    """
    Une fois la relation terminée, le mentor et le mentoré peuvent chacun dire, une fois, ce
    qu'elle leur a apporté. Seule l'école le lit, dans le back-office (droits.py) : un retour
    n'est jamais affiché aux autres membres (règle 5).
    """

    relation = models.ForeignKey(
        Relation, on_delete=models.CASCADE, related_name="retours", verbose_name="relation"
    )
    auteur = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="retours_de_mentorat",
        verbose_name="auteur",
    )
    texte = models.TextField("retour d'expérience", max_length=LONGUEUR_MAX_DEMANDE)
    ecrit_le = models.DateTimeField("écrit le", auto_now_add=True)

    class Meta:
        verbose_name = "retour d'expérience"
        verbose_name_plural = "retours d'expérience"
        ordering = ["-ecrit_le", "-pk"]
        constraints = [
            models.UniqueConstraint(fields=["relation", "auteur"], name="un_retour_par_auteur"),
        ]

    def __str__(self):
        return f"Retour de {self.auteur} sur {self.relation}"
