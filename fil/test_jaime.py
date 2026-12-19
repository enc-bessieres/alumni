"""Aimer un post du fil (#147) et présentation en cartes (#168). Membres inventés (règle 1)."""

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from notifications.models import Notification

from .models import Commentaire, Jaime, Post

FIL = reverse("fil:fil")


def membre(prenom):
    Membre = get_user_model()
    return Membre.objects.create_user(
        f"{prenom.lower()}@exemple.test",
        "motdepasse-factice",
        prenom=prenom,
        nom="Test",
        statut_inscription=Membre.StatutInscription.VALIDEE,
    )


class JaimeTests(TestCase):
    def setUp(self):
        self.alice, self.bruno = membre("Alice"), membre("Bruno")
        self.post = Post.objects.create(auteur=self.bruno, texte="Bonjour à tous")
        self.aimer = reverse("fil:aimer", args=[self.post.pk])
        self.client.force_login(self.alice)

    def test_un_clic_aime_un_deuxieme_n_aime_plus(self):
        reponse = self.client.post(self.aimer)
        self.assertRedirects(reponse, reverse("fil:detail", args=[self.post.pk]))
        self.assertEqual(Jaime.objects.filter(post=self.post, membre=self.alice).count(), 1)
        self.client.post(self.aimer)
        self.assertFalse(Jaime.objects.exists())

    def test_htmx_ne_recoit_que_le_bouton(self):
        reponse = self.client.post(self.aimer, headers={"HX-Request": "true"})
        self.assertTemplateNotUsed(reponse, "base.html")
        self.assertContains(reponse, 'aria-pressed="true"')
        self.assertContains(reponse, '<span class="jaime-nombre">1<')

    def test_l_auteur_est_prevenu_une_fois_et_pas_pour_son_propre_jaime(self):
        self.client.post(self.aimer)
        self.assertEqual(Notification.objects.filter(destinataire=self.bruno).count(), 1)
        self.client.force_login(self.bruno)
        self.client.post(self.aimer)
        self.assertEqual(Notification.objects.count(), 1)

    def test_les_nombres_ne_se_multiplient_pas(self):
        for auteur in (self.alice, self.bruno):
            Jaime.objects.create(post=self.post, membre=auteur)
        for texte in ("Un", "Deux", "Trois"):
            Commentaire.objects.create(post=self.post, auteur=self.alice, texte=texte)
        post = self.client.get(FIL).context["page"][0]["objet"]
        self.assertEqual((post.nb_jaimes, post.nb_commentaires, post.deja_aime), (2, 3, True))

    def test_aimer_refuse_le_get_les_visiteurs_et_les_posts_retires(self):
        self.assertEqual(self.client.get(self.aimer).status_code, 405)
        self.post.retire = True
        self.post.save()
        self.assertEqual(self.client.post(self.aimer).status_code, 404)
        self.client.logout()
        self.client.post(self.aimer)
        self.assertFalse(Jaime.objects.exists())


class CartesTests(TestCase):
    def setUp(self):
        self.alice = membre("Alice")
        self.client.force_login(self.alice)

    def test_un_post_est_une_carte_avec_avatar_et_etiquette(self):
        Post.objects.create(auteur=self.alice, texte="Bonjour")
        reponse = self.client.get(FIL)
        self.assertContains(reponse, '<article class="carte"')
        self.assertContains(reponse, 'class="avatar"')
        self.assertContains(reponse, "etiquette--post")
        self.assertNotContains(reponse, "{#")

    def test_la_zone_d_ecriture_est_repliee_puis_ouverte_sur_une_erreur(self):
        self.assertContains(self.client.get(FIL), '<details class="depliant fil-ecrire">')
        reponse = self.client.post(FIL, {"texte": ""})
        self.assertContains(reponse, '<details class="depliant fil-ecrire" open>')
