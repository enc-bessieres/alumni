from django import template

from fil.sondages import sondage

register = template.Library()


@register.inclusion_tag("fil/_sondage.html", takes_context=True)
def sondage_du_post(context, post):
    """Le sondage d'un post, s'il en a un : {% sondage_du_post post %}."""
    return {"sondage": sondage(post, context["user"])}
