"""Les anciens liens de Datalumni (#159)."""

import uuid

from django.test import TestCase
from django.urls import reverse

from datalumni.importation import importer
from datalumni.tests.test_importation import ligne
from membres.models import Membre

ANNUAIRE = reverse("membres:annuaire")


class AnciensLiensTests(TestCase):
    def test_un_profil_mene_a_la_fiche_du_membre_avec_ou_sans_slash(self):
        donnees = ligne()
        importer([donnees])
        fiche = reverse("membres:fiche", args=[Membre.objects.get().pk])

        for adresse in (f"/profile/{donnees['user_id']}", f"/profile/{donnees['user_id']}/"):
            reponse = self.client.get(adresse)
            self.assertRedirects(reponse, fiche, status_code=302, fetch_redirect_response=False)

    def test_un_profil_inconnu_mene_a_l_annuaire(self):
        reponse = self.client.get(f"/profile/{uuid.uuid4()}")
        self.assertRedirects(reponse, ANNUAIRE, status_code=302, fetch_redirect_response=False)

    def test_un_membre_cache_ne_se_devine_pas(self):
        jamais_active = ligne(account_status="False")
        masque = ligne(visibility_directory="False", email="masque@exemple.test")
        importer([jamais_active, masque])

        for donnees in (jamais_active, masque):
            reponse = self.client.get(f"/profile/{donnees['user_id']}")
            self.assertRedirects(reponse, ANNUAIRE, status_code=302, fetch_redirect_response=False)

    def test_la_fiche_reste_reservee_aux_membres_connectes(self):
        donnees = ligne()
        importer([donnees])

        reponse = self.client.get(f"/profile/{donnees['user_id']}", follow=True)

        self.assertEqual(reponse.status_code, 200)
        self.assertTemplateUsed(reponse, "membres/connexion.html")

    def test_l_ancien_annuaire_mene_au_nouveau(self):
        for adresse in ("/directory", "/directory/"):
            reponse = self.client.get(adresse)
            self.assertRedirects(reponse, ANNUAIRE, status_code=301, fetch_redirect_response=False)

    def test_un_ancien_lien_du_blog_retrouve_l_article_de_meme_adresse(self):
        # Rien à coder : Django ajoute le « / » final. L'article repris garde son adresse.
        reponse = self.client.get("/blog/gala-des-anciens-2025")
        self.assertRedirects(
            reponse, "/blog/gala-des-anciens-2025/", status_code=301, fetch_redirect_response=False
        )
