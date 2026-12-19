from django.core.management.base import BaseCommand

from carte.geocodage import geocoder_les_villes


class Command(BaseCommand):
    help = "Cherche les coordonnées des villes des membres, pour la carte. Rejouable."

    def handle(self, *args, **options):
        trouvees, introuvables = geocoder_les_villes()
        self.stdout.write(
            f"{trouvees} ville(s) placée(s) sur la carte, {introuvables} introuvable(s) "
            "(à compléter dans le back-office › Villes)."
        )
