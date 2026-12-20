from django.shortcuts import render
from django.urls import reverse
from django.utils.http import urlencode
from django.views.decorators.http import require_GET

from membres.droits import reserve_aux_membres_valides
from membres.forms import FiltresAnnuaire
from membres.views import filtrer, membres_de_l_annuaire

from .geocodage import villes_des_membres
from .models import Ville

# Les filtres de l'annuaire qui ont un sens sur une carte (pas la ville, ni le tri).
FILTRES = ["q", "categorie", "site", "diplome", "promo", "secteur", "recherche"]


@require_GET
@reserve_aux_membres_valides
def carte(request):
    """Où vivent les membres de l'annuaire : un rond par ville, grand comme leur nombre.

    Aucun membre n'est placé individuellement : la carte ne donne que des nombres par ville,
    et le détail passe par l'annuaire, qui applique ses règles (règle 5).
    """
    # Les mêmes filtres que l'annuaire, avec les mêmes noms dans l'adresse : une recherche passe
    # de la carte à l'annuaire par un simple lien. Une valeur invalide est ignorée.
    formulaire = FiltresAnnuaire(request.GET)
    formulaire.is_valid()
    membres = filtrer(membres_de_l_annuaire(), formulaire.cleaned_data)
    filtres = {champ: request.GET[champ] for champ in FILTRES if formulaire.cleaned_data.get(champ)}
    coordonnees = {
        ville.cle: ville
        for ville in Ville.objects.filter(latitude__isnull=False, longitude__isnull=False)
    }
    annuaire = reverse("membres:annuaire")
    points, hors_carte = [], 0
    for code, (_, nombre) in villes_des_membres(membres).items():
        ville = coordonnees.get(code)
        if ville is None:
            hors_carte += nombre
            continue
        points.append(
            {
                "nom": ville.nom,
                "lat": ville.latitude,
                "lon": ville.longitude,
                "n": nombre,
                # Le lien garde les filtres : « BTS SIO, promo 2020, à Lyon ».
                "lien": f"{annuaire}?{urlencode({'lieu': ville.nom, **filtres})}",
            }
        )
    points.sort(key=lambda point: (-point["n"], point["nom"]))
    contexte = {
        "champs": [formulaire[champ] for champ in FILTRES],
        "filtree": bool(filtres),
        "points": points,
        "total": sum(point["n"] for point in points),
        "hors_carte": hors_carte,
    }
    return render(request, "carte/carte.html", contexte)
