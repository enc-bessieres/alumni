"""Aperçus des liens (Open Graph) et partage d'une page."""

from django.test import TestCase
from django.urls import reverse

from blog.models import Article


class ApercuTests(TestCase):
    def test_une_page_ordinaire_a_l_apercu_du_site(self):
        reponse = self.client.get(reverse("membres:connexion"))
        self.assertContains(reponse, '<meta property="og:title" content="Alumni ENC Bessières">')
        self.assertContains(
            reponse, 'og:image" content="http://testserver/static/icones/icone-512.png"'
        )

    def test_un_article_a_son_propre_apercu_et_se_partage(self):
        article = Article.objects.create(
            titre="Soirée des anciens",
            slug="soiree-des-anciens",
            resume="Retour sur la soirée du 12 mars.",
            contenu="<p>Texte</p>",
            statut=Article.Statut.PUBLIE,
        )
        reponse = self.client.get(article.get_absolute_url())
        adresse = f"http://testserver{article.get_absolute_url()}"
        self.assertContains(reponse, '<meta property="og:title" content="Soirée des anciens">')
        self.assertContains(reponse, 'og:description" content="Retour sur la soirée du 12 mars.">')
        self.assertContains(reponse, f'<meta property="og:url" content="{adresse}">')
        self.assertNotContains(reponse, 'og:title" content="Alumni ENC Bessières"')
        # Le partage : bouton du téléphone, et liens qui marchent sans JavaScript.
        self.assertContains(
            reponse, f'data-partager data-titre="Soirée des anciens" data-adresse="{adresse}"'
        )
        self.assertContains(
            reponse, "linkedin.com/sharing/share-offsite/?url=http%3A%2F%2Ftestserver"
        )
        self.assertNotContains(reponse, "{#")
