from django.test import Client, TestCase
from django.urls import reverse

from .models import Article


class VuesTests(TestCase):
    def setUp(self):
        self.article = Article.objects.create(
            titre="Un article",
            slug="un-article",
            contenu="<p>Texte</p>",
            statut=Article.Statut.PUBLIE,
        )
        self.adresse = reverse("blog:detail", args=["un-article"])

    def vues(self):
        self.article.refresh_from_db()
        return self.article.vues

    def test_une_premiere_visite_compte_une_vue(self):
        reponse = self.client.get(self.adresse)
        self.assertEqual(self.vues(), 1)
        self.assertContains(reponse, "1 vue")

    def test_recharger_la_page_ne_recompte_pas(self):
        self.client.get(self.adresse)
        self.client.get(self.adresse)
        self.assertEqual(self.vues(), 1)

    def test_deux_visiteurs_font_deux_vues(self):
        self.client.get(self.adresse)
        Client().get(self.adresse)
        self.assertEqual(self.vues(), 2)

    def test_un_article_non_publie_n_est_pas_compte(self):
        self.article.statut = Article.Statut.BROUILLON
        self.article.save()
        reponse = self.client.get(self.adresse)
        self.assertEqual(reponse.status_code, 404)
        self.assertEqual(self.vues(), 0)
