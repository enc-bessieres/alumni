from django import template

from ..models import Membre

register = template.Library()


@register.simple_tag
def inscriptions_a_valider(membre):
    """
    Le nombre d'inscriptions en attente, pour le lien du menu du compte vers la page des
    validateurs. Rien (None) pour qui n'a pas la permission : le lien ne s'affiche alors pas.
    La page elle-même reste protégée par cette même permission (membres/validation.py, règle 3).
    """
    # Comme le reste de la zone membre, marche avec tout compte Django : un compte qui n'est
    # pas en base n'a pas de permission.
    if getattr(membre, "pk", None) is None:
        return None
    if not membre.has_perm("membres.valider_inscription"):
        return None
    return Membre.objects.filter(statut_inscription=Membre.StatutInscription.EN_ATTENTE).count()
