"""
Rappelle aux inscrits les événements qui commencent dans les 24 heures.

    python manage.py rappeler_evenements           # envoie
    python manage.py rappeler_evenements --essai   # compte sans envoyer

À lancer toutes les heures : un inscrit n'est rappelé qu'une fois par événement.
"""

from django.core.management.base import BaseCommand

from evenements.rappels import a_rappeler, envoyer_les_rappels


class Command(BaseCommand):
    help = "Rappelle aux inscrits les événements qui commencent dans les 24 heures."

    def add_arguments(self, parser):
        parser.add_argument("--essai", action="store_true", help="Compte sans rien envoyer.")

    def handle(self, *args, essai, **options):
        if essai:
            self.stdout.write(f"{a_rappeler().count()} rappel(s) à envoyer (essai : rien envoyé).")
            return
        self.stdout.write(f"{envoyer_les_rappels()} rappel(s) envoyé(s).")
