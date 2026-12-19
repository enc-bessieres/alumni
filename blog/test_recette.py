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
