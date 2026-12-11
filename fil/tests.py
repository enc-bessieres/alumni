from datetime import timedelta

from django.contrib.admin.models import LogEntry
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from blog.models import Article
from evenements.models import Evenement
from moderation.models import MotInterdit

from .models import Post


class FilTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        Membre = get_user_model()
        cls.membre = Membre.objects.create_user(
            "membre-fil@exemple.test",
            "motdepasse-factice",
            prenom="Test",
            nom="Exemple",
            statut_inscription=Membre.StatutInscription.VALIDEE,
        )
        cls.adresse = reverse("fil:fil")

    def test_un_visiteur_est_renvoye_vers_la_connexion(self):
        reponse = self.client.get(self.adresse)
        self.assertEqual(reponse.status_code, 302)

    def test_un_membre_non_valide_n_a_pas_acces(self):
        non_valide = get_user_model().objects.create_user(
            "attente-fil@exemple.test", "motdepasse-factice", prenom="Test", nom="Exemple"
        )
        self.client.force_login(non_valide)
        self.assertEqual(self.client.get(self.adresse).status_code, 403)

    def test_un_membre_publie_un_post(self):
        self.client.force_login(self.membre)
        reponse = self.client.post(self.adresse, {"texte": "Bonjour la promo !"})
        self.assertRedirects(reponse, self.adresse)
        post = Post.objects.get()
        self.assertEqual(post.auteur, self.membre)
        self.assertEqual(post.texte, "Bonjour la promo !")

    def test_le_texte_est_echappe(self):
        Post.objects.create(auteur=self.membre, texte="<b>test</b>")
        self.client.force_login(self.membre)
        reponse = self.client.get(self.adresse)
        self.assertContains(reponse, "&lt;b&gt;test&lt;/b&gt;")
        self.assertNotContains(reponse, "<b>test</b>")

    def test_un_post_retire_n_apparait_pas(self):
        Post.objects.create(auteur=self.membre, texte="Post visible")
        Post.objects.create(auteur=self.membre, texte="Post retiré", retire=True)
        self.client.force_login(self.membre)
        reponse = self.client.get(self.adresse)
        self.assertContains(reponse, "Post visible")
        self.assertNotContains(reponse, "Post retiré")

    def test_vingt_posts_par_page(self):
        for numero in range(25):
            Post.objects.create(auteur=self.membre, texte=f"Post {numero}")
        self.client.force_login(self.membre)
        page = self.client.get(self.adresse).context["page"]
        self.assertEqual(len(page), 20)
        self.assertEqual(page.paginator.num_pages, 2)

    def test_l_auteur_supprime_son_post(self):
        post = Post.objects.create(auteur=self.membre, texte="À supprimer")
        self.client.force_login(self.membre)
        reponse = self.client.post(reverse("fil:supprimer", args=[post.pk]))
        self.assertRedirects(reponse, self.adresse)
        self.assertFalse(Post.objects.exists())

    def test_on_ne_peut_pas_supprimer_le_post_d_un_autre(self):
        autre = get_user_model().objects.create_user(
            "autre-fil@exemple.test",
            "motdepasse-factice",
            prenom="Autre",
            nom="Membre",
            statut_inscription=get_user_model().StatutInscription.VALIDEE,
        )
        post = Post.objects.create(auteur=autre, texte="Pas à toi")
        self.client.force_login(self.membre)
        reponse = self.client.post(reverse("fil:supprimer", args=[post.pk]))
        self.assertEqual(reponse.status_code, 404)
        self.assertTrue(Post.objects.exists())

    def test_supprimer_refuse_le_get(self):
        post = Post.objects.create(auteur=self.membre, texte="Reste là")
        self.client.force_login(self.membre)
        reponse = self.client.get(reverse("fil:supprimer", args=[post.pk]))
        self.assertEqual(reponse.status_code, 405)

    def test_l_auteur_modifie_son_post(self):
        post = Post.objects.create(auteur=self.membre, texte="Avant")
        Post.objects.filter(pk=post.pk).update(cree_le=post.cree_le - timedelta(minutes=5))
        self.client.force_login(self.membre)
        self.client.post(reverse("fil:modifier", args=[post.pk]), {"texte": "Après"})
        post.refresh_from_db()
        self.assertEqual(post.texte, "Après")
        self.assertTrue(post.est_modifie)

    def test_on_ne_peut_pas_modifier_le_post_d_un_autre(self):
        autre = get_user_model().objects.create_user(
            "autre-modif@exemple.test", "motdepasse-factice", prenom="Autre", nom="Membre"
        )
        post = Post.objects.create(auteur=autre, texte="Pas à toi")
        self.client.force_login(self.membre)
        reponse = self.client.post(reverse("fil:modifier", args=[post.pk]), {"texte": "Piraté"})
        self.assertEqual(reponse.status_code, 404)

    def test_un_post_neuf_n_est_pas_marque_modifie(self):
        post = Post.objects.create(auteur=self.membre, texte="Tout neuf")
        self.assertFalse(post.est_modifie)

    def test_un_post_avec_un_mot_interdit_est_refuse(self):
        MotInterdit.objects.create(mot="motinterdit")
        self.client.force_login(self.membre)
        reponse = self.client.post(self.adresse, {"texte": "Un motinterdit ici"})
        self.assertContains(reponse, "Votre message contient un mot interdit : motinterdit.")
        self.assertFalse(Post.objects.exists())

    def test_un_post_modifie_avec_un_mot_interdit_est_refuse(self):
        MotInterdit.objects.create(mot="motinterdit")
        post = Post.objects.create(auteur=self.membre, texte="Texte correct")
        self.client.force_login(self.membre)
        reponse = self.client.post(
            reverse("fil:modifier", args=[post.pk]), {"texte": "Un motinterdit ici"}
        )
        self.assertContains(reponse, "Votre message contient un mot interdit : motinterdit.")
        post.refresh_from_db()
        self.assertEqual(post.texte, "Texte correct")


class PostAdminTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        Membre = get_user_model()
        cls.administrateur = Membre.objects.create_user(
            "admin-fil@exemple.test",
            "motdepasse-factice",
            prenom="Test",
            nom="Exemple",
            is_staff=True,
        )
        cls.administrateur.groups.add(Group.objects.get(name="Administrateur"))
        cls.post = Post.objects.create(auteur=cls.administrateur, texte="À retirer")

    def test_un_administrateur_retire_un_post(self):
        self.client.force_login(self.administrateur)
        self.client.post(
            reverse("admin:fil_post_changelist"),
            {"action": "retirer", "_selected_action": [self.post.pk]},
        )
        self.post.refresh_from_db()
        self.assertTrue(self.post.retire)
        self.assertTrue(LogEntry.objects.filter(object_id=str(self.post.pk)).exists())


class FilMelangeTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        Membre = get_user_model()
        cls.membre = Membre.objects.create_user(
            "lecteur-fil@exemple.test",
            "motdepasse-factice",
            prenom="Test",
            nom="Exemple",
            statut_inscription=Membre.StatutInscription.VALIDEE,
        )
        maintenant = timezone.now()
        Article.objects.create(
            titre="Article publié",
            slug="article-publie",
            contenu="<p>A</p>",
            statut=Article.Statut.PUBLIE,
            publie_le=maintenant - timedelta(days=3),
        )
        Article.objects.create(titre="Article en brouillon", slug="brouillon", contenu="<p>B</p>")
        post = Post.objects.create(auteur=cls.membre, texte="Un post")
        Post.objects.filter(pk=post.pk).update(cree_le=maintenant - timedelta(days=2))
        Evenement.objects.create(
            titre="Événement publié",
            slug="evenement-publie",
            date_debut=maintenant + timedelta(days=10),
            publie=True,
        )
        Evenement.objects.create(
            titre="Événement caché",
            slug="evenement-cache",
            date_debut=maintenant + timedelta(days=10),
        )

    def types_dans_le_fil(self):
        self.client.force_login(self.membre)
        page = self.client.get(reverse("fil:fil")).context["page"]
        return [element["type"] for element in page]

    def test_le_fil_melange_les_trois_types_du_plus_recent_au_plus_ancien(self):
        self.assertEqual(self.types_dans_le_fil(), ["evenement", "post", "article"])

    def test_ce_qui_n_est_pas_publie_n_apparait_pas(self):
        self.client.force_login(self.membre)
        reponse = self.client.get(reverse("fil:fil"))
        self.assertContains(reponse, "Article publié")
        self.assertContains(reponse, "Événement publié")
        self.assertNotContains(reponse, "Article en brouillon")
        self.assertNotContains(reponse, "Événement caché")

    def test_un_article_sans_date_de_publication_ne_casse_pas_le_fil(self):
        Article.objects.filter(slug="article-publie").update(publie_le=None)
        self.client.force_login(self.membre)
        reponse = self.client.get(reverse("fil:fil"))
        self.assertContains(reponse, "Article publié")
