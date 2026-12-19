from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from .models import Article


class PresentationDuBlogTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.article = Article.objects.create(
            titre="Un article sans image",
            slug="sans-image",
            contenu="<p>Texte</p>",
            statut=Article.Statut.PUBLIE,
            publie_le=timezone.now(),
        )

    def test_un_article_sans_image_a_la_vignette_par_defaut(self):
        reponse = self.client.get(reverse("blog:liste"))

        self.assertContains(reponse, "vignette--par-defaut")

    def test_la_liste_est_en_cartes_et_met_le_dernier_article_en_avant(self):
        reponse = self.client.get(reverse("blog:liste"))

        self.assertContains(reponse, "css/blog.css")
        self.assertContains(reponse, 'class="carte-article carte-article--une"', count=1)

    def test_l_article_est_dans_sa_feuille_de_lecture(self):
        reponse = self.client.get(self.article.get_absolute_url())

        self.assertContains(reponse, "css/blog.css")
        self.assertContains(reponse, '<article class="article">')
        # Un commentaire de gabarit sur deux lignes s'afficherait dans la page.
        self.assertNotContains(reponse, "{#")
