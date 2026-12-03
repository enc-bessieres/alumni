from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import Article, Jaime


class JaimeTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        Membre = get_user_model()
        cls.membre = Membre.objects.create_user(
            "aime@exemple.test",
            "motdepasse-factice",
            prenom="Test",
            nom="Exemple",
            statut_inscription=Membre.StatutInscription.VALIDEE,
        )
        cls.article = Article.objects.create(
            titre="Un article",
            slug="un-article",
            contenu="<p>Texte</p>",
            statut=Article.Statut.PUBLIE,
        )
        cls.adresse = reverse("blog:aimer", args=["un-article"])

    def test_un_membre_aime_un_article(self):
        self.client.force_login(self.membre)
        reponse = self.client.post(self.adresse)
        self.assertRedirects(reponse, self.article.get_absolute_url())
        self.assertTrue(Jaime.objects.filter(article=self.article, membre=self.membre).exists())

    def test_un_deuxieme_clic_retire_le_jaime(self):
        self.client.force_login(self.membre)
        self.client.post(self.adresse)
        self.client.post(self.adresse)
        self.assertFalse(Jaime.objects.exists())

    def test_un_visiteur_ne_peut_pas_aimer(self):
        reponse = self.client.post(self.adresse)
        self.assertEqual(reponse.status_code, 302)
        self.assertFalse(Jaime.objects.exists())

    def test_un_get_est_refuse(self):
        self.client.force_login(self.membre)
        self.assertEqual(self.client.get(self.adresse).status_code, 405)

    def test_le_nombre_est_affiche_mais_pas_le_bouton_pour_un_visiteur(self):
        Jaime.objects.create(article=self.article, membre=self.membre)
        reponse = self.client.get(self.article.get_absolute_url())
        self.assertContains(reponse, "1 J'aime")
        self.assertNotContains(reponse, self.adresse)
