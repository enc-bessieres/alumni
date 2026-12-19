from django.shortcuts import render
from django.urls import reverse
from django.utils.http import urlencode
from django.views.decorators.http import require_GET

from membres.droits import reserve_aux_membres_valides

from .geocodage import villes_des_membres
from .models import Ville


@require_GET
@reserve_aux_membres_valides
def carte(request):
    """Où vivent les membres de l'annuaire : un rond par ville, grand comme leur nombre.

    Aucun membre n'est placé individuellement : la carte ne donne que des nombres par ville,
    et le détail passe par l'annuaire, qui applique ses règles (règle 5).
    """
    coordonnees = {
        ville.cle: ville
        for ville in Ville.objects.filter(latitude__isnull=False, longitude__isnull=False)
    }
    annuaire = reverse("membres:annuaire")
    points, hors_carte = [], 0
    for code, (_, nombre) in villes_des_membres().items():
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
                "lien": f"{annuaire}?{urlencode({'lieu': ville.nom})}",
            }
        )
    points.sort(key=lambda point: (-point["n"], point["nom"]))
    contexte = {
        "points": points,
        "total": sum(point["n"] for point in points),
        "hors_carte": hors_carte,
    }
    return render(request, "carte/carte.html", contexte)
