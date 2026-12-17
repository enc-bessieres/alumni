from django.test import TestCase
from django.urls import reverse


class CharteDuMentoratTests(TestCase):
    def test_la_charte_du_mentorat_est_remplie(self):
        reponse = self.client.get(reverse("pages_libres:detail", args=["charte-du-mentorat"]))

        self.assertContains(reponse, "<h2>2. Mise en relation</h2>", html=True)
        self.assertContains(reponse, "Mes relations de mentorat")
        self.assertNotContains(reponse, "À COMPLÉTER : charte du mentorat")


class AProposTests(TestCase):
    def test_l_a_propos_est_rempli(self):
        reponse = self.client.get(reverse("pages_libres:detail", args=["a-propos"]))

        self.assertContains(reponse, "<h2>Ce que vous y trouvez</h2>", html=True)
        self.assertContains(reponse, 'href="mailto:bessieres.alumni@enc-bessieres.org"')
        self.assertNotContains(reponse, "À COMPLÉTER : présentation")


class MentionsLegalesTests(TestCase):
    def test_les_mentions_legales_sont_remplies(self):
        reponse = self.client.get(reverse("pages_libres:detail", args=["mentions-legales"]))

        self.assertContains(reponse, "<h2>Éditeur du site</h2>", html=True)
        self.assertContains(reponse, 'href="/page/confidentialite/"')
        self.assertNotContains(reponse, "À COMPLÉTER : texte des mentions légales")
