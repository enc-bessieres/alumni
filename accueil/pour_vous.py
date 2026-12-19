"""
« Pour vous » : ce que l'accueil montre à un membre validé, choisi d'après son profil. Ses
messages non lus, sa promo, les offres de son secteur, les prochains événements, les camarades
de sa promo et les coups de main à donner. Un visiteur garde l'accueil public.
"""

from django.db.models import Q
from django.utils import timezone

from entraide.models import Demande
from evenements.models import Evenement
from groupes.models import Groupe
from groupes.promos import inscrire
from membres.views import membres_de_l_annuaire
from messagerie.models import nb_conversations_non_lues
from offres.views import offres_publiees


def offres_pour(membre):
    """Trois offres de son secteur s'il l'a indiqué et qu'il y en a ; sinon les plus récentes."""
    offres = offres_publiees().order_by("-creee_le")
    if membre.secteur_id:
        du_secteur = list(offres.filter(secteur_id=membre.secteur_id)[:3])
        if du_secteur:
            return du_secteur, True
    return list(offres[:3]), False


def camarades_de(membre):
    """Les derniers inscrits de ses promos (même diplôme, même année), sans lui."""
    promos = Q()
    for diplome, promo in membre.formations.exclude(promo=None).values_list("diplome", "promo"):
        promos |= Q(formations__diplome=diplome, formations__promo=promo)
    if not promos:
        return []
    camarades = membres_de_l_annuaire().filter(promos).exclude(pk=membre.pk).distinct()
    return list(camarades.order_by("-cree_le")[:6])


def pour_vous(membre):
    # Son groupe de promo existe dès sa première visite, sans attendre qu'il ouvre les Groupes.
    inscrire([membre.pk])
    offres, du_secteur = offres_pour(membre)
    demandes = Demande.objects.filter(retire=False, reglee=False).exclude(auteur=membre)
    return {
        "non_lus": nb_conversations_non_lues(membre),
        # Son groupe de promo le plus récent, s'il en a un (groupes/promos.py).
        "promo": Groupe.objects.filter(
            statut=Groupe.Statut.VALIDE, promo__isnull=False, adhesions__membre=membre
        )
        .order_by("-promo")
        .first(),
        "nb_groupes": Groupe.objects.filter(
            statut=Groupe.Statut.VALIDE, adhesions__membre=membre
        ).count(),
        "offres": offres,
        "offres_du_secteur": du_secteur,
        "evenements": list(
            Evenement.objects.filter(publie=True, date_debut__gte=timezone.now()).order_by(
                "date_debut"
            )[:3]
        ),
        "camarades": camarades_de(membre),
        "nb_demandes": demandes.count(),
        "demandes": list(demandes.select_related("auteur", "sorte").order_by("-cree_le")[:2]),
    }
