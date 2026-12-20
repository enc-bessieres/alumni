"""Les sondages du fil et des groupes. Membres inventés (règle 1)."""

from django.test import TestCase
from django.urls import reverse

from groupes.models import Adhesion, Groupe

from .models import Choix, Post, Vote
from .test_jaime import FIL, membre


class SondagesTests(TestCase):
    def setUp(self):
        self.alice, self.bruno = membre("Alice"), membre("Bruno")
        self.post = Post.objects.create(auteur=self.bruno, texte="Afterwork : quel soir ?")
        self.mardi, self.jeudi = (
            Choix.objects.create(post=self.post, texte=texte) for texte in ("Mardi", "Jeudi")
        )
        self.voter = reverse("fil:voter", args=[self.post.pk])
        self.client.force_login(self.alice)

    def test_publier_un_post_avec_un_sondage(self):
        donnees = {"texte": "Pizza ou sushi ?", "choix_1": "Pizza", "choix_2": "Sushi"}
        self.assertRedirects(self.client.post(FIL, donnees), FIL)
        post = Post.objects.get(texte="Pizza ou sushi ?")
        self.assertEqual([choix.texte for choix in post.choix.all()], ["Pizza", "Sushi"])
        self.assertContains(self.client.get(FIL), "Sushi")

    def test_une_seule_reponse_ne_fait_pas_un_sondage(self):
        page = self.client.post(FIL, {"texte": "Pizza ?", "choix_1": "Pizza"})
        self.assertContains(page, "au moins deux réponses")
        self.assertFalse(Post.objects.filter(texte="Pizza ?").exists())

    def test_un_post_sans_reponse_reste_un_post_ordinaire(self):
        self.client.post(FIL, {"texte": "Bonjour à tous"})
        self.assertFalse(Post.objects.get(texte="Bonjour à tous").choix.exists())

    def test_les_resultats_s_affichent_apres_le_vote(self):
        Vote.objects.create(post=self.post, choix=self.jeudi, membre=self.bruno)
        avant = self.client.get(FIL)
        self.assertContains(avant, "résultats après votre vote")
        self.assertNotContains(avant, "100 %")
        retour = self.client.post(self.voter, {"choix": self.mardi.pk})
        self.assertRedirects(retour, reverse("fil:detail", args=[self.post.pk]))
        apres = self.client.get(FIL)
        self.assertContains(apres, "50 %")
        self.assertContains(apres, "✓ votre vote")
        self.assertContains(apres, "2 votes")

    def test_un_membre_vote_une_fois_et_peut_changer_d_avis(self):
        self.client.post(self.voter, {"choix": self.mardi.pk})
        reponse = self.client.post(
            self.voter, {"choix": self.jeudi.pk}, headers={"HX-Request": "true"}
        )
        self.assertTemplateUsed(reponse, "fil/_sondage.html")
        self.assertTemplateNotUsed(reponse, "base.html")
        self.assertEqual(Vote.objects.get(membre=self.alice).choix, self.jeudi)

    def test_un_choix_d_un_autre_sondage_est_refuse(self):
        autre = Choix.objects.create(
            post=Post.objects.create(auteur=self.bruno, texte="Autre"), texte="Ailleurs"
        )
        self.assertEqual(self.client.post(self.voter, {"choix": autre.pk}).status_code, 404)
        self.assertEqual(self.client.post(self.voter).status_code, 404)
        self.assertEqual(self.client.get(self.voter).status_code, 405)
        self.assertFalse(Vote.objects.exists())

    def test_l_auteur_voit_les_resultats_sans_voter(self):
        self.client.force_login(self.bruno)
        self.assertContains(self.client.get(FIL), "0 %")

    def test_le_sondage_d_un_groupe_est_reserve_a_ses_membres(self):
        groupe = Groupe.objects.create(
            nom="Groupe factice", description="Test", statut=Groupe.Statut.VALIDE
        )
        Adhesion.objects.create(groupe=groupe, membre=self.alice)
        publier = reverse("groupes:publier", args=[groupe.slug])
        self.client.post(publier, {"texte": "Quel jour ?", "choix_1": "Lundi", "choix_2": "Jeudi"})
        post = Post.objects.get(groupe=groupe)
        self.assertEqual(post.choix.count(), 2)
        self.assertContains(self.client.get(groupe.get_absolute_url()), "Lundi")
        self.client.force_login(self.bruno)
        voter = reverse("fil:voter", args=[post.pk])
        self.assertEqual(self.client.post(voter, {"choix": post.choix.first().pk}).status_code, 404)
