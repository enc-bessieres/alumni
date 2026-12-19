"""
Les coups de main : un membre demande une aide ponctuelle (relire un CV, simuler un entretien,
vingt minutes sur un métier), un autre répond « Je peux aider » et la conversation s'ouvre.
Bien plus léger qu'une relation de mentorat : un seul échange suffit.
"""

from django.conf import settings
from django.db import models


class Demande(models.Model):
    class Sorte(models.TextChoices):
        CV = "cv", "Relire mon CV ou ma lettre"
        ENTRETIEN = "entretien", "Préparer un entretien"
        METIER = "metier", "Découvrir un métier (20 minutes)"
        STAGE = "stage", "Trouver un stage ou une alternance"
        ETUDES = "etudes", "Choisir ma poursuite d'études"
        AUTRE = "autre", "Autre coup de main"

    # Le symbole de la tuile, sur la carte d'une demande.
    SYMBOLES = {
        "cv": "📄",
        "entretien": "🎤",
        "metier": "☕",
        "stage": "🔎",
        "etudes": "🎓",
        "autre": "🤝",
    }

    # Le nom court de la pastille qui filtre la liste.
    COURTS = {
        "cv": "CV",
        "entretien": "Entretien",
        "metier": "Métier",
        "stage": "Stage, alternance",
        "etudes": "Études",
        "autre": "Autre",
    }

    auteur = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="coups_de_main_demandes",
        verbose_name="demandé par",
    )
    sorte = models.CharField("de quoi avez-vous besoin ?", max_length=10, choices=Sorte.choices)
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
        return f"{self.get_sorte_display()} — {self.auteur}"

    @property
    def symbole(self):
        return self.SYMBOLES[self.sorte]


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
