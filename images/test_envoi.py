import shutil
import tempfile
from io import BytesIO
from pathlib import Path

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image

from membres.models import Membre

DOSSIER_MEDIA_TEST = tempfile.mkdtemp()


def photo():
    tampon = BytesIO()
    Image.new("RGB", (40, 30), "white").save(tampon, format="PNG")
    return SimpleUploadedFile("Photo de Jean Dupont.png", tampon.getvalue())


@override_settings(MEDIA_ROOT=DOSSIER_MEDIA_TEST)
class EnvoiImageTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.membre = get_user_model().objects.create_user(
            email="membre@exemple.test",
            password="mot-de-passe-de-test",
            statut_inscription=Membre.StatutInscription.VALIDEE,
        )
        cls.adresse = reverse("images:envoyer") + "?CKEditorFuncNum=-1"

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(DOSSIER_MEDIA_TEST, ignore_errors=True)

    def test_un_visiteur_est_renvoye_a_la_connexion(self):
        reponse = self.client.get(self.adresse)
        self.assertEqual(reponse.status_code, 302)

    def test_un_membre_en_attente_ne_peut_pas_envoyer_d_image(self):
        self.membre.statut_inscription = Membre.StatutInscription.EN_ATTENTE
        self.membre.save()
        self.client.force_login(self.membre)
        reponse = self.client.post(
            self.adresse, {"image": photo(), "texte_alternatif": "Une photo"}
        )
        self.assertEqual(reponse.status_code, 403)
        self.assertFalse((Path(DOSSIER_MEDIA_TEST) / "articles" / "texte").exists())

    def test_un_membre_valide_envoie_une_image(self):
        self.client.force_login(self.membre)
        reponse = self.client.post(
            self.adresse,
            {"image": photo(), "texte_alternatif": "Une photo", "legende": "La légende"},
        )
        self.assertContains(reponse, 'data-numero="-1"')
        self.assertContains(reponse, 'data-texte-alternatif="Une photo"')
        self.assertContains(reponse, 'data-legende="La légende"')
        fichiers = list((Path(DOSSIER_MEDIA_TEST) / "articles" / "texte").iterdir())
        self.assertEqual(len(fichiers), 1)
        # Le nom d'origine, qui peut nommer quelqu'un, ne se retrouve pas dans l'adresse.
        self.assertNotIn("Dupont", fichiers[0].name)
        self.assertContains(reponse, f'data-adresse="/media/articles/texte/{fichiers[0].name}"')

    def test_le_texte_alternatif_est_obligatoire(self):
        self.client.force_login(self.membre)
        reponse = self.client.post(self.adresse, {"image": photo()})
        self.assertContains(reponse, "Ce champ est obligatoire")

    def test_un_fichier_qui_n_est_pas_une_image_est_refuse(self):
        self.client.force_login(self.membre)
        faux = SimpleUploadedFile("faux.png", b"pas une image")
        reponse = self.client.post(self.adresse, {"image": faux, "texte_alternatif": "Faux"})
        self.assertNotContains(reponse, "data-adresse")
