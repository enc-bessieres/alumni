from django.test import SimpleTestCase

from accueil.fausses_offres import DOMAINE, generer_offres
from offres.models import Offre


class FaussesOffresTests(SimpleTestCase):
    def test_le_nombre_demande_est_genere(self):
        self.assertEqual(len(generer_offres(12)), 12)

    def test_toutes_les_adresses_sont_factices(self):
        for offre in generer_offres():
            self.assertTrue(offre["email_contact"].endswith(f"@{DOMAINE}"))

    def test_tous_les_statuts_sont_representes(self):
        statuts = {offre["statut"] for offre in generer_offres()}
        self.assertEqual(statuts, set(Offre.Statut.values))
