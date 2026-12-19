"""
Les coups de main : un membre demande une aide ponctuelle (relire un CV, simuler un entretien,
vingt minutes sur un métier), un autre répond « Je peux aider » et la conversation s'ouvre.
Bien plus léger qu'une relation de mentorat : un seul échange suffit.
"""

from django.conf import settings
from django.db import models


class Sorte(models.Model):
    """
    Une sorte de coup de main (« Relire mon CV »), gérée dans le back-office. Les sortes de
    départ sont chargées par la migration 0002 ; ensuite le back-office fait foi.
    """

    # Le code sert d'adresse au filtre de la liste (?sorte=cv) : il ne change plus ensuite.
    code = models.SlugField("code", max_length=30, primary_key=True)
    nom = models.CharField("nom", max_length=60, help_text="Exemple : Relire mon CV")
    court = models.CharField(
        "nom court", max_length=20, help_text="Pour la pastille qui filtre la liste : CV"
    )
    symbole = models.CharField("symbole", max_length=8, default="🤝", help_text="Un émoji.")
    ordre = models.PositiveSmallIntegerField("ordre", default=100)

    class Meta:
        verbose_name = "sorte de coup de main"
        verbose_name_plural = "sortes de coup de main"
        ordering = ["ordre", "nom"]

    def __str__(self):
        return self.nom


class Demande(models.Model):
    auteur = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="coups_de_main_demandes",
        verbose_name="demandé par",
    )
    # PROTECT : une sorte qui a des demandes ne se supprime pas dans le back-office.
    sorte = models.ForeignKey(
        Sorte, on_delete=models.PROTECT, verbose_name="de quoi avez-vous besoin ?"
    )
    texte = models.TextField(
        "votre demande",
        max_length=600,
        help_text="Le poste visé, la date de l'entretien, le métier qui vous intéresse…",
    )
    reglee = models.BooleanField("réglée", default=False)
    retire = models.BooleanField("retirée par l'équipe", default=False)
    cree_le = models.DateTimeField("demandé le", auto_now_add=True)

    class Meta:
        verbose_name = "demande de coup de main"
        verbose_name_plural = "demandes de coup de main"
        ordering = ["reglee", "-cree_le"]

    def __str__(self):
        return f"{self.sorte} — {self.auteur}"

    def get_sorte_display(self):
        """Le nom de la sorte : les gabarits l'appelaient ainsi quand c'était une liste figée."""
        return self.sorte.nom

    @property
    def symbole(self):
        return self.sorte.symbole


class Aide(models.Model):
    """Un membre a répondu « Je peux aider » à une demande ; son auteur peut le remercier."""

    demande = models.ForeignKey(
        Demande, on_delete=models.CASCADE, related_name="aides", verbose_name="demande"
    )
    aidant = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="coups_de_main_donnes",
        verbose_name="aidant",
    )
    remerciee = models.BooleanField("remerciée", default=False)
    cree_le = models.DateTimeField("proposée le", auto_now_add=True)

    class Meta:
        verbose_name = "aide proposée"
        verbose_name_plural = "aides proposées"
        ordering = ["cree_le"]
        constraints = [
            models.UniqueConstraint(fields=["demande", "aidant"], name="une_aide_par_aidant")
        ]

    def __str__(self):
        return f"{self.aidant} aide {self.demande.auteur}"


def nb_coups_de_main(membre):
    """Les aides pour lesquelles ce membre a été remercié : affiché sur sa fiche."""
    return Aide.objects.filter(aidant=membre, remerciee=True).count()
