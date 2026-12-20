"""
Les anniversaires de promo : l'année de ses 5, 10, 15 ans…, le groupe d'une promo affiche un
bandeau qui propose des retrouvailles, et ses membres sont prévenus une fois par la cloche du
site. Aucun e-mail : c'est une invitation, pas une relance.
"""

from django.urls import reverse
from django.utils import timezone

from notifications.models import notifier

from .models import Groupe


def a_annoncer():
    """Les groupes de promo qui fêtent un anniversaire cette année, pas encore annoncé."""
    annee = timezone.localdate().year
    groupes = Groupe.objects.filter(statut=Groupe.Statut.VALIDE, promo__isnull=False).exclude(
        anniversaire_annonce=annee
    )
    return [groupe for groupe in groupes if groupe.anniversaire]


def annoncer_les_anniversaires():
    """Prévient les membres de chaque groupe concerné. Renvoie (groupes, membres prévenus)."""
    annee = timezone.localdate().year
    groupes = a_annoncer()
    prevenus = 0
    for groupe in groupes:
        texte = (
            f"🎂 {groupe.nom} fête ses {groupe.anniversaire} ans cette année. "
            "Et si vous vous retrouviez ?"
        )
        for membre in groupe.membres.filter(is_active=True):
            notifier(membre, texte, reverse("groupes:detail", args=[groupe.slug]))
            prevenus += 1
        groupe.anniversaire_annonce = annee
        groupe.save(update_fields=["anniversaire_annonce"])
    return len(groupes), prevenus
