from django.test import TestCase
from django.urls import reverse

from .models import Article
from .views import ARTICLES_PAR_PAGE


class PaginationTests(TestCase):
    def creer_articles(self, nombre):
        for numero in range(1, nombre + 1):
            Article.objects.create(
                titre=f"Article {numero}",
                slug=f"article-{numero}",
                contenu="<p>Texte</p>",
                statut=Article.Statut.PUBLIE,
            )

    def test_une_seule_page_n_affiche_pas_la_navigation(self):
        self.creer_articles(ARTICLES_PAR_PAGE)
        reponse = self.client.get(reverse("blog:liste"))
        self.assertEqual(len(reponse.context["page"]), ARTICLES_PAR_PAGE)
        self.assertNotContains(reponse, "Pages des actualités")

    def test_les_articles_en_trop_passent_sur_la_page_suivante(self):
        self.creer_articles(ARTICLES_PAR_PAGE + 1)
        premiere = self.client.get(reverse("blog:liste"))
        self.assertEqual(len(premiere.context["page"]), ARTICLES_PAR_PAGE)
        self.assertContains(premiere, "Page 1 sur 2")
        self.assertContains(premiere, "Plus anciens")

        deuxieme = self.client.get(reverse("blog:liste"), {"page": 2})
        self.assertEqual(len(deuxieme.context["page"]), 1)
        self.assertContains(deuxieme, "Plus récents")

    def test_une_page_inexistante_affiche_la_derniere_page(self):
        self.creer_articles(ARTICLES_PAR_PAGE + 1)
        reponse = self.client.get(reverse("blog:liste"), {"page": 99})
        self.assertEqual(reponse.status_code, 200)
        self.assertContains(reponse, "Page 2 sur 2")
