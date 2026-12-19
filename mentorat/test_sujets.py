"""Les sujets de mentorat de départ, chargés par la migration 0005."""

from django.test import TestCase

from .models import Sujet


class SujetsDeDepartTests(TestCase):
    def test_les_douze_sujets_sont_charges(self):
        noms = set(Sujet.objects.values_list("nom", flat=True))
        self.assertEqual(len(noms), 12)
        self.assertTrue({"Se lancer en indépendant", "Aborder un décideur"} <= noms)
