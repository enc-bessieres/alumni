from django.test import TestCase
from django.urls import reverse


class CharteDuMentoratTests(TestCase):
    def test_la_charte_du_mentorat_est_remplie(self):
        reponse = self.client.get(reverse("pages_libres:detail", args=["charte-du-mentorat"]))

        self.assertContains(reponse, "<h2>2. Mise en relation</h2>", html=True)
        self.assertContains(reponse, "Mes relations de mentorat")
        self.assertNotContains(reponse, "À COMPLÉTER : charte du mentorat")
