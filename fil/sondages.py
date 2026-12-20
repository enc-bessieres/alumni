"""
Les sondages : un post du fil ou d'un groupe peut porter deux à quatre réponses. Chaque membre
qui peut lire le post vote une fois et peut changer d'avis ; les résultats s'affichent après le
vote (toujours pour l'auteur). On montre les totaux, jamais qui a voté quoi.
"""

from .models import Vote


def sondage(post, membre):
    """Ce qu'il faut pour afficher le sondage de ce post à ce membre, ou None sans sondage."""
    choix = list(post.choix.all())
    if not choix:
        return None
    votes = list(Vote.objects.filter(post=post).values_list("choix_id", "membre_id"))
    total = len(votes)
    le_mien = next((choix_id for choix_id, membre_id in votes if membre_id == membre.pk), None)
    for reponse in choix:
        reponse.n = sum(1 for choix_id, _ in votes if choix_id == reponse.pk)
        reponse.part = round(100 * reponse.n / total) if total else 0
        reponse.le_mien = reponse.pk == le_mien
    return {
        "post": post,
        "choix": choix,
        "total": total,
        "a_vote": le_mien is not None,
        "resultats": le_mien is not None or post.auteur_id == membre.pk,
    }


def voter(post, membre, choix):
    """Enregistre le vote, ou le remplace si le membre avait déjà voté."""
    Vote.objects.update_or_create(post=post, membre=membre, defaults={"choix": choix})
