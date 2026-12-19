from datetime import timedelta
from importlib import import_module

from django.apps import apps
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import Page

migration = import_module("pages_libres.migrations.0004_texte_des_cgu")


def adresse(slug):
    return reverse("pages_libres:detail", args=[slug])


class TexteDesCguTests(TestCase):
    def test_les_cgu_sont_remplies(self):
        reponse = self.client.get(adresse("cgu"))

        self.assertContains(reponse, "<h2>Préambule</h2>", html=True)
        self.assertNotContains(reponse, "À COMPLÉTER : conditions générales")

    def test_la_confidentialite_est_remplie(self):
        reponse = self.client.get(adresse("confidentialite"))

        self.assertContains(reponse, "Durée de conservation des données")
        self.assertNotContains(reponse, "À COMPLÉTER : politique de confidentialité")

    def test_les_cgu_renvoient_vers_la_confidentialite(self):
        reponse = self.client.get(adresse("cgu"))

        self.assertContains(reponse, f'href="{adresse("confidentialite")}"')

    def test_une_page_deja_remplie_n_est_pas_ecrasee(self):
        Page.objects.filter(slug="cgu").update(contenu="<p>Texte saisi dans le back-office</p>")

        migration.remplir_les_pages(apps, None)

        self.assertEqual(
            Page.objects.get(slug="cgu").contenu, "<p>Texte saisi dans le back-office</p>"
        )

    def test_la_migration_met_a_jour_la_date_de_modification(self):
        ancienne = timezone.now() - timedelta(days=30)
        Page.objects.filter(slug="cgu").update(
            contenu="<p>À COMPLÉTER : CGU</p>", modifiee_le=ancienne
        )

        migration.remplir_les_pages(apps, None)

        page = Page.objects.get(slug="cgu")
        self.assertEqual(timezone.localdate(page.modifiee_le), timezone.localdate())
