"""Le bouton « Smiley » des zones de texte : le script est servi partout, la liste est complète."""

import json
import re

from django.conf import settings
from django.test import TestCase
from django.urls import reverse

JS = settings.BASE_DIR / "static" / "js"


class SmileysTests(TestCase):
    def test_toutes_les_pages_chargent_le_bouton_et_savent_ou_est_la_liste(self):
        reponse = self.client.get(reverse("accueil:index"))
        self.assertContains(
            reponse,
            '<script src="/static/js/smileys.js" data-liste="/static/js/smileys-liste.js" defer>',
        )

    def test_la_liste_range_plus_de_mille_smileys_par_famille(self):
        texte = (JS / "smileys-liste.js").read_text(encoding="utf-8")
        familles = dict(json.loads(re.search(r"window\.SMILEYS = (\[.*\]);", texte, re.S)[1]))
        self.assertEqual(len(familles), 10)
        smileys = [smiley for suite in familles.values() for smiley in suite.split(" ")]
        self.assertGreater(len(smileys), 1500)
        self.assertEqual(len(smileys), len(set(smileys)))
        self.assertIn("😀", familles["Visages"])
        self.assertIn("🇫🇷", familles["Drapeaux"])
        self.assertIn("❤️", familles["Cœurs"])
        self.assertIn("🎓", familles["Activités"])
