from django import template

from ..models import nb_conversations_non_lues

register = template.Library()


@register.simple_tag
def conversations_non_lues(membre):
    """Le nombre de conversations non lues, pour la pastille de l'en-tête."""
    # Comme le reste de la zone membre, marche avec tout compte Django : un compte qui n'est
    # pas en base n'a pas de conversations.
    if getattr(membre, "pk", None) is None:
        return 0
    return nb_conversations_non_lues(membre)
