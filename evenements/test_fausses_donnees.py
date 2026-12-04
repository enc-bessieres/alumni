"""Tests de la fabrique de faux événements et de son chargement via charger_donnees_dev."""

from datetime import timedelta
from io import StringIO

from django.core.management import call_command
from django.test import SimpleTestCase, TestCase, override_settings
from django.utils import timezone

from evenements.fausses_donnees import (
    NOMBRE_A_VENIR,
    NOMBRE_EVENEMENTS_PAR_DEFAUT,
    NOMBRE_PASSES,
    generer_evenements,
)
from evenements.models import Evenement

MOT_DE_PASSE_DE_TEST = "mot-de-passe-des-tests"


def charger_donnees(*arguments):
    sortie = StringIO()
    call_command("charger_donnees_dev", *arguments, stdout=sortie)
    return sortie.getvalue()


class GenererEvenementsTests(SimpleTestCase):
    def test_genere_six_evenements_a_venir_et_six_passes(self):
        reference = timezone.now()
        evenements = generer_evenements(reference=reference)

        self.assertEqual(len(evenements), NOMBRE_EVENEMENTS_PAR_DEFAUT)
        self.assertEqual(NOMBRE_A_VENIR, 6)
        self.assertEqual(NOMBRE_PASSES, 6)

        a_venir = [e for e in evenements if e["date_debut"] > reference]
        passes = [e for e in evenements if e["date_debut"] < reference]

        self.assertEqual(len(a_venir), 6)
        self.assertEqual(len(passes), 6)

        for evenement in evenements:
            self.assertIn("(exemple ", evenement["titre"])
            self.assertTrue(evenement["slug"])


@override_settings(DEBUG=True, MOT_DE_PASSE_DONNEES_DEV=MOT_DE_PASSE_DE_TEST)
class ChargerDonneesDevEvenementsTests(TestCase):
    def test_deux_lancements_donnent_douze_evenements_sans_doublon(self):
        charger_donnees("--nombre", "5")
        self.assertEqual(Evenement.objects.count(), 12)

        charger_donnees("--nombre", "5")
        self.assertEqual(Evenement.objects.count(), 12)

        maintenant = timezone.now()
        self.assertEqual(Evenement.objects.filter(date_debut__gt=maintenant).count(), 6)
        self.assertEqual(Evenement.objects.filter(date_debut__lt=maintenant).count(), 6)
        for evenement in Evenement.objects.all():
            self.assertIsNotNone(evenement.organisateur)

    def test_un_evenement_cree_a_la_main_n_est_pas_efface(self):
        evenement_manuel = Evenement.objects.create(
            titre="Assemblée générale officielle",
            slug="assemblee-generale-officielle",
            date_debut=timezone.now() + timedelta(days=10),
            lieu="Paris",
            publie=True,
        )

        charger_donnees("--nombre", "5")
        charger_donnees("--nombre", "5")

        self.assertTrue(Evenement.objects.filter(pk=evenement_manuel.pk).exists())
        self.assertEqual(Evenement.objects.count(), 13)
