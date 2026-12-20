"""
Annonce aux membres des groupes de promo l'anniversaire de leur promo (5, 10, 15 ans…), par la
cloche du site.

    python manage.py annoncer_anniversaires_de_promo           # annonce
    python manage.py annoncer_anniversaires_de_promo --essai   # compte sans annoncer

Un anniversaire n'est annoncé qu'une fois par an : la commande peut tourner tous les jours.
"""

from django.core.management.base import BaseCommand

from groupes.anniversaires import a_annoncer, annoncer_les_anniversaires


class Command(BaseCommand):
    help = "Annonce aux groupes de promo l'anniversaire de leur promo (5, 10, 15 ans…)."

    def add_arguments(self, parser):
        parser.add_argument("--essai", action="store_true", help="Compte sans rien annoncer.")

    def handle(self, *args, essai, **options):
        if essai:
            self.stdout.write(f"{len(a_annoncer())} groupe(s) à prévenir (essai : rien annoncé).")
            return
        groupes, membres = annoncer_les_anniversaires()
        self.stdout.write(f"{groupes} groupe(s) prévenu(s), {membres} notification(s).")
