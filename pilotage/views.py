import csv

from django.contrib.auth.decorators import permission_required
from django.http import HttpResponse
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.http import require_GET

from membres.droits import reserve_aux_membres_valides

from .indicateurs import PERIODES, tableau

PERMISSION = "pilotage.voir_le_tableau_de_bord"


def periode(request):
    """?periode=30, 90 ou 365 ; toute autre valeur donne 30 jours."""
    try:
        jours = int(request.GET.get("periode", 30))
    except ValueError:
        jours = 30
    return jours if jours in PERIODES else 30


@require_GET
@reserve_aux_membres_valides
@permission_required(PERMISSION, raise_exception=True)
def tableau_de_bord(request):
    """Le pilotage du réseau : qui est là, qui manque, ce qui vit, ce qui attend une décision."""
    jours = periode(request)
    contexte = tableau(jours) | {
        "jours": jours,
        "periodes": PERIODES,
        "periode": PERIODES[jours],
        "a_jour_le": timezone.now(),
    }
    return render(request, "pilotage/tableau.html", contexte)


@require_GET
@reserve_aux_membres_valides
@permission_required(PERMISSION, raise_exception=True)
def export(request):
    """Tous les chiffres du tableau dans un fichier que le tableur ouvre : rubrique, indicateur,
    valeur. Aucun nom de membre : seulement des nombres."""
    jours = periode(request)
    donnees = tableau(jours)
    jour = timezone.localdate().isoformat()
    reponse = HttpResponse(content_type="text/csv; charset=utf-8")
    reponse["Content-Disposition"] = f'attachment; filename="pilotage-alumni-{jour}.csv"'
    reponse.write("\ufeff")  # pour qu'Excel lise les accents
    fichier = csv.writer(reponse, delimiter=";")
    fichier.writerow(["Rubrique", "Indicateur", "Valeur", "Complément"])
    ensemble = donnees["ensemble"]
    for nom, valeur, complement in [
        ("Comptes", ensemble["comptes"], ""),
        ("Membres activés", ensemble["membres"], f"{ensemble['taux_activation']} %"),
        ("Comptes jamais ouverts", ensemble["dormants"], ""),
        ("Visibles dans l'annuaire", ensemble["annuaire"], ""),
        (
            f"Connectés sur {PERIODES[jours]}",
            ensemble["connectes"],
            f"{ensemble['taux_connectes']} %",
        ),
        (f"Arrivés sur {PERIODES[jours]}", ensemble["arrives"], ensemble["arrives_evolution"]),
    ]:
        fichier.writerow(["Vue d'ensemble", nom, valeur, complement])
    for mois in donnees["mois"]:
        fichier.writerow(["Arrivées par mois", mois["nom"], mois["n"], ""])
    for rubrique, code in [
        ("Activation par catégorie", "par_categorie"),
        ("Activation par diplôme", "par_diplome"),
        ("Activation par décennie de promo", "par_decennie"),
    ]:
        for ligne in donnees[code]:
            complement = f"{ligne['membres']} activés ({ligne['taux']} %)"
            fichier.writerow([rubrique, ligne["nom"], ligne["comptes"], complement])
    for ligne in donnees["profils"]:
        fichier.writerow(["Profils", ligne["nom"], ligne["n"], f"{ligne['part']} %"])
    for rubrique, code in [
        ("Entreprises", "entreprises"),
        ("Secteurs", "secteurs"),
        ("Villes", "villes"),
    ]:
        for ligne in donnees["carrieres"][code]:
            fichier.writerow([rubrique, ligne["nom"], ligne["n"], ""])
    for bloc in donnees["activite"]:
        for mesure in bloc["mesures"]:
            rubrique = f"{bloc['titre']} ({PERIODES[jours]})"
            fichier.writerow([rubrique, mesure["nom"], mesure["n"], mesure["evolution"]])
    for nom, nombre, _ in donnees["a_traiter"]:
        fichier.writerow(["À traiter", nom, nombre, ""])
    return reponse
