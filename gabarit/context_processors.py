"""Variables ajoutées à toutes les pages, pour que le gabarit les affiche."""

from django.conf import settings
from django.shortcuts import resolve_url
from django.urls import NoReverseMatch, reverse

from membres.droits import est_membre_valide

from .menu import MENU, NB_ENTREES_MOBILE, PIED_DE_PAGE


def _est_actif(url, chemin):
    """L'accueil n'est actif que sur « / » ; une autre entrée l'est aussi sur ses sous-pages."""
    if url == "/":
        return chemin == "/"
    return chemin.startswith(url)


def _entree(entree, chemin):
    url = reverse(entree.nom_url)
    sous = [_entree(page, chemin) for page in entree.sous]
    return {
        "libelle": entree.libelle,
        "libelle_court": entree.libelle_court or entree.libelle,
        "url": url,
        # Une entrée est active sur sa page, et sur celles de son sous-menu.
        "actif": _est_actif(url, chemin) or any(page["actif"] for page in sous),
        "sous": sous,
    }


def menu(request):
    entrees = [_entree(entree, request.path) for entree in MENU]
    mobile, reste = entrees[:NB_ENTREES_MOBILE], entrees[NB_ENTREES_MOBILE:]
    # Sur mobile, pas de survol : les pages d'un sous-menu que la barre ne montre pas
    # (« Coup de main ») passent dans « Plus », en tête.
    cachees = [page for entree in mobile for page in entree["sous"] if page["url"] != entree["url"]]
    return {
        "menu": entrees,
        "menu_mobile": mobile,
        "menu_plus": [*cachees, *[page for entree in reste for page in entree["sous"] or [entree]]],
        # Toutes les pages, sans regroupement : la liste du pied de page.
        "menu_a_plat": [page for entree in entrees for page in entree["sous"] or [entree]],
    }


def compte(request):
    """Ce que la zone membre affiche.

    La connexion et la déconnexion viennent de django-allauth, installé par Alex (issue #9) :
    tant que sa déconnexion n'existe pas, le bouton reste masqué.
    """
    try:
        url_deconnexion = reverse("account_logout")
    except NoReverseMatch:
        url_deconnexion = None

    # Les initiales passent par les méthodes standard d'un compte Django : elles marchent avec
    # le modèle Membre d'Alex comme avec le compte par défaut.
    membre = getattr(request, "user", None)
    initiales = ""
    if membre is not None and membre.is_authenticated:
        mots = membre.get_full_name().split() or [membre.get_username()]
        initiales = "".join(mot[0] for mot in mots[:2]).upper()

    return {
        "url_connexion": resolve_url(settings.LOGIN_URL),
        "url_deconnexion": url_deconnexion,
        "initiales": initiales,
        # Pour ne pas mener un membre en attente de validation vers une page qui lui est
        # refusée (Paramètres lui est ouvert, pas sa fiche ni le mentorat). La règle reste
        # celle de membres/droits.py (règle 3).
        "membre_valide": hasattr(membre, "statut_inscription") and est_membre_valide(membre),
    }


def pied_de_page(request):
    """Liens du pied de page vers les pages libres de Marie-Dominique (issue #12).

    Tant que son application « pages_libres » n'est pas installée, la liste reste vide
    et le pied de page garde son « À COMPLÉTER ».
    """
    try:
        liens = [
            {"libelle": lien.libelle, "url": reverse("pages_libres:detail", args=[lien.slug])}
            for lien in PIED_DE_PAGE
        ]
    except NoReverseMatch:
        liens = []
    return {"liens_du_pied": liens}
