"""
Charge les fausses données de développement (issue #10 et événements). Jamais de données réelles.

Les sites, niveaux et diplômes sont déjà dans la base : la migration 0002 de `referentiels`
les crée. Cette commande ajoute des faux membres, leur parcours (diplômes et promos)
ainsi que des faux événements (6 à venir et 6 passés) organisés par de faux membres.

Elle est rejouable : la relancer remet la base dans le même état. Elle efface d'abord les
faux membres et les faux événements (slugs factices), puis les recrée. Les comptes et les
événements créés à la main ne sont jamais touchés.
"""

from allauth.account.models import EmailAddress
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import make_password
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from accueil.fausses_donnees import NOMBRE_PAR_DEFAUT, generer_membres
from evenements.fausses_donnees import generer_evenements
from evenements.models import Evenement
from referentiels.models import Diplome, Formation, Site

FAUSSES_ADRESSES = r"^[a-z0-9]+\.[a-z0-9]+\.[0-9]+@exemple\.test$"
PREFIXES_FAUX_EVENEMENTS = ("soiree-alumni-exemple-", "atelier-alumni-exemple-")


class Command(BaseCommand):
    help = "Charge les fausses données de développement. Jamais de données réelles."

    def add_arguments(self, parser):
        parser.add_argument(
            "--nombre",
            type=int,
            default=NOMBRE_PAR_DEFAUT,
            help=f"nombre de faux membres ({NOMBRE_PAR_DEFAUT} par défaut, comme l'annuaire)",
        )
        parser.add_argument(
            "--graine", type=int, default=2026, help="graine du tirage (2026 par défaut)"
        )

    @transaction.atomic
    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError("Commande réservée au développement (DJANGO_DEBUG=1 dans .env).")

        Membre = get_user_model()
        faux = Membre.objects.filter(email__regex=FAUSSES_ADRESSES)
        supprimes = faux.count()
        faux.delete()

        empreinte = make_password(settings.MOT_DE_PASSE_DONNEES_DEV)

        diplomes = {d.nom: d for d in Diplome.objects.all()}
        sites = {s.nom: s for s in Site.objects.all()}
        membres = generer_membres(options["nombre"], options["graine"])
        membres_crees = []
        adresses = []
        for donnees in membres:
            parcours = donnees.pop("parcours")
            membre = Membre.objects.create(
                password=empreinte,
                statut_inscription=Membre.StatutInscription.VALIDEE,
                **donnees,
            )
            membres_crees.append(membre)
            Formation.objects.bulk_create(
                Formation(
                    membre=membre,
                    diplome=diplomes[etape["diplome"]],
                    site=sites[etape["site"]],
                    promo=etape["promo"],
                )
                for etape in parcours
            )
            adresses.append(
                EmailAddress(user=membre, email=membre.email, verified=True, primary=True)
            )
        EmailAddress.objects.bulk_create(adresses)

        faux_evenements_existants = Evenement.objects.filter(
            slug__regex=r"^(soiree-alumni-exemple-|atelier-alumni-exemple-)"
        )
        evenements_supprimes = faux_evenements_existants.count()
        faux_evenements_existants.delete()

        evenements_donnees = generer_evenements()
        for index, donnees_evenement in enumerate(evenements_donnees):
            donnees_evenement.pop("est_faux_evenement", None)
            organisateur = (
                membres_crees[index % len(membres_crees)] if membres_crees else None
            )
            Evenement.objects.create(
                organisateur=organisateur,
                **donnees_evenement,
            )

        self.stdout.write(
            self.style.SUCCESS(
                f"{supprimes} faux membres supprimés, {len(membres)} créés ; "
                f"{evenements_supprimes} faux événements supprimés, "
                f"{len(evenements_donnees)} créés. "
                "Mot de passe commun : MOT_DE_PASSE_DONNEES_DEV dans .env."
            )
        )
