from django import template

from ..models import non_lues

register = template.Library()


@register.simple_tag
def notifications_non_lues(membre):
    """Le nombre de notifications non lues, pour la pastille du menu du compte."""
    if getattr(membre, "pk", None) is None:
        return 0
    return non_lues(membre).count()
