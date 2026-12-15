import json
import shutil
import tempfile
from io import StringIO
from pathlib import Path

from django.core.management import CommandError, call_command
from django.test import TestCase, override_settings
from PIL import Image

from .models import Article

ARTICLE_FICTIF = {
    "adresse": "remise-des-diplomes-fictive",
    "titre": "Remise des diplômes (article fictif)",
    "resume": "Un article de test.",
    "contenu": "<p>Bravo à tous !</p><script>alert(1)</script>",
    "publie_le": "2024-06-28",
}


class AnciensArticlesTests(TestCase):
    def setUp(self):
        self.dossier = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.dossier, ignore_errors=True)

    def importer(self, articles):
        fichier = self.dossier / "anciens-articles.json"
        fichier.write_text(json.dumps(articles), encoding="utf-8")
        call_command("importer_anciens_articles", str(fichier), stdout=StringIO())

    def test_un_ancien_article_est_publie_avec_son_adresse_et_sa_date(self):
        self.importer([ARTICLE_FICTIF])
        article = Article.objects.get(slug="remise-des-diplomes-fictive")
        self.assertEqual(article.statut, Article.Statut.PUBLIE)
        self.assertEqual(article.publie_le.date().isoformat(), "2024-06-28")

    def test_le_contenu_est_nettoye(self):
        self.importer([ARTICLE_FICTIF])
        article = Article.objects.get()
        self.assertIn("Bravo à tous", article.contenu)
        self.assertNotIn("<script>", article.contenu)

    def test_relancer_la_commande_ne_cree_pas_de_doublon(self):
        self.importer([ARTICLE_FICTIF])
        self.importer([ARTICLE_FICTIF])
        self.assertEqual(Article.objects.count(), 1)

    def test_un_article_incomplet_arrete_tout(self):
        incomplet = {"adresse": "sans-titre", "contenu": "<p>Texte</p>", "publie_le": "2024-01-01"}
        with self.assertRaisesMessage(CommandError, "il manque titre"):
            self.importer([ARTICLE_FICTIF, incomplet])
        self.assertFalse(Article.objects.exists())

    def test_une_image_est_reprise_avec_sa_description(self):
        Image.new("RGB", (10, 10)).save(self.dossier / "photo.jpg")
        with override_settings(MEDIA_ROOT=self.dossier / "media"):
            self.importer(
                [{**ARTICLE_FICTIF, "image": "photo.jpg", "texte_alternatif": "Une photo fictive"}]
            )
        article = Article.objects.get()
        self.assertTrue(article.image)
        self.assertEqual(article.texte_alternatif, "Une photo fictive")

    def test_une_image_sans_description_est_refusee(self):
        Image.new("RGB", (10, 10)).save(self.dossier / "photo.jpg")
        with self.assertRaisesMessage(CommandError, "décrivez l'image"):
            self.importer([{**ARTICLE_FICTIF, "image": "photo.jpg"}])

    def test_une_adresse_trop_longue_est_refusee(self):
        trop_longue = {**ARTICLE_FICTIF, "adresse": "a" * 300}
        with self.assertRaisesMessage(CommandError, "l'adresse dépasse"):
            self.importer([trop_longue])

    def test_une_adresse_de_plus_de_50_caracteres_est_acceptee(self):
        longue = "une-ancienne-adresse-de-blog-qui-depasse-largement-cinquante-caracteres"
        self.importer([{**ARTICLE_FICTIF, "adresse": longue}])
        self.assertTrue(Article.objects.filter(slug=longue).exists())

    def test_une_adresse_avec_espace_ou_accent_est_refusee(self):
        for adresse in ("remise des diplomes", "remise-des-diplômes"):
            with self.subTest(adresse=adresse):
                with self.assertRaisesMessage(CommandError, "lettres sans accent"):
                    self.importer([{**ARTICLE_FICTIF, "adresse": adresse}])
                self.assertFalse(Article.objects.exists())

    def test_un_titre_ou_un_resume_trop_long_est_refuse(self):
        for champ, nom in (("titre", "le titre"), ("resume", "le résumé")):
            with self.subTest(champ=champ):
                with self.assertRaisesMessage(CommandError, f"{nom} dépasse 200 caractères"):
                    self.importer([{**ARTICLE_FICTIF, champ: "a" * 201}])
                self.assertFalse(Article.objects.exists())

    def test_une_adresse_en_double_dans_le_fichier_est_refusee(self):
        autre = {**ARTICLE_FICTIF, "titre": "Un autre article"}
        with self.assertRaisesMessage(CommandError, "Article n° 2 : l'adresse"):
            self.importer([ARTICLE_FICTIF, autre])
        self.assertFalse(Article.objects.exists())

    def test_un_fichier_qui_n_est_pas_une_liste_est_refuse(self):
        with self.assertRaisesMessage(CommandError, "une liste d'articles"):
            self.importer(ARTICLE_FICTIF)
        self.assertFalse(Article.objects.exists())

    def test_un_article_qui_n_est_pas_entre_accolades_est_refuse(self):
        with self.assertRaisesMessage(CommandError, "Article n° 1 : un article s'écrit"):
            self.importer(["remise-des-diplomes"])

    def test_un_champ_facultatif_a_null_est_accepte(self):
        self.importer([{**ARTICLE_FICTIF, "resume": None, "texte_alternatif": None}])

        self.assertEqual(Article.objects.get().resume, "")
