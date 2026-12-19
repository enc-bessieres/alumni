"""
Blog : l'auteur affiché (#199), modifier et supprimer son article (#165), pagination (#166).
Membres et articles inventés (règle 1).
"""

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils.text import slugify

from .models import Article, Commentaire
from .views import ARTICLES_PAR_PAGE

LISTE = reverse("blog:liste")


def membre(prenom):
    Membre = get_user_model()
    return Membre.objects.create_user(
        f"{prenom.lower()}@exemple.test",
        "motdepasse-factice",
        prenom=prenom,
        nom="Test",
        statut_inscription=Membre.StatutInscription.VALIDEE,
    )


def article(titre="Mon stage à Lyon", auteur=None, **champs):
    champs.setdefault("statut", Article.Statut.PUBLIE)
    return Article.objects.create(
        titre=titre,
        slug=slugify(titre),
        contenu="<p>Texte de l'article.</p>",
        auteur=auteur,
        **champs,
    )


class AuteurTests(TestCase):
    def setUp(self):
        self.alice, self.bruno = membre("Alice"), membre("Bruno")
        self.article = article(auteur=self.alice)
        self.adresse = self.article.get_absolute_url()

    def test_un_membre_voit_l_auteur_un_visiteur_non(self):
        self.assertNotContains(self.client.get(self.adresse), "Alice Test")
        self.client.force_login(self.bruno)
        reponse = self.client.get(self.adresse)
        self.assertContains(reponse, "Par <a")
        self.assertContains(reponse, "Alice Test</a>")
        self.assertNotContains(reponse, "Modifier mon article")

    def test_un_article_sans_auteur_est_signe_par_l_ecole(self):
        sans_auteur = article("Ancien article")
        self.client.force_login(self.bruno)
        self.assertContains(self.client.get(sans_auteur.get_absolute_url()), "Par l'ENC Bessières")

    def test_l_auteur_modifie_son_article_sans_changer_son_adresse(self):
        self.client.force_login(self.alice)
        self.assertContains(self.client.get(self.adresse), "Modifier mon article")
        modifier = reverse("blog:modifier", args=[self.article.slug])
        self.assertContains(self.client.get(modifier), "Mon stage à Lyon")
        reponse = self.client.post(
            modifier, {"titre": "Mon stage à Lille", "resume": "", "contenu": "<p>Corrigé.</p>"}
        )
        self.assertRedirects(reponse, self.adresse)
        self.article.refresh_from_db()
        self.assertEqual(self.article.titre, "Mon stage à Lille")
        self.assertEqual(self.article.slug, "mon-stage-a-lyon")
        self.assertContains(self.client.get(self.adresse), "(modifié)")

    def test_l_auteur_supprime_son_article_apres_confirmation(self):
        self.client.force_login(self.alice)
        supprimer = reverse("blog:supprimer", args=[self.article.slug])
        self.assertContains(self.client.get(supprimer), "Supprimer définitivement")
        self.assertTrue(Article.objects.exists())
        self.assertRedirects(self.client.post(supprimer), LISTE)
        self.assertFalse(Article.objects.exists())

    def test_ni_un_autre_membre_ni_un_article_retire(self):
        for nom in ("blog:modifier", "blog:supprimer"):
            adresse = reverse(nom, args=[self.article.slug])
            self.client.force_login(self.bruno)
            self.assertEqual(self.client.post(adresse).status_code, 404)
            self.client.force_login(self.alice)
            Article.objects.update(statut=Article.Statut.REFUSE)
            self.assertEqual(self.client.post(adresse).status_code, 404)
            Article.objects.update(statut=Article.Statut.PUBLIE)
        self.assertTrue(Article.objects.exists())

    def test_un_commentaire_montre_l_avatar_de_son_auteur(self):
        Commentaire.objects.create(article=self.article, auteur=self.bruno, texte="Bravo !")
        self.client.force_login(self.alice)
        reponse = self.client.get(self.adresse)
        self.assertContains(reponse, 'class="avatar avatar--petit"')


class PaginationTests(TestCase):
    def test_la_deuxieme_page_existe_au_dela_d_une_page(self):
        for numero in range(ARTICLES_PAR_PAGE + 1):
            article(f"Article {numero}")
        reponse = self.client.get(LISTE)
        self.assertEqual(len(reponse.context["articles"]), ARTICLES_PAR_PAGE)
        self.assertContains(reponse, 'aria-label="Pages du blog"')
        self.assertContains(reponse, "Page 1 sur 2")
        deuxieme = self.client.get(LISTE, {"page": 2})
        self.assertEqual(len(deuxieme.context["articles"]), 1)
        self.assertNotContains(deuxieme, "carte-article--une")
