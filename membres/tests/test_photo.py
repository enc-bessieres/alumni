import shutil
import tempfile
from io import BytesIO
from pathlib import Path

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image

from images.outils import TAILLE_MAX
from membres.models import Membre

DOSSIER_MEDIA_TEST = tempfile.mkdtemp()


def image(largeur=900, hauteur=600, remplissage=0):
    tampon = BytesIO()
    Image.new("RGB", (largeur, hauteur), "white").save(tampon, format="PNG")
    return SimpleUploadedFile("Jean Dupont.png", tampon.getvalue() + b"0" * remplissage)


@override_settings(MEDIA_ROOT=DOSSIER_MEDIA_TEST)
class PhotoDeProfilTests(TestCase):
    def setUp(self):
        self.membre = get_user_model().objects.create_user(
            email="membre@exemple.test",
            password="mot-de-passe-de-test",
            prenom="Jeanne",
            nom="Martin",
            statut_inscription=Membre.StatutInscription.VALIDEE,
        )
        self.client.force_login(self.membre)
        self.adresse = reverse("membres:photo")

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(DOSSIER_MEDIA_TEST, ignore_errors=True)

    def envoyer(self, **options):
        return self.client.post(self.adresse, {"photo": image(**options)}, follow=True)

    def test_un_visiteur_est_renvoye_a_la_connexion(self):
        self.client.logout()
        self.assertEqual(self.client.get(self.adresse).status_code, 302)

    def test_la_photo_est_recadree_en_carre_et_renommee(self):
        self.envoyer()
        self.membre.refresh_from_db()
        with Image.open(self.membre.photo.path) as photo:
            self.assertEqual(photo.size, (400, 400))
            self.assertEqual(photo.format, "JPEG")
        self.assertTrue(self.membre.photo.name.startswith("photos/"))
        self.assertNotIn("Dupont", self.membre.photo.name)

    def test_la_photo_remplace_les_initiales(self):
        reponse = self.client.get(reverse("membres:fiche", args=[self.membre.pk]))
        self.assertContains(reponse, ">JM</span>")
        self.envoyer()
        self.membre.refresh_from_db()
        reponse = self.client.get(reverse("membres:fiche", args=[self.membre.pk]))
        self.assertContains(reponse, f'src="{self.membre.photo.url}"')
        self.assertNotContains(reponse, ">JM</span>")

    def test_une_nouvelle_photo_efface_l_ancienne_du_serveur(self):
        self.envoyer()
        self.membre.refresh_from_db()
        ancienne = Path(self.membre.photo.path)
        self.envoyer()
        self.membre.refresh_from_db()
        self.assertFalse(ancienne.exists())
        self.assertTrue(Path(self.membre.photo.path).exists())

    def test_retirer_sa_photo_fait_revenir_les_initiales(self):
        self.envoyer()
        self.membre.refresh_from_db()
        fichier = Path(self.membre.photo.path)
        self.client.post(self.adresse, {"retirer": "1"})
        self.membre.refresh_from_db()
        self.assertFalse(self.membre.photo)
        self.assertFalse(fichier.exists())

    def test_une_photo_trop_lourde_est_refusee(self):
        reponse = self.envoyer(remplissage=TAILLE_MAX)
        self.assertContains(reponse, "ne doit pas dépasser 5 Mo")
        self.membre.refresh_from_db()
        self.assertFalse(self.membre.photo)

    def test_un_fichier_qui_n_est_pas_une_image_est_refuse(self):
        faux = SimpleUploadedFile("faux.png", b"pas une image")
        self.client.post(self.adresse, {"photo": faux})
        self.membre.refresh_from_db()
        self.assertFalse(self.membre.photo)

    def test_la_page_propose_la_webcam(self):
        reponse = self.client.get(self.adresse)
        self.assertContains(reponse, "js/photo-webcam.js")
        self.assertContains(reponse, "data-photo-ouvrir")
