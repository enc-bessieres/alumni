import shutil
import tempfile
from io import BytesIO

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image

from images.outils import TAILLE_MAX
from membres.models import Membre

from .models import Article

DOSSIER_MEDIA_TEST = tempfile.mkdtemp()


def photo(remplissage=0):
    """Une petite image PNG ; « remplissage » l'alourdit d'autant d'octets, sans l'abîmer."""
    tampon = BytesIO()
    Image.new("RGB", (40, 30), "white").save(tampon, format="PNG")
    return SimpleUploadedFile("photo.png", tampon.getvalue() + b"0" * remplissage)


@override_settings(MEDIA_ROOT=DOSSIER_MEDIA_TEST)
class EcrireAvecImageTests(TestCase):
    """L'image de tête se choisit depuis « Écrire un article » (issue #191)."""

    def setUp(self):
        membre = get_user_model().objects.create_user(
            email="membre@exemple.test",
            password="mot-de-passe-de-test",
            statut_inscription=Membre.StatutInscription.VALIDEE,
        )
        self.client.force_login(membre)
        self.donnees = {"titre": "Mon stage", "resume": "", "contenu": "<p>Bonjour</p>"}

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(DOSSIER_MEDIA_TEST, ignore_errors=True)

    def test_un_article_avec_image_et_texte_alternatif_est_publie(self):
        self.client.post(
            reverse("blog:ecrire"),
            self.donnees | {"image": photo(), "texte_alternatif": "L'équipe du stage"},
        )
        article = Article.objects.get()
        self.assertEqual(article.statut, Article.Statut.PUBLIE)
        self.assertTrue(article.image.name.startswith("articles/"))
        self.assertEqual(article.texte_alternatif, "L'équipe du stage")

    def test_une_image_sans_texte_alternatif_est_refusee(self):
        reponse = self.client.post(reverse("blog:ecrire"), self.donnees | {"image": photo()})
        self.assertContains(reponse, "Décrivez l&#x27;image en une phrase.")
        self.assertFalse(Article.objects.exists())

    def test_une_image_de_plus_de_5_mo_est_refusee(self):
        reponse = self.client.post(
            reverse("blog:ecrire"),
            self.donnees | {"image": photo(TAILLE_MAX), "texte_alternatif": "Trop lourde"},
        )
        self.assertContains(reponse, "ne doit pas dépasser 5 Mo")
        self.assertFalse(Article.objects.exists())

    def test_un_article_sans_image_est_toujours_publie(self):
        self.client.post(reverse("blog:ecrire"), self.donnees)
        self.assertEqual(Article.objects.get().image.name, "")
