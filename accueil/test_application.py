"""L'application installable : service worker, page hors ligne, proposition d'installation."""

from django.test import TestCase
from django.urls import reverse


class ApplicationInstallableTests(TestCase):
    def test_le_service_worker_est_servi_a_la_racine_et_jamais_mis_en_cache(self):
        reponse = self.client.get("/sw.js")
        self.assertEqual(reponse.status_code, 200)
        self.assertEqual(reponse["Content-Type"], "text/javascript; charset=utf-8")
        self.assertIn("no-cache", reponse["Cache-Control"])
        self.assertContains(reponse, 'const HORS_LIGNE = "/hors-ligne/";')
        self.assertContains(reponse, "/static/css/site.css")

    def test_la_page_hors_ligne_est_la_meme_pour_tous(self):
        reponse = self.client.get(reverse("accueil:hors_ligne"))
        self.assertContains(reponse, "Vous êtes hors ligne")
        # Ni menu ni compte : elle est gardée en mémoire sur le téléphone.
        self.assertTemplateNotUsed(reponse, "base.html")
        self.assertNotContains(reponse, "{#")

    def test_chaque_page_propose_l_installation_cachee_par_defaut(self):
        reponse = self.client.get(reverse("membres:connexion"))
        self.assertContains(reponse, "js/installer.js")
        self.assertContains(reponse, "data-installer aria-label")
        self.assertContains(reponse, "data-installer-fermer")
