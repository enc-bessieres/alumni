from datetime import timedelta

from django.contrib.admin.models import LogEntry
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import TestCase
from django.urls import reverse

from moderation.models import MotInterdit

from .models import Commentaire, Post


class CommentairePostTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        Membre = get_user_model()
        cls.membre = Membre.objects.create_user(
            "commente-post@exemple.test",
            "motdepasse-factice",
            prenom="Test",
            nom="Exemple",
            statut_inscription=Membre.StatutInscription.VALIDEE,
        )
        cls.autre = Membre.objects.create_user(
            "autre-commente-post@exemple.test",
            "motdepasse-factice",
            prenom="Autre",
            nom="Membre",
            statut_inscription=Membre.StatutInscription.VALIDEE,
        )
        cls.post = Post.objects.create(auteur=cls.autre, texte="Un post à commenter")
        cls.adresse_post = reverse("fil:detail", args=[cls.post.pk])
        cls.adresse_commenter = reverse("fil:commenter", args=[cls.post.pk])

    def test_un_membre_commente_un_post(self):
        self.client.force_login(self.membre)
        reponse = self.client.post(self.adresse_commenter, {"texte": "Bravo !"})
        self.assertRedirects(reponse, self.adresse_post)
        commentaire = Commentaire.objects.get()
        self.assertEqual(commentaire.auteur, self.membre)
        self.assertEqual(commentaire.post, self.post)

    def test_un_commentaire_avec_un_mot_interdit_est_refuse(self):
        MotInterdit.objects.create(mot="motinterdit")
        self.client.force_login(self.membre)
        reponse = self.client.post(
            self.adresse_commenter, {"texte": "Un motinterdit ici"}, follow=True
        )
        self.assertContains(reponse, "mot interdit : motinterdit")
        self.assertFalse(Commentaire.objects.exists())

    def test_un_visiteur_est_envoye_vers_la_connexion(self):
        reponse = self.client.get(self.adresse_post)
        self.assertEqual(reponse.status_code, 302)

    def test_la_page_du_post_montre_ses_commentaires_sauf_les_retires(self):
        Commentaire.objects.create(post=self.post, auteur=self.membre, texte="Visible")
        Commentaire.objects.create(post=self.post, auteur=self.membre, texte="Caché", retire=True)
        self.client.force_login(self.membre)
        reponse = self.client.get(self.adresse_post)
        self.assertContains(reponse, "1 commentaire")
        self.assertContains(reponse, "Visible")
        self.assertNotContains(reponse, "Caché")

    def test_un_post_retire_n_a_plus_de_page(self):
        Post.objects.filter(pk=self.post.pk).update(retire=True)
        self.client.force_login(self.membre)
        self.assertEqual(self.client.get(self.adresse_post).status_code, 404)

    def test_le_fil_affiche_le_nombre_de_commentaires_sans_les_retires(self):
        Commentaire.objects.create(post=self.post, auteur=self.membre, texte="Un")
        Commentaire.objects.create(post=self.post, auteur=self.membre, texte="Deux")
        Commentaire.objects.create(post=self.post, auteur=self.membre, texte="Non", retire=True)
        self.client.force_login(self.membre)
        reponse = self.client.get(reverse("fil:fil"))
        self.assertContains(reponse, "2 commentaires")

    def test_l_auteur_modifie_son_commentaire(self):
        commentaire = Commentaire.objects.create(post=self.post, auteur=self.membre, texte="Avant")
        Commentaire.objects.filter(pk=commentaire.pk).update(
            cree_le=commentaire.cree_le - timedelta(minutes=5)
        )
        self.client.force_login(self.membre)
        self.client.post(
            reverse("fil:modifier_commentaire", args=[commentaire.pk]), {"texte": "Après"}
        )
        commentaire.refresh_from_db()
        self.assertEqual(commentaire.texte, "Après")
        self.assertTrue(commentaire.est_modifie)

    def test_on_ne_peut_pas_modifier_le_commentaire_d_un_autre(self):
        commentaire = Commentaire.objects.create(post=self.post, auteur=self.autre, texte="À lui")
        self.client.force_login(self.membre)
        reponse = self.client.post(
            reverse("fil:modifier_commentaire", args=[commentaire.pk]), {"texte": "Piraté"}
        )
        self.assertEqual(reponse.status_code, 404)

    def test_l_auteur_supprime_son_commentaire(self):
        commentaire = Commentaire.objects.create(post=self.post, auteur=self.membre, texte="Bye")
        self.client.force_login(self.membre)
        self.client.post(reverse("fil:supprimer_commentaire", args=[commentaire.pk]))
        self.assertFalse(Commentaire.objects.exists())

    def test_on_ne_peut_pas_supprimer_le_commentaire_d_un_autre(self):
        commentaire = Commentaire.objects.create(post=self.post, auteur=self.autre, texte="À lui")
        self.client.force_login(self.membre)
        reponse = self.client.post(reverse("fil:supprimer_commentaire", args=[commentaire.pk]))
        self.assertEqual(reponse.status_code, 404)
        self.assertTrue(Commentaire.objects.exists())

    def test_on_ne_peut_pas_supprimer_un_commentaire_retire(self):
        commentaire = Commentaire.objects.create(
            post=self.post, auteur=self.membre, texte="Retiré", retire=True
        )
        self.client.force_login(self.membre)
        reponse = self.client.post(reverse("fil:supprimer_commentaire", args=[commentaire.pk]))
        self.assertEqual(reponse.status_code, 404)
        self.assertTrue(Commentaire.objects.exists())

    def test_on_ne_peut_pas_supprimer_un_post_retire(self):
        post = Post.objects.create(auteur=self.membre, texte="Retiré", retire=True)
        self.client.force_login(self.membre)
        reponse = self.client.post(reverse("fil:supprimer", args=[post.pk]))
        self.assertEqual(reponse.status_code, 404)
        self.assertTrue(Post.objects.filter(pk=post.pk).exists())


class CommentairePostAdminTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        Membre = get_user_model()
        cls.administrateur = Membre.objects.create_user(
            "admin-commentaires-posts@exemple.test",
            "motdepasse-factice",
            prenom="Test",
            nom="Exemple",
            is_staff=True,
        )
        cls.administrateur.groups.add(Group.objects.get(name="Administrateur"))
        post = Post.objects.create(auteur=cls.administrateur, texte="Un post")
        cls.commentaire = Commentaire.objects.create(
            post=post, auteur=cls.administrateur, texte="À retirer"
        )

    def test_un_administrateur_retire_un_commentaire(self):
        self.client.force_login(self.administrateur)
        self.client.post(
            reverse("admin:fil_commentaire_changelist"),
            {"action": "retirer_commentaires", "_selected_action": [self.commentaire.pk]},
        )
        self.commentaire.refresh_from_db()
        self.assertTrue(self.commentaire.retire)
        self.assertTrue(LogEntry.objects.filter(object_id=str(self.commentaire.pk)).exists())
