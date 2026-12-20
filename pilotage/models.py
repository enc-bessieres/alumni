from django.db import models


class Pilotage(models.Model):
    """
    Pas de table : ce modèle n'existe que pour porter la permission du tableau de bord, que
    Django rattache toujours à un modèle. Elle se donne par le groupe « Pilotage »
    (membres/droits.py, règle 3).
    """

    class Meta:
        managed = False
        default_permissions = ()
        permissions = [("voir_le_tableau_de_bord", "Peut voir le tableau de bord de pilotage")]

    def __str__(self):
        return "Pilotage"
