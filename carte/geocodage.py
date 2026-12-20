"""
Trouver les coordonnées des villes des membres, avec le service public des communes
(https://geo.api.gouv.fr, gratuit, sans clé). Seul le nom de la ville est envoyé, jamais
celui d'un membre. Lancé par la commande geocoder_villes, pas pendant l'affichage d'une page.
"""

import json
import logging
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import urlopen

from membres.models import Experience
from membres.views import membres_de_l_annuaire

from .models import Ville, cle

logger = logging.getLogger(__name__)

API = "https://geo.api.gouv.fr/communes"


def chercher(nom):
    """(latitude, longitude) de la commune française la plus peuplée de ce nom, ou None."""
    parametres = urlencode({"nom": nom, "fields": "centre", "boost": "population", "limit": 1})
    try:
        with urlopen(f"{API}?{parametres}", timeout=10) as reponse:  # noqa: S310 (adresse fixe)
            communes = json.load(reponse)
    except (URLError, TimeoutError, ValueError):
        logger.warning("Ville non cherchée (service injoignable) : %s", nom)
        raise
    if not communes:
        return None
    longitude, latitude = communes[0]["centre"]["coordinates"]
    return latitude, longitude


def ville_de(membre_localisation, lieu_du_poste):
    """La ville d'un membre : celle de son profil, sinon celle de son poste actuel."""
    return (membre_localisation or lieu_du_poste or "").strip()


def villes_des_membres(membres=None):
    """Le nombre de membres par ville : {clé: (nom affiché, nombre)}.

    Sans argument, tous les membres de l'annuaire ; la carte passe les membres filtrés.
    """
    if membres is None:
        membres = membres_de_l_annuaire()
    postes = dict(
        Experience.objects.filter(fin=None)
        .exclude(lieu="")
        .order_by("debut")
        .values_list("membre_id", "lieu")
    )
    villes = {}
    for pk, localisation in membres.values_list("pk", "localisation"):
        nom = ville_de(localisation, postes.get(pk))
        if cle(nom):
            # Le nom affiché est la première écriture rencontrée.
            premier_nom, nombre = villes.get(cle(nom), (nom, 0))
            villes[cle(nom)] = (premier_nom, nombre + 1)
    return villes


def geocoder_les_villes():
    """Cherche les villes pas encore connues. Renvoie (trouvées, introuvables)."""
    connues = set(Ville.objects.values_list("cle", flat=True))
    trouvees = introuvables = 0
    for code, (nom, _) in villes_des_membres().items():
        if code in connues:
            continue
        try:
            coordonnees = chercher(nom)
        except (URLError, TimeoutError, ValueError):
            continue  # on réessaiera au prochain passage
        latitude, longitude = coordonnees or (None, None)
        Ville.objects.create(nom=nom, latitude=latitude, longitude=longitude)
        trouvees += coordonnees is not None
        introuvables += coordonnees is None
    return trouvees, introuvables
