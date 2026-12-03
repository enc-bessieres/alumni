"""
Charge les fausses données de développement (issue #10). Jamais de données réelles.

Les sites, niveaux et diplômes sont déjà dans la base : la migration 0002 de `referentiels`
les crée. Cette commande ajoute des faux membres et leur parcours (diplômes et promos).

Elle est rejouable : la relancer remet la base dans le même état. Elle efface d'abord les
faux membres (adresse de la forme prenom.nom.12@exemple.test), puis les recrée. Les comptes
créés à la main (createsuperuser, back-office) ne sont jamais touchés. Un faux membre passé
dans l'équipe est effacé comme les autres : les droits se donnent à un compte créé à la main.

Tous les faux membres ont le même mot de passe, connu de l'équipe : le réglage
MOT_DE_PASSE_DONNEES_DEV de config/settings.py, lu dans le fichier .env (voir .env.example).
Leur adresse est marquée vérifiée : ils se connectent directement par /compte/login/.
"""

from allauth.account.models import EmailAddress
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import make_password
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from accueil.fausses_donnees import NOMBRE_PAR_DEFAUT, generer_membres
from accueil.fausses_offres import generer_offres
from offres.models import Offre
from referentiels.models import Diplome, Formation, Secteur, Site, TypeDeContrat

# Les adresses que fabrique fausses_donnees.py, et seulement elles : « admin@exemple.test »
# n'a pas de numéro, il n'est donc jamais effacé.
FAUSSES_ADRESSES = r"^[a-z0-9]+\.[a-z0-9]+\.[0-9]+@exemple\.test$"
# Les fausses offres : leur adresse de contact est en @exemple.test, et rien d'autre.
FAUSSES_OFFRES = r"@exemple\.test$"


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

    @transaction.atomic  # tout ou rien : une erreur au 40ᵉ membre n'en laisse pas 39 en base
    def handle(self, *args, **options):
        # Garde-fou : en recette ou en production, cette commande effacerait des comptes et
        # créerait des comptes au mot de passe connu de tous.
        if not settings.DEBUG:
            raise CommandError("Commande réservée au développement (DJANGO_DEBUG=1 dans .env).")

        Membre = get_user_model()  # notre modèle Membre (AUTH_USER_MODEL)

        fausses_offres = Offre.objects.filter(email_contact__regex=FAUSSES_OFFRES)
        offres_supprimees = fausses_offres.count()
        fausses_offres.delete()

        # On les reconnaît à leur adresse seulement : la même adresse est recréée juste après,
        # donc un faux compte oublié ici ferait échouer la création (e-mail déjà pris).
        faux = Membre.objects.filter(email__regex=FAUSSES_ADRESSES)
        supprimes = faux.count()
        faux.delete()  # leurs formations et leurs adresses partent avec eux (CASCADE)

        # Le hachage est volontairement lent (~0,5 s) : on le calcule une seule fois et on
        # donne la même empreinte à tous les faux membres, au lieu d'attendre 10 minutes.
        empreinte = make_password(settings.MOT_DE_PASSE_DONNEES_DEV)

        # Une seule requête pour chaque référentiel, au lieu d'une par formation créée.
        diplomes = {d.nom: d for d in Diplome.objects.all()}
        sites = {s.nom: s for s in Site.objects.all()}
        membres = generer_membres(options["nombre"], options["graine"])
        adresses = []
        for donnees in membres:
            parcours = donnees.pop("parcours")  # ce n'est pas un champ du Membre
            membre = Membre.objects.create(
                password=empreinte,
                statut_inscription=Membre.StatutInscription.VALIDEE,
                **donnees,
            )
            Formation.objects.bulk_create(
                Formation(
                    membre=membre,
                    diplome=diplomes[etape["diplome"]],
                    site=sites[etape["site"]],
                    promo=etape["promo"],
                )
                for etape in parcours
            )
            # La connexion (django-allauth) demande une adresse vérifiée : sans cette ligne,
            # le faux membre serait renvoyé vers « vérifiez votre adresse ».
            adresses.append(
                EmailAddress(user=membre, email=membre.email, verified=True, primary=True)
            )
        EmailAddress.objects.bulk_create(adresses)  # une seule requête pour toutes les adresses

        # Les fausses offres : vrais types de contrat et secteurs, auteurs parmi les faux membres.
        contrats = {c.nom: c for c in TypeDeContrat.objects.all()}
        secteurs = list(Secteur.objects.all())
        auteurs = list(Membre.objects.filter(email__regex=FAUSSES_ADRESSES)[:5])
        nouvelles_offres = []
        for i, donnees in enumerate(generer_offres()):
            numero = donnees.pop("secteur_numero")
            nouvelles_offres.append(
                Offre(
                    type_de_contrat=contrats[donnees.pop("type_de_contrat")],
                    secteur=secteurs[numero % len(secteurs)] if secteurs else None,
                    auteur=auteurs[i % len(auteurs)] if auteurs and i % 2 == 0 else None,
                    **donnees,
                )
            )
        Offre.objects.bulk_create(nouvelles_offres)

        self.stdout.write(
            self.style.SUCCESS(
                f"{supprimes} faux membres supprimés, {len(membres)} créés. "
                f"{offres_supprimees} fausses offres supprimées, {len(nouvelles_offres)} créées. "
                "Mot de passe commun : MOT_DE_PASSE_DONNEES_DEV dans .env."
            )
        )
