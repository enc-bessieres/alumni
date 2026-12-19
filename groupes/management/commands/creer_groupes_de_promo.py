from django.core.management.base import BaseCommand

from groupes.promos import inscrire


class Command(BaseCommand):
    help = (
        "Crée les groupes de promo et y inscrit les membres d'après leur parcours. À lancer "
        "après l'import des comptes ; peut être relancé sans risque."
    )

    def handle(self, *args, **options):
        self.stdout.write(self.style.SUCCESS(f"{inscrire()} adhésions créées."))
