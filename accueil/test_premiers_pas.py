"""« Vos premiers pas » sur l'accueil d'un nouveau membre. Membres inventés (règle 1)."""

from django.test import TestCase
from django.urls import reverse

from fil.models import Post
from invitations.models import Invitation
from referentiels.models import Diplome, Formation

from .test_pour_vous import ACCUEIL, membre

MASQUER = reverse("accueil:masquer_premiers_pas")


class PremiersPasTests(TestCase):
    def setUp(self):
        self.alice = membre("Alice")
        self.client.force_login(self.alice)

    def premiers_pas(self):
        return self.client.get(ACCUEIL).context["premiers_pas"]

    def test_un_nouveau_membre_est_accueilli_par_ses_premiers_pas(self):
        page = self.client.get(ACCUEIL)
        self.assertContains(page, "Bienvenue Alice")
        self.assertContains(page, "0 étape sur 4")
        self.assertContains(page, reverse("invitations:invitations"))
        # Une seule carte : la jauge du profil est dans la première étape.
        self.assertNotContains(page, "titre-completude")

    def test_les_etapes_se_cochent_toutes_seules(self):
        Post.objects.create(auteur=self.alice, texte="Bonjour à tous")
        Invitation.objects.create(invitant=self.alice, email="camarade@exemple.test")
        etapes = self.premiers_pas()["etapes"]
        self.assertEqual([etape["fait"] for etape in etapes], [False, True, False, True])
        self.assertTrue(etapes[0]["suivante"])

    def test_l_etape_bonjour_mene_au_groupe_de_promo(self):
        Formation.objects.create(
            membre=self.alice, diplome=Diplome.objects.get(nom="BTS SIO"), promo=2024
        )
        etape = self.premiers_pas()["etapes"][1]
        self.assertEqual(etape["lien"], "/groupes/bts-sio-promo-2024/")
        self.assertIn("BTS SIO · Promo 2024", etape["texte"])

    def test_masquer_ferme_la_carte_et_rend_la_jauge_du_profil(self):
        self.assertEqual(self.client.get(MASQUER).status_code, 405)
        self.assertRedirects(self.client.post(MASQUER), ACCUEIL)
        page = self.client.get(ACCUEIL)
        self.assertNotContains(page, "Vos premiers pas")
        self.assertContains(page, "titre-completude")

    def test_un_visiteur_n_a_pas_de_premiers_pas(self):
        self.client.logout()
        self.assertIsNone(self.premiers_pas())
        self.assertEqual(self.client.post(MASQUER).status_code, 302)
