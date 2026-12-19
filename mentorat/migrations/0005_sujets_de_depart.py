"""
Les sujets de mentorat de départ, validés par Timothée Robert le 20 décembre 2026.

Cette migration ne passe qu'une fois : ensuite, c'est le back-office qui fait foi. Un sujet
supprimé ou ajouté par l'administrateur n'est ni recréé ni effacé par une mise à jour du site.
"""

from django.db import migrations

SUJETS = [
    "Aborder un décideur",
    "Changer de voie, se reconvertir",
    "Choisir sa poursuite d'études après un BTS",
    "Construire son réseau professionnel",
    "Créer ou reprendre une entreprise",
    "Découvrir un métier ou un secteur",
    "Décrocher son premier emploi",
    "Étudier ou travailler à l'étranger",
    "Réussir les concours après une prépa",
    "Se lancer en indépendant",
    "Trouver une alternance",
    "Vers l'expertise comptable : DCG, DSCG, DEC",
]


def charger(apps, schema_editor):
    Sujet = apps.get_model("mentorat", "Sujet")
    for nom in SUJETS:
        Sujet.objects.get_or_create(nom=nom)


class Migration(migrations.Migration):
    dependencies = [("mentorat", "0004_retour_d_experience")]

    # Revenir en arrière ne supprime rien : des mentors ont pu choisir ces sujets.
    operations = [migrations.RunPython(charger, migrations.RunPython.noop)]
