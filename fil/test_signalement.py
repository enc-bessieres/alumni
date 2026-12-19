"""Signaler un post ou un commentaire (#148, #150), confirmer avant de supprimer (#173)."""

from django.contrib.admin.sites import site
from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.test import RequestFactory, TestCase
from django.urls import reverse

from blog.models import Article
from blog.models import Commentaire as CommentaireDArticle

from .admin import retirer_les_contenus
from .models import Commentaire, Post, Signalement


def membre(prenom, **champs):
    Membre = get_user_model()
    champs.setdefault("statut_inscription", Membre.StatutInscription.VALIDEE)
    return Membre.objects.create_user(
        f"{prenom.lower()}@exemple.test", "motdepasse-factice", prenom=prenom, nom="Test", **champs
    )


def signaler(sorte, objet):
    return reverse("fil:signaler", args=[sorte, objet.pk])


class SignalementTests(TestCase):
    def setUp(self):
        self.alice, self.bruno = membre("Alice"), membre("Bruno")
        self.post = Post.objects.create(auteur=self.bruno, texte="Un post")
        self.commentaire = Commentaire.objects.create(
            post=self.post, auteur=self.bruno, texte="Un commentaire"
        )
        self.article = Article.objects.create(
            titre="Un article", slug="un-article", contenu="<p>x</p>", statut=Article.Statut.PUBLIE
        )
        self.sous_article = CommentaireDArticle.objects.create(
            article=self.article, auteur=self.bruno, texte="Sous l'article"
        )
        self.page = reverse("fil:detail", args=[self.post.pk])
        self.client.force_login(self.alice)

    def test_on_signale_un_post_une_seule_fois(self):
        reponse = self.client.post(signaler("post", self.post), {"motif": "Hors sujet"})
        self.assertRedirects(reponse, self.page)
        self.client.post(signaler("post", self.post))
        signalement = Signalement.objects.get()
        self.assertEqual(
            (signalement.post, signalement.membre, signalement.motif),
            (self.post, self.alice, "Hors sujet"),
        )

    def test_on_signale_les_deux_sortes_de_commentaires(self):
        self.client.post(signaler("commentaire", self.commentaire))
        reponse = self.client.post(signaler("commentaire-article", self.sous_article))
        self.assertRedirects(reponse, self.article.get_absolute_url())
        self.assertEqual(Signalement.objects.filter(commentaire=self.commentaire).count(), 1)
        self.assertEqual(
            Signalement.objects.filter(commentaire_article=self.sous_article).count(), 1
        )

    def test_ni_visiteur_ni_get_ni_contenu_retire_ni_sorte_inconnue(self):
        self.assertEqual(self.client.get(signaler("post", self.post)).status_code, 405)
        self.assertEqual(self.client.post(signaler("autre", self.post)).status_code, 404)
        self.post.retire = True
        self.post.save()
        self.assertEqual(self.client.post(signaler("post", self.post)).status_code, 404)
        self.assertEqual(
            self.client.post(signaler("commentaire", self.commentaire)).status_code, 404
        )
        self.client.logout()
        self.client.post(signaler("commentaire-article", self.sous_article))
        self.assertFalse(Signalement.objects.exists())

    def test_un_signalement_vise_exactement_un_contenu(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Signalement.objects.create(membre=self.alice)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Signalement.objects.create(
                membre=self.alice, post=self.post, commentaire=self.commentaire
            )

    def test_les_boutons_signaler_sont_sur_les_contenus_des_autres(self):
        page = self.client.get(self.page)
        self.assertContains(page, signaler("post", self.post))
        self.assertContains(page, signaler("commentaire", self.commentaire))
        self.assertContains(
            self.client.get(self.article.get_absolute_url()),
            signaler("commentaire-article", self.sous_article),
        )
        # Le fil reste léger : le bouton n'est que sur la page du post. Et pas sur ses contenus.
        self.assertNotContains(self.client.get(reverse("fil:fil")), "Signaler")
        self.client.force_login(self.bruno)
        self.assertNotContains(self.client.get(self.page), "Signaler")
        self.assertNotContains(self.client.get(self.page), "{#")

    def test_les_suppressions_demandent_confirmation(self):
        self.client.force_login(self.bruno)
        self.assertContains(self.client.get(self.page), "hx-confirm=", count=2)
        self.assertContains(
            self.client.get(self.article.get_absolute_url()),
            'hx-confirm="Supprimer ce commentaire ?"',
        )

    def test_l_equipe_retire_le_contenu_signale(self):
        self.client.post(signaler("commentaire", self.commentaire))
        requete = RequestFactory().post("/")
        requete.user = membre("Admin", is_staff=True, is_superuser=True)
        retirer_les_contenus(site._registry[Signalement], requete, Signalement.objects.all())
        self.commentaire.refresh_from_db()
        self.assertTrue(self.commentaire.retire)
        self.assertTrue(Signalement.objects.get().traite)
        self.client.force_login(requete.user)
        self.assertContains(
            self.client.get(reverse("admin:fil_signalement_changelist")), "Commentaire de post"
        )
