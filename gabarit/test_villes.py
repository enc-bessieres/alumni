"""La suggestion de ville : les champs concernés portent data-ville, et le script est chargé."""

from pathlib import Path

from django.conf import settings
from django.test import TestCase
from django.urls import reverse

from membres.forms import FiltresAnnuaire, SituationForm
from offres.forms import AlerteForm, FiltresOffres, OffreForm


class VillesTests(TestCase):
    def test_le_script_est_charge_et_interroge_le_service_public(self):
        self.assertContains(self.client.get(reverse("accueil:index")), "js/villes.js")
        script = (Path(settings.BASE_DIR) / "static/js/villes.js").read_text(encoding="utf-8")
        self.assertIn("https://geo.api.gouv.fr/communes", script)

    def test_les_champs_de_ville_sont_marques(self):
        champs = [
            (SituationForm, "localisation"),
            (FiltresAnnuaire, "lieu"),
            (OffreForm, "lieu"),
            (FiltresOffres, "lieu"),
            (AlerteForm, "lieu"),
        ]
        for formulaire, champ in champs:
            with self.subTest(formulaire=formulaire.__name__):
                self.assertIn("data-ville", str(formulaire()[champ]))
