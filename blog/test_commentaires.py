from datetime import timedelta

from django.contrib.admin.models import LogEntry
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import TestCase
from django.urls import reverse

from moderation.models import MotInterdit

from .models import Article, Commentaire


class CommentaireTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        Membre = get_user_model()
        cls.membre = Membre.objects.create_user(
            "commente@exemple.test",
            "motdepasse-factice",
            prenom="Camille",
            nom="Exemple",
            statut_inscription=Membre.StatutInscription.VALIDEE,
        )
        cls.autre = Membre.objects.create_user(
            "autre-commente@exemple.test",
            "motdepasse-factice",
            prenom="Autre",
            nom="Membre",
            statut_inscription=Membre.StatutInscription.VALIDEE,
        )
        cls.article = Article.objects.create(
            titre="Un article",
            slug="un-article",
            contenu="<p>Texte</p>",
            statut=Article.Statut.PUBLIE,
        )
        cls.adresse_article = cls.article.get_absolute_url()
        cls.adresse_commenter = reverse("blog:commenter", args=["un-article"])

    def test_un_membre_commente_un_article(self):
        self.client.force_login(self.membre)
        reponse = self.client.post(self.adresse_commenter, {"texte": "Bravo !"})
        self.assertRedirects(reponse, self.adresse_article)
        commentaire = Commentaire.objects.get()
        self.assertEqual(commentaire.auteur, self.membre)
        self.assertEqual(commentaire.article, self.article)

    def test_un_commentaire_avec_un_mot_interdit_est_refuse(self):
        MotInterdit.objects.create(mot="motinterdit")
        self.client.force_login(self.membre)
        reponse = self.client.post(
            self.adresse_commenter, {"texte": "Un motinterdit ici"}, follow=True
        )
        self.assertContains(reponse, "mot interdit : motinterdit")
        self.assertFalse(Commentaire.objects.exists())

    def test_un_visiteur_voit_le_nombre_mais_pas_les_commentaires(self):
        Commentaire.objects.create(article=self.article, auteur=self.membre, texte="Secret")
        reponse = self.client.get(self.adresse_article)
        self.assertContains(reponse, "1 commentaire")
        self.assertNotContains(reponse, "Secret")
        self.assertNotContains(reponse, "Camille")

    def test_un_commentaire_retire_n_apparait_pas(self):
        Commentaire.objects.create(
            article=self.article, auteur=self.membre, texte="Caché", retire=True
        )
        self.client.force_login(self.membre)
        reponse = self.client.get(self.adresse_article)
        self.assertContains(reponse, "0 commentaire")
        self.assertNotContains(reponse, "Caché")

    def test_l_auteur_modifie_son_commentaire(self):
        commentaire = Commentaire.objects.create(
            article=self.article, auteur=self.membre, texte="Avant"
        )
        Commentaire.objects.filter(pk=commentaire.pk).update(
            cree_le=commentaire.cree_le - timedelta(minutes=5)
        )
        self.client.force_login(self.membre)
        self.client.post(
            reverse("blog:modifier_commentaire", args=[commentaire.pk]), {"texte": "Après"}
        )
        commentaire.refresh_from_db()
        self.assertEqual(commentaire.texte, "Après")
        self.assertTrue(commentaire.est_modifie)

    def test_on_ne_peut_pas_modifier_le_commentaire_d_un_autre(self):
        commentaire = Commentaire.objects.create(
            article=self.article, auteur=self.autre, texte="Pas à toi"
        )
        self.client.force_login(self.membre)
        reponse = self.client.post(
            reverse("blog:modifier_commentaire", args=[commentaire.pk]), {"texte": "Piraté"}
        )
        self.assertEqual(reponse.status_code, 404)

    def test_l_auteur_supprime_son_commentaire(self):
        commentaire = Commentaire.objects.create(
            article=self.article, auteur=self.membre, texte="À supprimer"
        )
        self.client.force_login(self.membre)
        self.client.post(reverse("blog:supprimer_commentaire", args=[commentaire.pk]))
        self.assertFalse(Commentaire.objects.exists())

    def test_on_ne_peut_pas_supprimer_le_commentaire_d_un_autre(self):
        commentaire = Commentaire.objects.create(
            article=self.article, auteur=self.autre, texte="Pas à toi"
        )
        self.client.force_login(self.membre)
        reponse = self.client.post(reverse("blog:supprimer_commentaire", args=[commentaire.pk]))
        self.assertEqual(reponse.status_code, 404)
        self.assertTrue(Commentaire.objects.exists())

    def test_on_ne_peut_pas_supprimer_un_commentaire_retire(self):
        commentaire = Commentaire.objects.create(
            article=self.article, auteur=self.membre, texte="Retiré", retire=True
        )
        self.client.force_login(self.membre)
        reponse = self.client.post(reverse("blog:supprimer_commentaire", args=[commentaire.pk]))
        self.assertEqual(reponse.status_code, 404)
        self.assertTrue(Commentaire.objects.exists())


class CommentaireAdminTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        Membre = get_user_model()
        cls.administrateur = Membre.objects.create_user(
            "admin-commentaires@exemple.test",
            "motdepasse-factice",
            prenom="Test",
            nom="Exemple",
            is_staff=True,
        )
        cls.administrateur.groups.add(Group.objects.get(name="Administrateur"))
        article = Article.objects.create(
            titre="Un article", slug="un-article", contenu="<p>A</p>", statut=Article.Statut.PUBLIE
        )
        cls.commentaire = Commentaire.objects.create(
            article=article, auteur=cls.administrateur, texte="À retirer"
        )

    def test_un_administrateur_retire_un_commentaire(self):
        self.client.force_login(self.administrateur)
        self.client.post(
            reverse("admin:blog_commentaire_changelist"),
            {"action": "retirer_commentaires", "_selected_action": [self.commentaire.pk]},
        )
        self.commentaire.refresh_from_db()
        self.assertTrue(self.commentaire.retire)
        self.assertTrue(LogEntry.objects.filter(object_id=str(self.commentaire.pk)).exists())
